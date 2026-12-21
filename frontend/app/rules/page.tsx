"use client";

import React, { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { BadgeCheck, CircleCheck, CircleDashed, ExternalLink, FileSearch, History, ShieldAlert, ShieldOff } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import { Badge, Button, Card, EmptyState, Input, PageHeader, Select, StatDisplay, cn } from "@/components/ui/primitives";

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

const REVIEW_KEYS = new Set(["amendments", "reviewer", "confirmation"]);
const statusVariant = (s: string) => (s === "VERIFIED" ? "pass" : s === "PARTIALLY VERIFIED" ? "info" : "unknown") as "pass" | "info" | "unknown";
const OPS: Record<string, string> = { ">=": "at least", "<=": "at most", ">": "more than", "<": "less than", "==": "exactly", between: "between", in: "one of", is_true: "must be present", is_false: "must be absent", exists: "must be present" };

/** Highlight the rule's numbers inside the official text, so a reviewer can check them at a glance. */
function Highlighted({ text, numbers }: { text: string; numbers: number[] }) {
  if (!numbers.length) return <>{text}</>;
  const parts = text.split(/(\d+(?:\.\d+)?)/g);
  return (
    <>
      {parts.map((p, i) =>
        /^\d/.test(p) && numbers.some((n) => Math.abs(Number(p) - n) < 1e-9) ? (
          <mark key={i} className="rounded-[2px] bg-[var(--text-primary)] px-0.5 text-[var(--bg-base)]">{p}</mark>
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

export default function RuleRegisterPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const { _hasHydrated, token, user, pushToast } = useAppStore();
  const [selected, setSelected] = useState<string | null>(null);
  const [filter, setFilter] = useState<"all" | "VERIFIED" | "NEEDS REVIEW" | "incomplete">("all");
  const [search, setSearch] = useState("");

  useEffect(() => {
    if (_hasHydrated && !token) router.push("/login");
  }, [_hasHydrated, token, router]);

  const audit = useQuery({ queryKey: ["rule-audit"], queryFn: () => apiFetch<Audit>("/api/rules/verification-audit"), enabled: Boolean(token) });
  const rows = useMemo(() => {
    const q = search.trim().toLowerCase();
    return (audit.data?.rules || []).filter((r) => {
      if (filter === "incomplete" && r.evidence_done >= r.evidence_total) return false;
      if (filter !== "all" && filter !== "incomplete" && r.verification_status !== filter) return false;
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
      <div className="space-y-6">
        <PageHeader
          title="Rule Register"
          subtitle="Every rule the checker uses, next to the official text it comes from. A rule is marked verified only after a named reviewer confirms it against that text."
        />

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <StatDisplay label="Active rules" value={a?.total_active ?? "—"} />
          <StatDisplay label="Verified" value={a?.by_status.VERIFIED ?? 0} hint="checked against the official text" />
          <StatDisplay label="Needs review" value={a?.by_status["NEEDS REVIEW"] ?? 0} hint="results shown as provisional" />
          <StatDisplay label="Evidence complete" value={a ? `${complete} of ${a.total_active}` : "—"} hint="ready for a reviewer" />
        </div>

        {a && a.verified_without_full_evidence.length > 0 && (
          <div className="status-review flex gap-2 rounded-[6px] p-3 text-sm" role="alert">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
            <span>
              {a.verified_without_full_evidence.length} rule(s) are marked verified but lack evidence:{" "}
              {a.verified_without_full_evidence.map((w) => w.rule_code).join(", ")}. Withdraw or complete them.
            </span>
          </div>
        )}

        <div className="grid gap-5 lg:grid-cols-[360px_1fr]">
          <section className="space-y-3">
            <div className="flex gap-2">
              <Input placeholder="Search code or name" value={search} onChange={(e) => setSearch(e.target.value)} aria-label="Search rules" />
              <Select value={filter} onChange={(e) => setFilter(e.target.value as typeof filter)} aria-label="Filter rules" className="w-40">
                <option value="all">All</option>
                <option value="NEEDS REVIEW">Needs review</option>
                <option value="VERIFIED">Verified</option>
                <option value="incomplete">Evidence missing</option>
              </Select>
            </div>
            {audit.isLoading ? (
              <p className="text-sm text-[var(--text-muted)]">Loading…</p>
            ) : rows.length === 0 ? (
              <EmptyState icon={<FileSearch className="h-5 w-5" />} title="No rules" description="No rule matches this filter." />
            ) : (
              <ul className="max-h-[70vh] space-y-1.5 overflow-y-auto pr-1" data-testid="rule-list">
                {rows.map((r) => (
                  <li key={r.id}>
                    <button
                      type="button"
                      onClick={() => setSelected(r.id)}
                      className={cn(
                        "w-full rounded-[6px] border p-3 text-left transition-colors",
                        r.id === activeId ? "border-[var(--border-strong)] bg-[var(--bg-panel)]" : "border-[var(--border-subtle)] hover:bg-[var(--bg-panel)]"
                      )}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-xs">{r.rule_code}</span>
                        <Badge variant={statusVariant(r.verification_status)}>{r.verification_status === "VERIFIED" ? "Verified" : "Needs review"}</Badge>
                      </div>
                      <p className="mt-1 line-clamp-2 text-sm">{r.name}</p>
                      <div className="mt-2 flex items-center gap-2 text-[11px] text-[var(--text-muted)]">
                        <div className="h-1 flex-1 rounded-full bg-[var(--bg-panel)]">
                          <div className="h-1 rounded-full bg-[var(--text-primary)]" style={{ width: `${(100 * r.evidence_done) / r.evidence_total}%` }} />
                        </div>
                        evidence {r.evidence_done}/{r.evidence_total}
                      </div>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section>
            {!detail.data ? (
              <EmptyState icon={<FileSearch className="h-5 w-5" />} title="Select a rule" description="Pick a rule to see its official source and its checklist." />
            ) : (
              <RulePanel key={`${detail.data.rule.id}-${detail.data.versions.length}`} d={detail.data} isAdmin={Boolean(user?.is_admin)}
                onChanged={refresh} toast={pushToast} />
            )}
          </section>
        </div>
        {a && <p className="text-xs text-[var(--text-muted)]">{a.policy}</p>}
      </div>
    </AppShell>
  );
}

type Toast = (t: { title: string; description?: string; variant: "success" | "error" | "info" }) => void;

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
    ? (["requirements", "applicability", "selection", "exceptions"] as const).flatMap((k) => (rase[k] || []).map((c) => ({ kind: k, c })))
    : [{ kind: "requirements" as const, c: { param: r.parameter_key, op: r.operator, value: r.threshold_value, value_max: r.threshold_max, unit: r.unit } }];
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
    <div className="space-y-5" data-testid="rule-panel">
      <Card className="space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-mono text-sm">{r.rule_code}</span>
          <Badge variant={statusVariant(r.verification_status)}>{r.verification_status}</Badge>
          <Badge variant="neutral">Evidence {d.evidence.done}/{d.evidence.total}</Badge>
        </div>
        <h2 className="text-base font-semibold">{r.name}</h2>
        <p className="text-xs text-[var(--text-secondary)]">
          {r.source_document} · {r.clause_ref}{r.page_number ? ` · page ${r.page_number}` : ""}{r.source_organisation ? ` · ${r.source_organisation}` : ""}
          {r.effective_date ? ` · in force from ${r.effective_date}` : ""}
        </p>
        {r.verification_status === "VERIFIED" && meta.reviewed_by ? (
          <p className="flex items-center gap-1.5 text-xs"><BadgeCheck className="h-3.5 w-3.5" />
            Verified by {String(meta.reviewed_by)} ({String(meta.reviewer_qualification)}) on {String(meta.reviewed_at)}; amendments checked through {String(meta.amendments_checked_through)}.
          </p>
        ) : meta.status_reason ? (
          <p className="text-xs text-[var(--text-muted)]">{String(meta.status_reason)}</p>
        ) : null}
      </Card>

      <div className="grid gap-4 xl:grid-cols-2" data-testid="side-by-side">
        <Card className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h3 className="text-sm font-semibold">Official text</h3>
            {pdfLink && (
              <a href={pdfLink} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-xs underline underline-offset-2">
                Open source{r.page_number ? ` at page ${r.page_number}` : ""} <ExternalLink className="h-3 w-3" />
              </a>
            )}
          </div>
          {r.source_excerpt ? (
            <blockquote className="whitespace-pre-wrap border-l-2 border-[var(--border-strong)] pl-3 text-sm leading-relaxed">
              <Highlighted text={r.source_excerpt} numbers={d.numbers_in_rule} />
            </blockquote>
          ) : (
            <p className="rounded-[4px] border border-dashed border-[var(--border-subtle)] p-3 text-xs text-[var(--text-muted)]">
              The official clause text has not been added yet. Copy it word for word from the gazette.
            </p>
          )}
          {d.source_passages.length > 0 && (
            <details className="text-xs">
              <summary className="cursor-pointer text-[var(--text-secondary)]">Matching passages in the uploaded document ({d.source_passages.length})</summary>
              <div className="mt-2 space-y-2">
                {d.source_passages.map((p, i) => (
                  <div key={i} className="surface-panel p-2.5">
                    <div className="mb-1 text-[11px] text-[var(--text-muted)]">{p.regulation_title}{p.clause_ref ? ` · ${p.clause_ref}` : ""}{p.page_number ? ` · page ${p.page_number}` : ""}</div>
                    <p className="whitespace-pre-wrap"><Highlighted text={p.content} numbers={d.numbers_in_rule} /></p>
                  </div>
                ))}
              </div>
            </details>
          )}
        </Card>

        <Card className="space-y-3">
          <h3 className="text-sm font-semibold">How the checker reads it</h3>
          <ul className="space-y-1.5 text-sm">
            {clauses.map(({ kind, c }, i) => (
              <li key={i} className="flex gap-2">
                <Badge variant="neutral" className="shrink-0">{kind === "requirements" ? "Requires" : kind === "applicability" ? "Applies when" : kind === "selection" ? "Or when" : "Except"}</Badge>
                <span className="font-mono text-xs leading-6">{clauseLine(c)}</span>
              </li>
            ))}
          </ul>
          {r.plain_language && <p className="text-xs text-[var(--text-secondary)]">Plain language: {r.plain_language}</p>}
          <p className="text-xs text-[var(--text-muted)]">Highlighted numbers on the left are the ones this rule uses. If a number is not highlighted, the rule and the text disagree.</p>
        </Card>
      </div>

      <Card className="space-y-3">
        <h3 className="text-sm font-semibold">Verification checklist</h3>
        <ul className="grid gap-1.5 sm:grid-cols-2" data-testid="checklist">
          {d.checklist.map((c) => {
            const reviewer = REVIEW_KEYS.has(c.key);
            return (
              <li key={c.key} className="flex gap-2 text-sm">
                {c.ok ? <CircleCheck className="mt-0.5 h-4 w-4 shrink-0" /> : <CircleDashed className="mt-0.5 h-4 w-4 shrink-0 text-[var(--text-muted)]" />}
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
        <div className="grid gap-4 xl:grid-cols-2">
          <Card className="space-y-3">
            <h3 className="text-sm font-semibold">Evidence</h3>
            <div className="grid gap-2 sm:grid-cols-2">
              <Input placeholder="Issuing authority" value={ev.source_organisation} onChange={(e) => setEv({ ...ev, source_organisation: e.target.value })} />
              <Input placeholder="Page" inputMode="numeric" value={ev.page_number} onChange={(e) => setEv({ ...ev, page_number: e.target.value.replace(/\D/g, "") })} />
              <Input placeholder="Official URL (gazette / government site)" className="sm:col-span-2" value={ev.source_url} onChange={(e) => setEv({ ...ev, source_url: e.target.value })} />
              <label className="text-xs text-[var(--text-secondary)]">Effective date
                <Input type="date" value={ev.effective_date} onChange={(e) => setEv({ ...ev, effective_date: e.target.value })} />
              </label>
              <label className="text-xs text-[var(--text-secondary)]">Latest amendment date
                <Input type="date" value={ev.amendment_date} onChange={(e) => setEv({ ...ev, amendment_date: e.target.value })} />
              </label>
              <Input placeholder="Document version, e.g. G.O.Ms.No.119 (2017)" className="sm:col-span-2" value={ev.source_document_version} onChange={(e) => setEv({ ...ev, source_document_version: e.target.value })} />
            </div>
            <textarea
              className="min-h-[110px] w-full rounded-[4px] border border-[var(--border-subtle)] bg-[var(--bg-base)] p-2.5 text-sm"
              placeholder="Official clause text, copied word for word"
              value={ev.source_excerpt}
              onChange={(e) => setEv({ ...ev, source_excerpt: e.target.value })}
              aria-label="Official clause text"
            />
            <div className="flex items-center justify-between gap-2">
              <p className="text-xs text-[var(--text-muted)]">{r.verification_status === "VERIFIED" ? "Saving changes withdraws the verification." : "Saved as a new version."}</p>
              <Button size="sm" variant="outline" onClick={saveEvidence} disabled={busy}>Save evidence</Button>
            </div>
          </Card>

          <Card className="space-y-3">
            {r.verification_status === "VERIFIED" ? (
              <>
                <h3 className="flex items-center gap-2 text-sm font-semibold"><ShieldOff className="h-4 w-4" /> Withdraw verification</h3>
                <Input placeholder="Reason, e.g. amendment found" value={reason} onChange={(e) => setReason(e.target.value)} />
                <div className="flex justify-end"><Button size="sm" variant="outline" onClick={unverify} disabled={busy || reason.trim().length < 5}>Withdraw</Button></div>
              </>
            ) : (
              <>
                <h3 className="flex items-center gap-2 text-sm font-semibold"><BadgeCheck className="h-4 w-4" /> Verify against the official text</h3>
                <div className="grid gap-2 sm:grid-cols-2">
                  <Input placeholder="Reviewer name" value={rev.reviewer_name} onChange={(e) => setRev({ ...rev, reviewer_name: e.target.value })} />
                  <Input placeholder="Qualification, e.g. Town planner" value={rev.reviewer_qualification} onChange={(e) => setRev({ ...rev, reviewer_qualification: e.target.value })} />
                  <label className="text-xs text-[var(--text-secondary)] sm:col-span-2">Amendments checked up to
                    <Input type="date" value={rev.amendments_checked_through} onChange={(e) => setRev({ ...rev, amendments_checked_through: e.target.value })} />
                  </label>
                  <Input placeholder="Note (optional)" className="sm:col-span-2" value={rev.review_note} onChange={(e) => setRev({ ...rev, review_note: e.target.value })} />
                </div>
                <label className="flex items-start gap-2 text-sm">
                  <input type="checkbox" className="mt-1 accent-current" checked={rev.confirm} onChange={(e) => setRev({ ...rev, confirm: e.target.checked })} />
                  I compared this rule with the official text and it says the same thing.
                </label>
                <div className="flex justify-end"><Button size="sm" onClick={verify} disabled={busy} data-testid="verify-rule">Mark as verified</Button></div>
              </>
            )}
          </Card>
        </div>
      ) : (
        <p className="text-xs text-[var(--text-muted)]">Only an administrator can add evidence or verify a rule.</p>
      )}

      <Card className="space-y-2">
        <h3 className="flex items-center gap-2 text-sm font-semibold"><History className="h-4 w-4" /> History</h3>
        <ul className="space-y-1 text-xs text-[var(--text-secondary)]">
          {d.versions.map((v, i) => (
            <li key={i}><span className="tabular-nums text-[var(--text-muted)]">{new Date(v.created_at).toLocaleString()}</span> · v{v.version} · {v.change_note || "—"}</li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
