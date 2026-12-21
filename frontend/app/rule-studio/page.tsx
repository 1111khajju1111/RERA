"use client";

import React, { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileText, FlaskConical, Plus, Trash2, Wand2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch, downloadProtectedFile } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import { Badge, Button, Card, EmptyState, Input, PageHeader, Select, StatusBadge, cn } from "@/components/ui/primitives";
import { useJurisdictions } from "@/components/JurisdictionSelector";
import { DecisionTrace, type TraceEntry } from "@/components/DecisionTrace";
import { ConfidenceBadge, ConfidencePanel, LearningLoopPanel } from "@/features/rule-studio/LearningLoopPanel";

type Kind = "requirements" | "applicability" | "selection" | "exceptions";
interface Clause { id?: string; param: string; op: string; value?: number | string | string[]; value_max?: number | null; unit?: string; text?: string }
interface Rase { requirements: Clause[]; applicability: Clause[]; selection: Clause[]; exceptions: Clause[]; requirement_logic?: string }
interface Draft {
  id: string; source_text: string; source_document?: string | null; clause_ref?: string | null; page_number?: number | null;
  source_url?: string | null; state_code?: string | null; extractor: string; rase_spec: Rase; validation_errors: string[];
  status: "DRAFT" | "APPROVED" | "REJECTED"; review_notes?: string | null; created_at: string;
  confidence?: number | null; confidence_pool?: "HIGH" | "LOW" | null; confidence_signals?: Record<string, unknown>;
  learning_round?: number; examples_used?: number; edited_by_expert?: boolean;
}
interface Status {
  extractors: Record<string, { available: boolean; description: string; reason?: string | null; model?: string }>;
  known_parameters: string[]; occupancy_types: string[]; is_admin: boolean; notice: string;
}

const KINDS: Array<{ key: Kind; title: string; help: string }> = [
  { key: "applicability", title: "Applies when (all must hold)", help: "Conditions that decide whether the rule is relevant, e.g. dwelling above 50 sq.m." },
  { key: "selection", title: "Or applies when (any one)", help: "Alternative situations; leave empty if none." },
  { key: "exceptions", title: "Exempt if (any one)", help: "Situations where the rule does not apply." },
  { key: "requirements", title: "Requires (all must hold)", help: "What the building must satisfy." },
];
const OPS = [">=", "<=", ">", "<", "==", "!=", "between", "in", "not_in", "is_true", "is_false", "exists"];
const UNITS = ["m", "cm", "mm", "sqm", "%", "ratio", "spaces", "bool", ""];

