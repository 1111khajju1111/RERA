"use client";

import React, { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { BadgeCheck, CircleCheck, CircleDashed, ExternalLink, FileSearch, History, ListChecks, ScrollText, ShieldOff, ShieldQuestion } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import {
  Badge, Button, Callout, Card, CardHeader, EmptyState, Field, Input, PageHeader, SegmentedControl, Skeleton, StatDisplay, Textarea, cn,
} from "@/components/ui/primitives";

interface AuditRow {
  id: string; rule_code: string; name: string; state_code?: string | null; jurisdiction: string;
  verification_status: string; evidence_done: number; evidence_total: number;
}
interface Audit {
  total_active: number; by_status: Record<string, number>;
  verified_without_full_evidence: Array<{ rule_code: string; missing: string[] }>; rules: AuditRow[]; policy: string;
}
interface CheckItem { key: string; label: string; ok: boolean; detail?: string | null }
interface RuleDetail {
  rule: Record<string, unknown> & {
    id: string; rule_code: string; name: string; verification_status: string; source_document: string; clause_ref: string;
    page_number?: number | null; source_url?: string | null; source_organisation?: string | null; effective_date?: string | null;
    amendment_date?: string | null; superseded_date?: string | null; source_document_version?: string | null;
    source_excerpt?: string | null; plain_language?: string | null; parameter_key: string; operator: string;
    threshold_value: number; threshold_max?: number | null; unit: string; rase_spec?: Record<string, Array<Record<string, unknown>>> | null;
    reviewer_metadata: Record<string, unknown>;
  };
  checklist: CheckItem[]; evidence: { done: number; total: number }; numbers_in_rule: number[];
  source_passages: Array<{ regulation_title: string; authority: string; page_number?: number | null; clause_ref?: string | null; content: string }>;
  versions: Array<{ version: string; change_note?: string | null; created_at: string }>;
}
type Filter = "all" | "NEEDS REVIEW" | "VERIFIED" | "incomplete";
type Toast = (t: { title: string; description?: string; variant: "success" | "error" | "info" }) => void;

const REVIEW_KEYS = new Set(["amendments", "reviewer", "confirmation"]);
const OPS: Record<string, string> = {
  ">=": "at least", "<=": "at most", ">": "more than", "<": "less than", "==": "exactly", "!=": "not", between: "between",
  in: "one of", not_in: "not one of", is_true: "must be present", is_false: "must be absent", exists: "must be present",
};
const KIND_LABEL: Record<string, string> = { requirements: "Requires", applicability: "Applies when", selection: "Or when", exceptions: "Except" };

/** The rule's numbers highlighted inside the official text, so a reviewer can compare them at a glance. */
function Highlighted({ text, numbers }: { text: string; numbers: number[] }) {
  if (!numbers.length) return <>{text}</>;
  return (
    <>
      {text.split(/(\d+(?:\.\d+)?)/g).map((p, i) =>
        /^\d/.test(p) && numbers.some((n) => Math.abs(Number(p) - n) < 1e-9) ? (
          <mark key={i} className="rounded-[4px] bg-[var(--accent-soft)] px-1 font-semibold text-[var(--accent-primary)]">{p}</mark>
        ) : (
          <React.Fragment key={i}>{p}</React.Fragment>
        )
      )}
    </>
  );
}

function clauseLine(c: Record<string, unknown>) {
  const v = Array.isArray(c.value) ? (c.value as unknown[]).join(", ") : c.value;
  const max = c.value_max !== undefined && c.value_max !== null ? ` and ${c.value_max}` : "";
  return `${String(c.param)} ${OPS[String(c.op)] || String(c.op)}${v !== undefined && v !== null ? ` ${v}${max}` : ""}${c.unit ? ` ${c.unit}` : ""}`;
}

function StatusChip({ status }: { status: string }) {
  return status === "VERIFIED" ? (
    <Badge variant="pass"><BadgeCheck className="h-3.5 w-3.5" /> Verified</Badge>
  ) : (
    <Badge variant="review"><ShieldQuestion className="h-3.5 w-3.5" /> Needs review</Badge>
  );
}

export default function RuleRegisterPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const { _hasHydrated, token, user, pushToast } = useAppStore();
  const [selected, setSelected] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [search, setSearch] = useState("");

  useEffect(() => {
    if (_hasHydrated && !token) router.push("/login");
  }, [_hasHydrated, token, router]);

  const audit = useQuery({ queryKey: ["rule-audit"], queryFn: () => apiFetch<Audit>("/api/rules/verification-audit"), enabled: Boolean(token) });
  const rows = useMemo(() => {
    const q = search.trim().toLowerCase();
    return (audit.data?.rules || []).filter((r) => {
      if (filter === "incomplete" && r.evidence_done >= r.evidence_total) return false;
      if (filter === "VERIFIED" || filter === "NEEDS REVIEW") { if (r.verification_status !== filter) return false; }
      return !q || r.rule_code.toLowerCase().includes(q) || r.name.toLowerCase().includes(q);
    });
  }, [audit.data, filter, search]);
  const activeId = selected ?? rows[0]?.id ?? null;
  const detail = useQuery({
    queryKey: ["rule-detail", activeId],
    queryFn: () => apiFetch<RuleDetail>(`/api/rules/${activeId}`),
    enabled: Boolean(token && activeId),
  });

  const refresh = async () => {
    await qc.invalidateQueries({ queryKey: ["rule-audit"] });
    await qc.invalidateQueries({ queryKey: ["rule-detail"] });
  };

  if (!token) return null;
  const a = audit.data;
  const complete = (a?.rules || []).filter((r) => r.evidence_done >= r.evidence_total).length;

  return (
    <AppShell>
      <div className="flex flex-col gap-8">
        <PageHeader
          title="Rule Register"
          icon={<ListChecks />}
          subtitle="Every rule the checker uses, next to the official text it comes from. A rule is marked verified only after a named reviewer confirms it against that text."
        />

        <div className="grid gap-4 @xl:grid-cols-2 @5xl:grid-cols-4">
          <StatDisplay label="Active rules" value={a?.total_active ?? "—"} icon={<ScrollText />} tone="accent" />
          <StatDisplay label="Verified" value={a?.by_status.VERIFIED ?? 0} hint="checked against the official text" icon={<BadgeCheck />} tone="success" />
          <StatDisplay label="Needs review" value={a?.by_status["NEEDS REVIEW"] ?? 0} hint="results are shown as provisional" icon={<ShieldQuestion />} tone="warning" />
          <StatDisplay label="Evidence complete" value={a ? `${complete} of ${a.total_active}` : "—"} hint="ready for a reviewer" icon={<ListChecks />} />
        </div>

        {a && a.verified_without_full_evidence.length > 0 && (
          <Callout tone="error" title={`${a.verified_without_full_evidence.length} verified rule(s) lack evidence`}>
            {a.verified_without_full_evidence.map((w) => w.rule_code).join(", ")}. Complete the evidence or withdraw the verification.
          </Callout>
        )}

        <section className="grid gap-6 @4xl:grid-cols-[340px_1fr]" aria-label="Rules">
          <div className="flex min-w-0 flex-col gap-3">
            <Input placeholder="Search code or name" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search rules" />
            <SegmentedControl<Filter>
              size="sm"
              ariaLabel="Filter rules"
              value={filter}
              onChange={setFilter}
              options={[
                { value: "all", label: "All" },
                { value: "NEEDS REVIEW", label: "To review" },
                { value: "VERIFIED", label: "Verified" },
                { value: "incomplete", label: "Missing evidence" },
              ]}
            />
            {audit.isLoading ? (
              <div className="space-y-2">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-20" />)}</div>
            ) : rows.length === 0 ? (
              <EmptyState icon={<FileSearch />} title="No rules" description="No rule matches this filter." />
            ) : (
              <ul className="max-h-[70vh] space-y-1 overflow-y-auto pr-1" data-testid="rule-list">
                {rows.map((r) => (
                  <li key={r.id}>
                    <button
                      type="button"
                      onClick={() => setSelected(r.id)}
                      className={cn(
                        "w-full cursor-pointer rounded-[12px] px-3.5 py-3 text-left transition-colors",
                        r.id === activeId ? "bg-[var(--accent-soft)]" : "hover:bg-[var(--bg-hover)]"
                      )}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[12px] text-[var(--text-secondary)]">{r.rule_code}</span>
                        <StatusChip status={r.verification_status} />
                      </div>
                      <p className="mt-1 line-clamp-2 text-[13.5px] leading-5">{r.name}</p>
                      <div className="mt-2 flex items-center gap-2 text-[11px] text-[var(--text-muted)]">
                        <div className="h-1 flex-1 rounded-full bg-[var(--fill-secondary)]">
                          <div className="h-1 rounded-full bg-[var(--accent-primary)]" style={{ width: `${(100 * r.evidence_done) / r.evidence_total}%` }} />
                        </div>
                        evidence {r.evidence_done}/{r.evidence_total}
                      </div>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="min-w-0">
            {!detail.data ? (
              <EmptyState icon={<FileSearch />} title="Select a rule" description="Pick a rule to see its official source and its verification checklist." />
            ) : (
              <RulePanel key={`${detail.data.rule.id}-${detail.data.versions.length}`} d={detail.data} isAdmin={Boolean(user?.is_admin)} onChanged={refresh} toast={pushToast} />
            )}
          </div>
        </section>
        {a && <p className="text-xs text-[var(--text-muted)]">{a.policy}</p>}
      </div>
    </AppShell>
  );
}

function RulePanel({ d, isAdmin, onChanged, toast }: { d: RuleDetail; isAdmin: boolean; onChanged: () => void; toast: Toast }) {
  const r = d.rule;
  const [ev, setEv] = useState({
    source_organisation: r.source_organisation || "", page_number: r.page_number ? String(r.page_number) : "",
    source_url: r.source_url || "", effective_date: r.effective_date || "", amendment_date: r.amendment_date || "",
    source_document_version: r.source_document_version || "", source_excerpt: r.source_excerpt || "",
  });
  const [rev, setRev] = useState({ reviewer_name: "", reviewer_qualification: "", amendments_checked_through: "", review_note: "", confirm: false });
  const [reason, setReason] = useState("");
  const [busy, setBusy] = useState(false);
  const rase = r.rase_spec || null;
  const clauses = rase
    ? (["requirements", "applicability", "selection", "exceptions"] as const).flatMap((k) => (rase[k] || []).map((c) => ({ kind: k as string, c })))
    : [{ kind: "requirements", c: { param: r.parameter_key, op: r.operator, value: r.threshold_value, value_max: r.threshold_max, unit: r.unit } as Record<string, unknown> }];
  const pdfLink = r.source_url ? (r.page_number && /\.pdf($|\?)/i.test(r.source_url) ? `${r.source_url}#page=${r.page_number}` : r.source_url) : null;
  const meta = r.reviewer_metadata || {};

  const call = async (fn: () => Promise<unknown>, ok: string) => {
    setBusy(true);
    try {
      await fn();
      toast({ title: ok, variant: "success" });
      onChanged();
    } catch (e) {
      toast({ title: "Not saved", description: e instanceof Error ? e.message : "", variant: "error" });
    } finally {
      setBusy(false);
    }
  };
  const saveEvidence = () =>
    call(() => {
      const body: Record<string, unknown> = {};
      for (const [k, v] of Object.entries(ev)) {
        if (k === "page_number") { if (v) body[k] = Number(v); }
        else if (v.trim()) body[k] = v.trim();
      }
      return apiFetch(`/api/rules/${r.id}/evidence`, { method: "PATCH", body: JSON.stringify(body) });
    }, "Evidence saved");
  const verify = () =>
    call(() => apiFetch(`/api/rules/${r.id}/verify`, {
      method: "POST",
      body: JSON.stringify({ reviewer_name: rev.reviewer_name, reviewer_qualification: rev.reviewer_qualification,
        amendments_checked_through: rev.amendments_checked_through, confirm_matches_official_text: rev.confirm, review_note: rev.review_note || null }),
    }), `${r.rule_code} verified`);
  const unverify = () => call(() => apiFetch(`/api/rules/${r.id}/unverify`, { method: "POST", body: JSON.stringify({ reason }) }), "Verification withdrawn");

  return (
    <div className="flex flex-col gap-6" data-testid="rule-panel">
      <Card>
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-[13px] text-[var(--text-secondary)]">{r.rule_code}</span>
          <StatusChip status={r.verification_status} />
          <Badge variant="neutral">Evidence {d.evidence.done}/{d.evidence.total}</Badge>
        </div>
        <h2 className="mt-2 text-[21px] font-semibold tracking-[-0.025em]">{r.name}</h2>
        <p className="mt-1 text-[13px] leading-5 text-[var(--text-secondary)]">
          {r.source_document} · {r.clause_ref}{r.page_number ? ` · page ${r.page_number}` : ""}{r.source_organisation ? ` · ${r.source_organisation}` : ""}
          {r.effective_date ? ` · in force from ${r.effective_date}` : ""}
        </p>
        {r.verification_status === "VERIFIED" && meta.reviewed_by ? (
          <Callout tone="success" className="mt-4" title={`Verified by ${String(meta.reviewed_by)} (${String(meta.reviewer_qualification)})`}>
            On {String(meta.reviewed_at)}; amendments checked through {String(meta.amendments_checked_through)}.
          </Callout>
        ) : meta.status_reason ? (
          <Callout tone="warning" className="mt-4">{String(meta.status_reason)}</Callout>
        ) : null}
      </Card>

      <div className="grid gap-6 @5xl:grid-cols-2" data-testid="side-by-side">
        <Card>
          <CardHeader
            title="Official text"
            description="Copied word for word from the gazette. The rule's numbers are highlighted."
            actions={pdfLink ? (
              <a href={pdfLink} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-[13px] font-medium text-[var(--accent-primary)] hover:underline">
                Open source{r.page_number ? ` at page ${r.page_number}` : ""} <ExternalLink className="h-3.5 w-3.5" />
              </a>
            ) : undefined}
          />
          {r.source_excerpt ? (
            <blockquote className="whitespace-pre-wrap border-l-2 border-[var(--accent-primary)] pl-4 text-[15px] leading-7">
              <Highlighted text={r.source_excerpt} numbers={d.numbers_in_rule} />
            </blockquote>
          ) : (
            <p className="rounded-[12px] bg-[var(--bg-panel)] p-4 text-[13px] text-[var(--text-muted)]">
              The official clause text has not been added yet. Copy it word for word from the gazette.
            </p>
          )}
          {d.source_passages.length > 0 && (
            <details className="mt-4 text-[13px]">
              <summary className="cursor-pointer font-medium text-[var(--text-secondary)]">Matching passages in the uploaded document ({d.source_passages.length})</summary>
              <div className="mt-3 space-y-2">
                {d.source_passages.map((p, i) => (
                  <div key={i} className="rounded-[12px] bg-[var(--bg-panel)] p-3">
                    <div className="mb-1 text-[11px] text-[var(--text-muted)]">{p.regulation_title}{p.clause_ref ? ` · ${p.clause_ref}` : ""}{p.page_number ? ` · page ${p.page_number}` : ""}</div>
                    <p className="whitespace-pre-wrap"><Highlighted text={p.content} numbers={d.numbers_in_rule} /></p>
                  </div>
                ))}
              </div>
            </details>
          )}
        </Card>

        <Card>
          <CardHeader title="How the checker reads it" description="If a number here is not highlighted on the left, the rule and the text disagree." />
          <ul className="space-y-2">
            {clauses.map(({ kind, c }, i) => (
              <li key={i} className="flex flex-wrap items-center gap-2">
                <Badge variant={kind === "requirements" ? "accent" : "neutral"}>{KIND_LABEL[kind] || kind}</Badge>
                <span className="font-mono text-[12.5px]">{clauseLine(c)}</span>
              </li>
            ))}
          </ul>
          {r.plain_language && <p className="mt-4 text-[13px] leading-5 text-[var(--text-secondary)]">{r.plain_language}</p>}
        </Card>
      </div>

      <Card>
        <CardHeader title="Verification checklist" description="All items must be ticked before the rule can be marked verified." />
        <ul className="grid gap-x-6 gap-y-2.5 @2xl:grid-cols-2" data-testid="checklist">
          {d.checklist.map((c) => {
            const reviewer = REVIEW_KEYS.has(c.key);
            return (
              <li key={c.key} className="flex gap-2.5 text-[13.5px]">
                {c.ok ? <CircleCheck className="mt-0.5 h-4 w-4 shrink-0 text-[var(--status-pass)]" /> : <CircleDashed className="mt-0.5 h-4 w-4 shrink-0 text-[var(--text-muted)]" />}
                <span className={c.ok ? "" : "text-[var(--text-secondary)]"}>
                  {c.label}{reviewer && !c.ok ? <span className="text-[var(--text-muted)]"> (at verification)</span> : null}
                  {c.detail && !reviewer && <span className="block text-xs text-[var(--text-muted)]">{c.detail}</span>}
                </span>
              </li>
            );
          })}
        </ul>
      </Card>

      {isAdmin ? (
        <div className="grid gap-6 @5xl:grid-cols-2">
          <Card className="flex flex-col gap-4">
            <CardHeader className="mb-0" title="Evidence" description={r.verification_status === "VERIFIED" ? "Saving changes withdraws the verification." : "Each save is kept as a new version."} />
            <div className="grid gap-3 @xl:grid-cols-2">
              <Field label="Issuing authority"><Input value={ev.source_organisation} onChange={(e) => setEv({ ...ev, source_organisation: e.target.value })} /></Field>
              <Field label="Page"><Input inputMode="numeric" value={ev.page_number} onChange={(e) => setEv({ ...ev, page_number: e.target.value.replace(/\D/g, "") })} /></Field>
              <Field label="Official URL" description="Gazette PDF or government web page" className="@xl:col-span-2">
                <Input value={ev.source_url} onChange={(e) => setEv({ ...ev, source_url: e.target.value })} />
              </Field>
              <Field label="Effective date"><Input type="date" value={ev.effective_date} onChange={(e) => setEv({ ...ev, effective_date: e.target.value })} /></Field>
              <Field label="Latest amendment"><Input type="date" value={ev.amendment_date} onChange={(e) => setEv({ ...ev, amendment_date: e.target.value })} /></Field>
              <Field label="Document version" className="@xl:col-span-2">
                <Input placeholder="e.g. G.O.Ms.No.119 (2017)" value={ev.source_document_version} onChange={(e) => setEv({ ...ev, source_document_version: e.target.value })} />
              </Field>
              <Field label="Official clause text" className="@xl:col-span-2">
                <Textarea rows={4} value={ev.source_excerpt} onChange={(e) => setEv({ ...ev, source_excerpt: e.target.value })} placeholder="Copy the clause word for word" />
              </Field>
            </div>
            <div className="flex justify-end"><Button variant="secondary" onClick={saveEvidence} loading={busy}>Save evidence</Button></div>
          </Card>

          <Card className="flex flex-col gap-4">
            {r.verification_status === "VERIFIED" ? (
              <>
                <CardHeader className="mb-0" icon={<ShieldOff />} title="Withdraw verification" description="For example when an amendment changes the clause." />
                <Field label="Reason"><Input value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
                <div className="flex justify-end"><Button variant="danger" onClick={unverify} loading={busy} disabled={reason.trim().length < 5}>Withdraw</Button></div>
              </>
            ) : (
              <>
                <CardHeader className="mb-0" icon={<BadgeCheck />} title="Verify against the official text" description="Refused, with the missing items listed, until the checklist is complete." />
                <div className="grid gap-3 @xl:grid-cols-2">
                  <Field label="Reviewer name"><Input value={rev.reviewer_name} onChange={(e) => setRev({ ...rev, reviewer_name: e.target.value })} /></Field>
                  <Field label="Qualification"><Input placeholder="e.g. Town planner" value={rev.reviewer_qualification} onChange={(e) => setRev({ ...rev, reviewer_qualification: e.target.value })} /></Field>
                  <Field label="Amendments checked up to" className="@xl:col-span-2">
                    <Input type="date" value={rev.amendments_checked_through} onChange={(e) => setRev({ ...rev, amendments_checked_through: e.target.value })} />
                  </Field>
                  <Field label="Note (optional)" className="@xl:col-span-2"><Input value={rev.review_note} onChange={(e) => setRev({ ...rev, review_note: e.target.value })} /></Field>
                </div>
                <label className="flex cursor-pointer items-start gap-2.5 text-[13.5px]">
                  <input type="checkbox" className="mt-0.5 h-4 w-4 accent-[var(--accent-primary)]" checked={rev.confirm} onChange={(e) => setRev({ ...rev, confirm: e.target.checked })} />
                  I compared this rule with the official text and it says the same thing.
                </label>
                <div className="flex justify-end"><Button onClick={verify} loading={busy} data-testid="verify-rule">Mark as verified</Button></div>
              </>
            )}
          </Card>
        </div>
      ) : (
        <Callout tone="neutral">Only an administrator can add evidence or verify a rule.</Callout>
      )}

      <Card>
        <CardHeader icon={<History />} title="History" />
        <ul className="space-y-1.5 text-[13px] text-[var(--text-secondary)]">
          {d.versions.map((v, i) => (
            <li key={i}><span className="tabular-nums text-[var(--text-muted)]">{new Date(v.created_at).toLocaleString()}</span> · v{v.version} · {v.change_note || "—"}</li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
