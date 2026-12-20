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
  if (r === true) return <Check className="h-3.5 w-3.5" aria-label="true" strokeWidth={2.5} />;
  if (r === false) return <X className="h-3.5 w-3.5" aria-label="false" strokeWidth={2.5} />;
  return <CircleHelp className="h-3.5 w-3.5 text-[var(--text-muted)]" aria-label="unknown" />;
}

/** "Why this result?" — the RASE clause-by-clause reasoning behind one finding. */
export function DecisionTrace({ trace }: { trace: TraceEntry[] }) {
  const [open, setOpen] = useState(false);
  if (!trace?.length) return null;
  const order: TraceEntry["kind"][] = ["applicability", "selection", "exception", "requirement"];
  const sorted = [...trace].sort((a, b) => order.indexOf(a.kind) - order.indexOf(b.kind));
  return (
    <div className="mt-2">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="inline-flex items-center gap-1 text-xs font-semibold text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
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
            className="mt-2 overflow-hidden rounded-[4px] border border-[var(--border-subtle)]"
            data-testid="decision-trace"
          >
            {sorted.map((t, i) => (
              <li key={`${t.id}-${i}`} className="grid grid-cols-[22px_96px_1fr] items-start gap-2 border-b border-[var(--border-subtle)] px-3 py-2 text-xs last:border-b-0">
                <span className={cn("mt-0.5 flex h-5 w-5 items-center justify-center rounded-full border",
                  t.result === true ? "border-[var(--text-primary)]" : t.result === false ? "border-[var(--text-primary)] bg-[var(--text-primary)] text-[var(--bg-canvas)]" : "border-dotted border-[var(--border-strong)]")}>
                  <ResultMark r={t.result} />
                </span>
                <span className="pt-0.5 font-semibold text-[var(--text-secondary)]">{KIND_LABEL[t.kind]} <span className="font-normal text-[var(--text-muted)]">{t.id}</span></span>
                <span>
                  <span className="text-[var(--text-primary)]">{t.text || `${t.param} ${t.op} ${String(t.value ?? "")} ${t.unit || ""}`}</span>
                  {t.reason && <span className="block text-[var(--text-muted)]">{t.reason}</span>}
                </span>
              </li>
            ))}
          </motion.ol>
        )}
      </AnimatePresence>
    </div>
  );
}
