"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Check, Database, PencilLine, X } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import { Badge, Button, Card, Input, cn } from "@/components/ui/primitives";

export interface ReviewedParameter {
  id: string;
  parameter_key: string;
  value_numeric: number | null;
  value_text?: string | null;
  unit: string | null;
  source: string;
  confidence: number;
  is_verified: boolean;
  provenance?: {
    basis?: string;
    method?: string;
    layers?: string[];
    source_entities?: string[];
    assumptions?: string[];
    needs_verification?: boolean;
  };
}

interface ReviewRecord {
  id: string;
  target_type: string;
  field: string;
  action: string;
  predicted_value: Record<string, unknown> | null;
  expert_value: Record<string, unknown> | null;
  reviewer_name: string | null;
  note: string | null;
  changed_findings: Array<{ rule_code: string; before: string | null; after: string }>;
  rerun_id?: string | null;
  created_at: string;
}

const BASIS_TEXT: Record<string, string> = {
  measured: "Measured",
  inferred: "Inferred",
  estimated: "Estimated",
};

function basisOf(p: ReviewedParameter): string {
  if (p.is_verified) return "Verified by a reviewer";
  return BASIS_TEXT[p.provenance?.basis || ""] || "Inferred";
}

function val(v: Record<string, unknown> | null | undefined): string {
  if (!v) return "—";
  if ("value" in v) return `${v.value ?? "—"} ${(v.unit as string) || ""}`.trim();
  if ("label" in v) return String(v.label);
  if ("applies" in v) return v.applies ? "applies" : "does not apply";
  return "—";
}

