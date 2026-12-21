"use client";

import React, { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Check, ChevronDown, CircleHelp, X } from "lucide-react";
import { cn } from "@/components/ui/primitives";

export interface TraceEntry {
  id?: string;
  kind: "requirement" | "applicability" | "selection" | "exception";
  text?: string | null;
  param: string;
  op: string;
  value?: unknown;
  value_max?: unknown;
  unit?: string;
  measured?: unknown;
  measured_unit?: string | null;
  result: boolean | null;
  reason?: string;
}

const KIND_LABEL: Record<TraceEntry["kind"], string> = {
  applicability: "Applies when",
  selection: "Or when",
  exception: "Exempt if",
  requirement: "Requires",
};

function ResultMark({ r }: { r: boolean | null }) {
  if (r === true) return <Check className="h-3 w-3" aria-label="true" strokeWidth={2.75} />;
  if (r === false) return <X className="h-3 w-3" aria-label="false" strokeWidth={2.75} />;
  return <CircleHelp className="h-3.5 w-3.5" aria-label="unknown" />;
}

/** "Why this result?" — the RASE clause-by-clause reasoning behind one finding. */
export function DecisionTrace({ trace }: { trace: TraceEntry[] }) {
  const [open, setOpen] = useState(false);
  if (!trace?.length) return null;
  const order: TraceEntry["kind"][] = ["applicability", "selection", "exception", "requirement"];
  const sorted = [...trace].sort((a, b) => order.indexOf(a.kind) - order.indexOf(b.kind));
  return (
    <div className="mt-3">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="inline-flex cursor-pointer items-center gap-1 rounded-md text-[13px] font-medium text-[var(--accent-primary)] hover:underline"
      >
        <ChevronDown className={cn("h-3.5 w-3.5 transition-transform", open && "rotate-180")} aria-hidden />
        Why this result?
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.ol
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
            className="mt-3 overflow-hidden rounded-[var(--radius-panel)] border border-[var(--border-subtle)] bg-[var(--bg-surface)]"
            data-testid="decision-trace"
          >
            {sorted.map((t, i) => (
              <li key={`${t.id}-${i}`} className="grid grid-cols-[22px_1fr] items-start gap-x-3 gap-y-0.5 border-b border-[var(--border-subtle)] px-4 py-2.5 text-[13px] last:border-b-0 sm:grid-cols-[22px_120px_1fr]">
                <span className={cn("mt-0.5 flex h-5 w-5 items-center justify-center rounded-full",
                  t.result === true ? "bg-[var(--status-pass-bg)] text-[var(--status-pass)]" : t.result === false ? "bg-[var(--status-fail-bg)] text-[var(--status-fail)]" : "bg-[var(--status-muted-bg)] text-[var(--status-muted)]")}>
                  <ResultMark r={t.result} />
                </span>
                <span className="pt-0.5 text-xs font-medium text-[var(--text-secondary)]">{KIND_LABEL[t.kind]} <span className="font-mono font-normal text-[var(--text-muted)]">{t.id}</span></span>
                <span className="col-start-2 sm:col-start-3">
                  <span className="text-[var(--text-primary)]">{t.text || `${t.param} ${t.op} ${String(t.value ?? "")} ${t.unit || ""}`}</span>
                  {t.reason && <span className="mt-0.5 block text-xs text-[var(--text-muted)]">{t.reason}</span>}
                </span>
              </li>
            ))}
          </motion.ol>
        )}
      </AnimatePresence>
    </div>
  );
}
