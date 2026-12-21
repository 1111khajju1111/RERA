"use client";

import React from "react";
import { Bot, Eye, Flag, Check, ShieldCheck, ShieldQuestion, FileText } from "lucide-react";
import { Badge, Button, StatusBadge, cn } from "@/components/ui/primitives";
import { DecisionTrace, type TraceEntry } from "@/components/DecisionTrace";
import { ThresholdConfirm } from "@/components/ExpertReviewPanel";
import { humanize } from "@/lib/format";
import type { ComplianceFinding } from "@/types";

function fmt(v: number | null | undefined, unit?: string | null) {
  if (v === null || v === undefined) return "—";
  const n = Math.abs(v) >= 100 ? v.toFixed(0) : v.toFixed(2).replace(/\.?0+$/, "");
  return `${n}${unit ? ` ${unit}` : ""}`;
}

/**
 * One compliance finding. The deterministic result (status, measured vs required, source, decision trace)
 * is shown as the record; any AI text sits in a separate, labelled panel and never changes the result.
 */
export function FindingCard({
  finding: f,
  projectId,
  onInspect,
  onReview,
  onThresholdDone,
}: {
  finding: ComplianceFinding;
  projectId: string;
  onInspect?: () => void;
  onReview: (decision: "APPROVED" | "FLAGGED") => void;
  onThresholdDone: () => void;
}) {
  const trace = (f.decision_trace || []) as unknown as TraceEntry[];
  const verified = f.rule_verification_status === "VERIFIED";
  const hasMeasure = f.measured_value !== null && f.measured_value !== undefined;
  const hasRequired = f.required_value !== null && f.required_value !== undefined;

  return (
    <article
      className={cn(
        "surface-card overflow-hidden",
        f.status === "FAIL" && "shadow-[inset_3px_0_0_var(--status-fail)]",
        f.status === "NEEDS REVIEW" && "shadow-[inset_3px_0_0_var(--status-review)]"
      )}
      data-finding={f.rule_code}
    >
      <div className="flex flex-col gap-4 p-5 sm:p-6 @4xl:flex-row @4xl:items-start @4xl:justify-between">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <StatusBadge status={f.status} />
            <span className="font-mono text-xs text-[var(--text-muted)]">{f.rule_code}</span>
            <span className="text-xs text-[var(--text-muted)]">v{f.rule_version || "1.0"}</span>
            {f.severity && (
              <Badge variant={f.severity === "Critical" ? "critical" : "neutral"}>{f.severity}</Badge>
            )}
          </div>
          <h3 className="mt-2.5 text-[16px] font-semibold leading-6 tracking-[-0.018em]">{f.rule_name}</h3>
          <p className="mt-1.5 text-[14px] leading-6 text-[var(--text-primary)]">{f.plain_explanation || f.description}</p>
          {f.plain_explanation && <p className="mt-1 text-[13px] leading-5 text-[var(--text-secondary)]">{f.description}</p>}

          {(hasMeasure || hasRequired) && (
            <dl className="mt-4 grid max-w-lg grid-cols-3 overflow-hidden rounded-[12px] bg-[var(--bg-panel)]">
              <div className="px-3.5 py-2.5">
                <dt className="text-[11.5px] text-[var(--text-muted)]">Measured</dt>
                <dd className="mt-0.5 text-[15px] font-semibold tabular-nums">{fmt(f.measured_value, f.unit)}</dd>
              </div>
              <div className="border-l border-[var(--border-subtle)] px-3.5 py-2.5">
                <dt className="text-[11.5px] text-[var(--text-muted)]">Required</dt>
                <dd className="mt-0.5 text-[15px] font-semibold tabular-nums">{fmt(f.required_value, f.unit)}</dd>
              </div>
              <div className="border-l border-[var(--border-subtle)] px-3.5 py-2.5">
                <dt className="text-[11.5px] text-[var(--text-muted)]">Difference</dt>
                <dd
                  className={cn(
                    "mt-0.5 text-[15px] font-semibold tabular-nums",
                    (f.difference_value ?? 0) < 0 && f.status === "FAIL" && "text-[var(--status-fail)]"
                  )}
                >
                  {fmt(f.difference_value, f.unit)}
                </dd>
              </div>
            </dl>
          )}

          <p className="mt-4 flex flex-wrap items-center gap-x-2 gap-y-1 text-[12.5px] text-[var(--text-secondary)]">
            {verified ? (
              <ShieldCheck className="h-3.5 w-3.5 text-[var(--status-pass)]" aria-hidden />
            ) : (
              <ShieldQuestion className="h-3.5 w-3.5 text-[var(--status-review)]" aria-hidden />
            )}
            <span>
              Source: {f.source_document || "rule metadata"} {f.clause_ref || ""} · rule{" "}
              {verified ? "verified against official source" : "not yet verified against the official source"}
            </span>
            {f.confidence !== undefined && (
              <span className="text-[var(--text-muted)]">· confidence {(f.confidence * 100).toFixed(0)}%</span>
            )}
          </p>

          <DecisionTrace trace={trace} />

          {f.status === "NEEDS REVIEW" && trace.some((t) => t.id === "A-ctx" && t.result === null) && (
            <div className="mt-3">
              <ThresholdConfirm projectId={projectId} ruleCode={f.rule_code} onDone={onThresholdDone} />
            </div>
          )}
        </div>

        <div className="flex shrink-0 flex-wrap gap-2 lg:flex-col lg:items-stretch">
          {onInspect && f.affected_object_id && (
            <Button size="sm" variant="secondary" onClick={onInspect}>
              <Eye className="h-3.5 w-3.5" />
              Inspect in 2D
            </Button>
          )}
          <Button
            size="sm"
            variant={f.review_status === "APPROVED" ? "primary" : "secondary"}
            onClick={() => onReview("APPROVED")}
            aria-label={`Approve ${f.rule_code}`}
          >
            <Check className="h-3.5 w-3.5" />
            {f.review_status === "APPROVED" ? "Approved" : "Approve"}
          </Button>
          <Button
            size="sm"
            variant={f.review_status === "FLAGGED" ? "danger" : "ghost"}
            onClick={() => onReview("FLAGGED")}
            aria-label={`Flag ${f.rule_code}`}
          >
            <Flag className="h-3.5 w-3.5" />
            {f.review_status === "FLAGGED" ? "Flagged" : "Flag"}
          </Button>
          <span className="text-center text-[11.5px] text-[var(--text-muted)] lg:mt-1">{humanize(f.review_status)}</span>
        </div>
      </div>

      {(f.evidence_items?.length > 0 || f.rag_explanation) && (
        <div className="flex flex-col gap-3 border-t border-[var(--border-subtle)] bg-[var(--bg-inset)] px-5 py-4 sm:px-6">
          {f.evidence_items?.length > 0 && (
            <div>
              <p className="text-xs font-medium text-[var(--text-secondary)]">Regulatory evidence</p>
              <ul className="mt-2 flex flex-wrap gap-2">
                {f.evidence_items.map((ev) => (
                  <li
                    key={ev.id}
                    title={ev.excerpt}
                    className="inline-flex max-w-full items-center gap-1.5 rounded-full bg-[var(--bg-surface)] px-3 py-1 text-xs shadow-[var(--shadow-card)]"
                  >
                    <FileText className="h-3 w-3 shrink-0 text-[var(--accent-primary)]" />
                    <span className="truncate">
                      {ev.source_document} · {ev.clause_ref || "—"}
                      {ev.page_number ? ` · p.${ev.page_number}` : ""}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {f.rag_explanation && (
            <div className="rounded-[12px] border border-dashed border-[var(--border-strong)] bg-[var(--bg-surface)] p-3.5">
              <p className="flex items-center gap-1.5 text-xs font-medium text-[var(--text-secondary)]">
                <Bot className="h-3.5 w-3.5" />
                AI explanation · does not change the result
              </p>
              <p className="mt-1.5 text-[13px] leading-5 text-[var(--text-primary)]">{f.rag_explanation}</p>
            </div>
          )}
        </div>
      )}
    </article>
  );
}