/** Check each extracted measurement: confirm it, correct it, or reject it. The system's own value is kept. */
export function ExpertReviewPanel({ projectId, parameters, onChanged }: {
  projectId: string;
  parameters: ReviewedParameter[];
  onChanged: () => void;
}) {
  const pushToast = useAppStore((s) => s.pushToast);
  const [editing, setEditing] = useState<string | null>(null);
  const [value, setValue] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const trail = useQuery({
    queryKey: ["expert-reviews", projectId],
    queryFn: () => apiFetch<ReviewRecord[]>(`/api/reviews/project/${projectId}`),
  });

  const auto = parameters.filter((p) => p.source !== "manual_engineer_input" && p.value_numeric !== null);

  const send = async (p: ReviewedParameter, action: "CONFIRMED" | "CORRECTED" | "REJECTED") => {
    if (action === "CORRECTED" && (value.trim() === "" || Number.isNaN(Number(value)))) {
      pushToast({ title: "Enter the correct number first", variant: "error" });
      return;
    }
    setBusy(true);
    try {
      const r = await apiFetch<ReviewRecord>(`/api/reviews/project/${projectId}/parameters`, {
        method: "POST",
        body: JSON.stringify({
          parameter_key: p.parameter_key, action, unit: p.unit, note: note || null, rerun: true,
          value_numeric: action === "CORRECTED" ? Number(value) : null,
        }),
      });
      const changed = r.changed_findings.map((c) => `${c.rule_code}: ${c.before ?? "—"} → ${c.after}`).join(", ");
      pushToast({
        title: action === "CONFIRMED" ? "Measurement confirmed" : action === "CORRECTED" ? "Correction saved" : "Measurement rejected",
        description: !r.rerun_id ? "Saved. Run the compliance check to see its effect."
          : changed ? `Rules re-checked. Changed: ${changed}` : "Rules re-checked. No result changed.",
        variant: "success",
      });
      setEditing(null); setValue(""); setNote("");
      await trail.refetch();
      onChanged();
    } catch (e) {
      pushToast({ title: "Could not save the review", description: e instanceof Error ? e.message : "", variant: "error" });
    } finally {
      setBusy(false);
    }
  };

  const exportDataset = async () => {
    try {
      await apiFetch(`/api/reviews/project/${projectId}/ground-truth/dataset`, { method: "POST" });
      pushToast({ title: "Saved as an evaluation dataset", description: "Open ML Evaluation to measure the extractor against your checked values.", variant: "success" });
    } catch (e) {
      pushToast({ title: "Nothing to save yet", description: e instanceof Error ? e.message : "", variant: "error" });
    }
  };

  return (
    <Card className="space-y-4" data-testid="expert-review-panel">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold">Check the measurements</h3>
          <p className="max-w-[70ch] text-xs text-[var(--text-secondary)]">
            Confirm, correct or reject what was read from the drawing. Your value is stored next to the system&apos;s value, never instead of it,
            and the rules are re-checked straight away.
          </p>
        </div>
        <Button size="sm" variant="outline" onClick={exportDataset}><Database className="h-3.5 w-3.5" /> Save checked values as a dataset</Button>
      </div>

      {auto.length === 0 ? (
        <p className="text-xs text-[var(--text-muted)]">No measurements have been extracted yet.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-left text-xs">
            <thead className="text-[var(--text-muted)]">
              <tr>
                <th className="py-1.5 pr-3 font-medium">Measurement</th>
                <th className="py-1.5 pr-3 font-medium">Value read</th>
                <th className="py-1.5 pr-3 font-medium">How it was obtained</th>
                <th className="py-1.5 pr-3 font-medium">Check</th>
              </tr>
            </thead>
            <tbody>
              {auto.map((p) => {
                const b = basisOf(p);
                const verifiedByUser = parameters.some((m) => m.parameter_key === p.parameter_key && m.source === "manual_engineer_input" && m.is_verified);
                return (
                  <tr key={p.id} className="border-t border-[var(--border-subtle)] align-top" data-param={p.parameter_key}>
                    <td className="py-2 pr-3 font-medium">{p.parameter_key}</td>
                    <td className="py-2 pr-3 tabular-nums">{p.value_numeric} {p.unit}</td>
                    <td className="py-2 pr-3">
                      <span data-basis={p.provenance?.basis || (p.is_verified ? "verified" : "inferred")}><Badge variant={b === "Measured" ? "pass" : "review"}>{b}</Badge></span>
                      <span className="mt-1 block max-w-[46ch] text-[var(--text-muted)]">
                        {p.provenance?.method || p.source}
                        {p.provenance?.layers?.length ? ` · layer ${p.provenance.layers.join(", ")}` : ""}
                      </span>
                      {(p.provenance?.assumptions || []).map((a) => (
                        <span key={a} className="block max-w-[46ch] text-[var(--text-muted)]">Assumes {a}.</span>
                      ))}
                    </td>
                    <td className="py-2 pr-3">
                      {verifiedByUser && <span className="mb-1 block text-[var(--text-secondary)]">Checked by a reviewer</span>}
                      {editing === p.parameter_key ? (
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Input className="w-24" type="number" step="0.01" value={value} onChange={(e) => setValue(e.target.value)}
                            aria-label={`Correct value for ${p.parameter_key}`} />
                          <Input className="w-44" placeholder="Where you checked it" value={note} onChange={(e) => setNote(e.target.value)}
                            aria-label="Review note" />
                          <Button size="sm" disabled={busy} onClick={() => send(p, "CORRECTED")}>Save</Button>
                          <Button size="sm" variant="ghost" onClick={() => setEditing(null)}>Cancel</Button>
                        </div>
                      ) : (
                        <div className="flex flex-wrap gap-1">
                          <Button size="sm" variant="outline" disabled={busy} onClick={() => send(p, "CONFIRMED")} aria-label={`Confirm ${p.parameter_key}`}>
                            <Check className="h-3.5 w-3.5" /> Confirm
                          </Button>
                          <Button size="sm" variant="outline" disabled={busy} onClick={() => { setEditing(p.parameter_key); setValue(String(p.value_numeric ?? "")); }}
                            aria-label={`Correct ${p.parameter_key}`}>
                            <PencilLine className="h-3.5 w-3.5" /> Correct
                          </Button>
                          <Button size="sm" variant="ghost" disabled={busy} onClick={() => send(p, "REJECTED")} aria-label={`Reject ${p.parameter_key}`}>
                            <X className="h-3.5 w-3.5" /> Reject
                          </Button>
                        </div>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      <div>
        <h4 className="mb-1 text-xs font-semibold">Review history</h4>
        {!trail.data?.length ? (
          <p className="text-xs text-[var(--text-muted)]">No reviews yet.</p>
        ) : (
          <ol className="max-h-56 space-y-1 overflow-y-auto text-xs" data-testid="review-trail">
            {trail.data.map((r) => (
              <li key={r.id} className={cn("rounded-[4px] border border-[var(--border-subtle)] px-2 py-1.5")}>
                <span className="font-semibold">{r.action.toLowerCase().replace("_", " ")}</span> {r.field} · {val(r.predicted_value)} → {val(r.expert_value)}
                <span className="block text-[var(--text-muted)]">
                  {r.reviewer_name || "unknown reviewer"} · {new Date(r.created_at).toLocaleString()}
                  {r.note ? ` · ${r.note}` : ""}
                  {r.changed_findings.length ? ` · changed ${r.changed_findings.map((c) => `${c.rule_code} ${c.before ?? "—"}→${c.after}`).join(", ")}` : ""}
                </span>
              </li>
            ))}
          </ol>
        )}
      </div>
    </Card>
  );
}

/** For a rule whose limit depends on the plot: let a reviewer confirm the stored value applies. */
export function ThresholdConfirm({ projectId, ruleCode, onDone }: { projectId: string; ruleCode: string; onDone: () => void }) {
  const pushToast = useAppStore((s) => s.pushToast);
  const [open, setOpen] = useState(false);
  const [note, setNote] = useState("");
  const submit = async () => {
    try {
      const r = await apiFetch<ReviewRecord>(`/api/reviews/project/${projectId}/thresholds`, {
        method: "POST", body: JSON.stringify({ rule_code: ruleCode, action: "CONFIRMED", note }),
      });
      const c = r.changed_findings.find((x) => x.rule_code === ruleCode);
      pushToast({ title: "Limit confirmed for this plot", description: c ? `${ruleCode}: ${c.before} → ${c.after}` : undefined, variant: "success" });
      setOpen(false);
      onDone();
    } catch (e) {
      pushToast({ title: "Could not confirm", description: e instanceof Error ? e.message : "", variant: "error" });
    }
  };
  if (!open) {
    return (
      <Button size="sm" variant="outline" onClick={() => setOpen(true)} data-testid={`confirm-threshold-${ruleCode}`}>
        Confirm this limit applies
      </Button>
    );
  }
  return (
    <div className="mt-2 flex flex-wrap items-center gap-1.5">
      <Input className="w-72" placeholder="What you checked (road width, zone, plot size)" value={note} onChange={(e) => setNote(e.target.value)}
        aria-label="Why the limit applies" />
      <Button size="sm" disabled={note.trim().length < 5} onClick={submit}>Confirm</Button>
      <Button size="sm" variant="ghost" onClick={() => setOpen(false)}>Cancel</Button>
    </div>
  );
}