export default function RuleStudioPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const { _hasHydrated, token, pushToast } = useAppStore();
  const { data: jur } = useJurisdictions();
  const [text, setText] = useState("");
  const [extractor, setExtractor] = useState<"heuristic" | "llm">("heuristic");
  const [src, setSrc] = useState({ source_document: "", clause_ref: "", page_number: "", source_url: "", state_code: "AP" });
  const [busy, setBusy] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [useStructure, setUseStructure] = useState(true);
  const [order, setOrder] = useState<"low_first" | "high_first" | "newest">("low_first");

  useEffect(() => {
    if (_hasHydrated && !token) router.push("/login");
  }, [_hasHydrated, token, router]);

  const status = useQuery({ queryKey: ["studio-status"], queryFn: () => apiFetch<Status>("/api/rule-studio/status"), enabled: Boolean(token) });
  const drafts = useQuery({
    queryKey: ["studio-drafts", order],
    queryFn: () => apiFetch<Draft[]>(`/api/rule-studio/drafts?order=${order}`),
    enabled: Boolean(token),
  });
  const selected = useMemo(() => drafts.data?.find((d) => d.id === selectedId) || drafts.data?.[0] || null, [drafts.data, selectedId]);

  const extract = async () => {
    setBusy(true);
    try {
      const out = await apiFetch<Draft[]>("/api/rule-studio/extract", {
        method: "POST",
        body: JSON.stringify({
          text, extractor, split_clauses: true, use_structure: useStructure,
          source_document: src.source_document || null, clause_ref: src.clause_ref || null,
          page_number: src.page_number ? Number(src.page_number) : null, source_url: src.source_url || null,
          state_code: src.state_code || null,
        }),
      });
      pushToast({ title: `Created ${out.length} draft rule${out.length === 1 ? "" : "s"}`, description: "Review each one before approving.", variant: "success" });
      await qc.invalidateQueries({ queryKey: ["studio-drafts"] });
      await qc.invalidateQueries({ queryKey: ["studio-learning"] });
      setSelectedId(out[0]?.id ?? null);
    } catch (e) {
      pushToast({ title: "Could not create drafts", description: e instanceof Error ? e.message : "", variant: "error" });
    } finally {
      setBusy(false);
    }
  };

  if (!token) return null;
  const llm = status.data?.extractors.llm;

  return (
    <AppShell>
      <div className="space-y-8">
        <PageHeader
          title="Rule Studio"
          subtitle="Turn regulation text into rules the checker can run. Every rule is reviewed by a person before it can be used, and starts as 'not yet verified'."
        />

        <Card className="space-y-4">
          <div>
            <h2 className="text-base font-semibold">1. Paste regulation text</h2>
            <p className="text-sm text-[var(--text-secondary)]">One or more sentences from an official document. Each sentence with “shall”, “minimum” or similar becomes one draft.</p>
          </div>
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={5}
            data-testid="studio-text"
            placeholder="For example: In educational buildings the corridor shall not be less than 1.50 m wide."
            className="w-full rounded-[4px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-3 text-sm placeholder:text-[var(--text-muted)]"
          />
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            <Input placeholder="Source document" value={src.source_document} onChange={(e) => setSrc({ ...src, source_document: e.target.value })} aria-label="Source document" />
            <Input placeholder="Clause / table" value={src.clause_ref} onChange={(e) => setSrc({ ...src, clause_ref: e.target.value })} aria-label="Clause reference" />
            <Input placeholder="Page" inputMode="numeric" value={src.page_number} onChange={(e) => setSrc({ ...src, page_number: e.target.value.replace(/\D/g, "") })} aria-label="Page number" />
            <Input placeholder="Official URL" value={src.source_url} onChange={(e) => setSrc({ ...src, source_url: e.target.value })} aria-label="Official source URL" />
            <Select value={src.state_code} onChange={(e) => setSrc({ ...src, state_code: e.target.value })} aria-label="State or UT">
              <option value="">Central (all India)</option>
              {(jur?.items || []).map((j) => <option key={j.code} value={j.code}>{j.name}</option>)}
            </Select>
          </div>
          <fieldset className="flex flex-wrap gap-2" aria-label="Converter">
            {(["heuristic", "llm"] as const).map((x) => {
              const info = status.data?.extractors[x];
              const disabled = x === "llm" && !info?.available;
              return (
                <label key={x} className={cn("flex cursor-pointer items-start gap-2 rounded-[4px] border p-3 text-sm",
                  extractor === x ? "border-[var(--text-primary)]" : "border-[var(--border-subtle)]", disabled && "cursor-not-allowed opacity-60")}>
                  <input type="radio" className="mt-1 accent-current" checked={extractor === x} disabled={disabled} onChange={() => setExtractor(x)} />
                  <span>
                    <b>{x === "heuristic" ? "Rule-based converter" : `AI converter${info?.model ? ` (${info.model})` : ""}`}</b>
                    <span className="block max-w-sm text-xs text-[var(--text-muted)]">{disabled ? `Not available: ${info?.reason}` : info?.description}</span>
                  </span>
                </label>
              );
            })}
          </fieldset>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <label className="flex items-center gap-2 text-sm text-[var(--text-secondary)]">
              <input type="checkbox" className="accent-current" checked={useStructure} onChange={(e) => setUseStructure(e.target.checked)} data-testid="studio-structure" />
              Detect rule numbers, sub-clauses and tables (fills the clause reference for each draft)
            </label>
            <Button onClick={extract} disabled={busy || text.trim().length < 10} data-testid="studio-extract">
              <Wand2 className="h-4 w-4" />
              {busy ? "Creating drafts…" : "Create draft rules"}
            </Button>
          </div>
        </Card>

        <section className="grid gap-6 lg:grid-cols-[300px_1fr]" aria-label="Drafts">
          <div className="space-y-2">
            <div className="flex items-end justify-between gap-2">
              <h2 className="text-base font-semibold">2. Review drafts</h2>
              <Select value={order} onChange={(e) => setOrder(e.target.value as typeof order)} aria-label="Review order" className="py-1 text-xs" data-testid="review-order">
                <option value="low_first">Least sure first</option>
                <option value="high_first">Most sure first</option>
                <option value="newest">Newest first</option>
              </Select>
            </div>
            <p className="text-xs text-[var(--text-muted)]">Reviewing the least sure drafts first teaches the converter fastest (experiment E4).</p>
            {!drafts.data?.length ? (
              <p className="text-sm text-[var(--text-muted)]">Drafts you create appear here.</p>
            ) : (
              <ul className="max-h-[560px] space-y-1 overflow-y-auto">
                {drafts.data.map((d) => (
                  <li key={d.id}>
                    <button onClick={() => setSelectedId(d.id)}
                      className={cn("w-full rounded-[4px] border px-3 py-2 text-left text-sm", selected?.id === d.id ? "border-[var(--text-primary)] bg-[var(--bg-panel)]" : "border-[var(--border-subtle)] hover:bg-[var(--bg-panel)]")}>
                      <span className="line-clamp-2">{d.source_text}</span>
                      <span className="mt-1 flex flex-wrap gap-1.5">
                        <Badge variant={d.status === "APPROVED" ? "pass" : d.status === "REJECTED" ? "na" : "review"}>{d.status === "DRAFT" ? "To review" : d.status === "APPROVED" ? "Approved" : "Rejected"}</Badge>
                        {d.status === "DRAFT" && <ConfidenceBadge score={d.confidence} pool={d.confidence_pool} />}
                        {d.validation_errors.length > 0 && d.status === "DRAFT" && <Badge variant="unknown">{d.validation_errors.length} note{d.validation_errors.length > 1 ? "s" : ""}</Badge>}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
          {selected ? (
            <DraftEditor key={`${selected.id}-${selected.learning_round ?? 0}`} draft={selected} status={status.data} onChanged={() => {
              qc.invalidateQueries({ queryKey: ["studio-drafts"] });
              qc.invalidateQueries({ queryKey: ["studio-learning"] });
            }} />
          ) : (
            <EmptyState icon={<FileText className="h-5 w-5" />} title="No draft selected" description="Paste some regulation text above to create your first draft rule." />
          )}
        </section>

        <LearningLoopPanel isAdmin={Boolean(status.data?.is_admin)} onRoundDone={() => qc.invalidateQueries({ queryKey: ["studio-drafts"] })} />
      </div>
    </AppShell>
  );
}

function DraftEditor({ draft, status, onChanged }: { draft: Draft; status?: Status; onChanged: () => void }) {
  const pushToast = useAppStore((s) => s.pushToast);
  const [rase, setRase] = useState<Rase>(() => ({
    ...draft.rase_spec,
    requirements: draft.rase_spec?.requirements || [],
    applicability: draft.rase_spec?.applicability || [],
    selection: draft.rase_spec?.selection || [],
    exceptions: draft.rase_spec?.exceptions || [],
  }));
  const [dirty, setDirty] = useState(false);
  const [testVals, setTestVals] = useState<Record<string, string>>({});
  const [occ, setOcc] = useState("");
  const [testRes, setTestRes] = useState<{ status: string; plain_explanation: string; trace: TraceEntry[] } | null>(null);
  const [appr, setAppr] = useState({ rule_code: "", name: draft.source_text.slice(0, 80), category: "Extracted rule", severity: "High" });
  const editable = draft.status === "DRAFT";
  const params = Array.from(new Set(KINDS.flatMap((k) => rase[k.key].map((c) => c.param)).filter((p) => p && !p.startsWith("context."))));
  const needsOcc = KINDS.some((k) => rase[k.key].some((c) => c.param === "context.occupancy_type"));

  const update = (kind: Kind, i: number, patch: Partial<Clause>) => {
    setRase((r) => ({ ...r, [kind]: r[kind].map((c, j) => (j === i ? { ...c, ...patch } : c)) }));
    setDirty(true);
  };
  const add = (kind: Kind) => {
    const prefix = { requirements: "R", applicability: "A", selection: "S", exceptions: "E" }[kind];
    setRase((r) => ({ ...r, [kind]: [...r[kind], { id: `${prefix}${r[kind].length + 1}`, param: "", op: ">=", value: 0, unit: "m" }] }));
    setDirty(true);
  };
  const remove = (kind: Kind, i: number) => {
    setRase((r) => ({ ...r, [kind]: r[kind].filter((_, j) => j !== i) }));
    setDirty(true);
  };

  const call = async (path: string, body: unknown, ok: string) => {
    try {
      const res = await apiFetch<unknown>(path, { method: path.endsWith("test") || path.endsWith("approve") || path.endsWith("reject") ? "POST" : "PATCH", body: JSON.stringify(body) });
      if (ok) pushToast({ title: ok, variant: "success" });
      onChanged();
      return res;
    } catch (e) {
      pushToast({ title: "That did not work", description: e instanceof Error ? e.message : "", variant: "error" });
      return null;
    }
  };

  const runTest = async () => {
    const parameters = Object.fromEntries(params.filter((p) => testVals[p] !== undefined && testVals[p] !== "").map((p) => {
      const unit = KINDS.flatMap((k) => rase[k.key]).find((c) => c.param === p)?.unit || "";
      const raw = testVals[p];
      return [p, { value: unit === "bool" ? raw === "1" || raw.toLowerCase() === "yes" : Number(raw), unit }];
    }));
    const res = await call(`/api/rule-studio/drafts/${draft.id}/test`, { parameters, context: occ ? { occupancy_type: occ } : {} }, "");
    if (res) setTestRes(res as typeof testRes);
  };

  return (
    <Card className="space-y-5" data-testid="draft-editor">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs text-[var(--text-muted)]">Source text · {draft.extractor} · {draft.source_document || "no source document"} {draft.clause_ref || ""}</p>
          <blockquote className="mt-1 border-l-2 border-[var(--text-primary)] pl-3 text-sm">{draft.source_text}</blockquote>
        </div>
        <Button size="sm" variant="outline" onClick={() => downloadProtectedFile(`/api/rule-studio/drafts/${draft.id}/export`, `rase_${draft.id.slice(0, 8)}.yaml`)}>
          <Download className="h-3.5 w-3.5" /> YAML
        </Button>
      </div>

      <ConfidencePanel score={draft.confidence} pool={draft.confidence_pool} signals={draft.confidence_signals}
        round={draft.learning_round} examplesUsed={draft.examples_used} edited={draft.edited_by_expert} />

      {draft.validation_errors.length > 0 && (
        <ul className="status-review list-disc space-y-0.5 rounded-[4px] py-2 pl-8 pr-3 text-xs">
          {draft.validation_errors.map((e) => <li key={e}>{e}</li>)}
        </ul>
      )}

      {KINDS.map((k) => (
        <div key={k.key}>
          <div className="mb-1 flex items-end justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold">{k.title}</h3>
              <p className="text-xs text-[var(--text-muted)]">{k.help}</p>
            </div>
            {editable && <Button size="sm" variant="ghost" onClick={() => add(k.key)}><Plus className="h-3.5 w-3.5" /> Add</Button>}
          </div>
          {rase[k.key].length === 0 ? (
            <p className="rounded-[4px] border border-dashed border-[var(--border-subtle)] px-3 py-2 text-xs text-[var(--text-muted)]">None</p>
          ) : (
            <div className="space-y-1.5">
              {rase[k.key].map((c, i) => (
                <div key={i} className="grid grid-cols-2 gap-1.5 sm:grid-cols-[52px_1.6fr_92px_1fr_76px_32px]">
                  <span className="self-center text-xs font-semibold text-[var(--text-muted)]">{c.id}</span>
                  <Select disabled={!editable} value={c.param} onChange={(e) => update(k.key, i, { param: e.target.value })} aria-label="Quantity">
                    <option value="">Choose quantity…</option>
                    {(status?.known_parameters || []).map((p) => <option key={p} value={p}>{p}</option>)}
                    {c.param && !(status?.known_parameters || []).includes(c.param) && <option value={c.param}>{c.param}</option>}
                  </Select>
                  <Select disabled={!editable} value={c.op} onChange={(e) => update(k.key, i, { op: e.target.value })} aria-label="Comparison">
                    {OPS.map((o) => <option key={o} value={o}>{o}</option>)}
                  </Select>
                  {c.param.startsWith("context.") ? (
                    <Select disabled={!editable} value={Array.isArray(c.value) ? c.value[0] : String(c.value ?? "")}
                      onChange={(e) => update(k.key, i, { value: [e.target.value], unit: "" })} aria-label="Value">
                      {(status?.occupancy_types || []).map((o) => <option key={o} value={o}>{o}</option>)}
                    </Select>
                  ) : ["is_true", "is_false", "exists"].includes(c.op) ? (
                    <span className="self-center text-xs text-[var(--text-muted)]">no value needed</span>
                  ) : (
                    <div className="flex gap-1">
                      <Input disabled={!editable} type="number" step="any" value={String(c.value ?? "")} onChange={(e) => update(k.key, i, { value: e.target.value === "" ? "" : Number(e.target.value) })} aria-label="Value" />
                      {c.op === "between" && <Input disabled={!editable} type="number" step="any" placeholder="max" value={String(c.value_max ?? "")} onChange={(e) => update(k.key, i, { value_max: e.target.value === "" ? null : Number(e.target.value) })} aria-label="Upper value" />}
                    </div>
                  )}
                  <Select disabled={!editable} value={c.unit || ""} onChange={(e) => update(k.key, i, { unit: e.target.value })} aria-label="Unit">
                    {UNITS.map((u) => <option key={u} value={u}>{u || "—"}</option>)}
                  </Select>
                  {editable ? (
                    <button onClick={() => remove(k.key, i)} aria-label={`Remove ${c.id}`} className="flex items-center justify-center rounded-[4px] text-[var(--text-muted)] hover:text-[var(--text-primary)]">
                      <Trash2 className="h-4 w-4" />
                    </button>
                  ) : <span />}
                </div>
              ))}
            </div>
          )}
        </div>
      ))}

      {editable && dirty && (
        <div className="flex justify-end">
          <Button onClick={async () => { if (await call(`/api/rule-studio/drafts/${draft.id}`, { rase_spec: rase }, "Draft saved")) setDirty(false); }}>Save changes</Button>
        </div>
      )}

      <div className="rounded-[6px] border border-[var(--border-subtle)] p-4">
        <h3 className="flex items-center gap-2 text-sm font-semibold"><FlaskConical className="h-4 w-4" /> Try it</h3>
        <p className="mb-3 text-xs text-[var(--text-muted)]">Enter example values to see how the rule decides. Nothing is saved.</p>
        <div className="grid gap-2 sm:grid-cols-3">
          {params.map((p) => (
            <label key={p} className="text-xs">
              <span className="mb-1 block text-[var(--text-secondary)]">{p}</span>
              <Input value={testVals[p] ?? ""} onChange={(e) => setTestVals({ ...testVals, [p]: e.target.value })} placeholder="value" />
            </label>
          ))}
          {needsOcc && (
            <label className="text-xs">
              <span className="mb-1 block text-[var(--text-secondary)]">occupancy type</span>
              <Select className="w-full" value={occ} onChange={(e) => setOcc(e.target.value)}>
                <option value="">not set</option>
                {(status?.occupancy_types || []).map((o) => <option key={o} value={o}>{o}</option>)}
              </Select>
            </label>
          )}
        </div>
        <div className="mt-3 flex items-center gap-3">
          <Button size="sm" variant="outline" onClick={runTest} disabled={dirty} title={dirty ? "Save changes first" : undefined}>Run test</Button>
          {testRes && <StatusBadge status={testRes.status} size="md" />}
        </div>
        {testRes && (
          <>
            <p className="mt-2 text-sm">{testRes.plain_explanation}</p>
            <DecisionTrace trace={testRes.trace} />
          </>
        )}
      </div>

      {editable && (
        <div className="space-y-3 rounded-[6px] border border-[var(--text-primary)] p-4">
          <h3 className="text-sm font-semibold">3. Decide</h3>
          {status?.is_admin ? (
            <>
              <p className="text-xs text-[var(--text-muted)]">Approving adds this rule to the checker as “not yet verified”. Someone still has to confirm it against the official document.</p>
              <div className="grid gap-2 sm:grid-cols-4">
                <Input placeholder="Rule code, e.g. AP-CORR-04" value={appr.rule_code} onChange={(e) => setAppr({ ...appr, rule_code: e.target.value })} aria-label="Rule code" />
                <Input placeholder="Rule name" value={appr.name} onChange={(e) => setAppr({ ...appr, name: e.target.value })} aria-label="Rule name" />
                <Input placeholder="Category" value={appr.category} onChange={(e) => setAppr({ ...appr, category: e.target.value })} aria-label="Category" />
                <Select value={appr.severity} onChange={(e) => setAppr({ ...appr, severity: e.target.value })} aria-label="Severity">
                  {["Critical", "High", "Medium", "Low", "Informational"].map((s) => <option key={s}>{s}</option>)}
                </Select>
              </div>
            </>
          ) : (
            <p className="text-xs text-[var(--text-muted)]">Only an administrator can approve rules. You can still edit, test and reject drafts.</p>
          )}
          <div className="flex flex-wrap justify-end gap-2">
            <Button variant="ghost" onClick={() => call(`/api/rule-studio/drafts/${draft.id}/reject`, { review_notes: "Rejected in Rule Studio" }, "Draft rejected")}>Reject</Button>
            {status?.is_admin && (
              <Button disabled={dirty || !appr.rule_code} onClick={() => call(`/api/rule-studio/drafts/${draft.id}/approve`, appr, "Rule approved (not yet verified)")}>Approve as rule</Button>
            )}
          </div>
        </div>
      )}
    </Card>
  );
}
