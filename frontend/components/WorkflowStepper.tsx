"use client";

import React from "react";
import { motion, useReducedMotion } from "framer-motion";
import { Check } from "lucide-react";
import { cn } from "@/components/ui/primitives";

export interface WorkflowStep {
  key: string;
  title: string;
  hint: string; // what the person should do, in plain words
  done: boolean;
  target?: string; // tab id / route to open the step
}

/**
 * Guided workflow strip, drawn like the title block of an architectural drawing sheet.
 * The steps are a real sequence, so they are numbered. The first unfinished step is "now".
 */
export function WorkflowStepper({
  steps,
  current,
  onOpen,
}: {
  steps: WorkflowStep[];
  current?: string;
  onOpen?: (step: WorkflowStep) => void;
}) {
  const reduce = useReducedMotion();
  const nowIdx = steps.findIndex((s) => !s.done);
  const now = nowIdx >= 0 ? steps[nowIdx] : null;
  const doneCount = steps.filter((s) => s.done).length;

  return (
    <section aria-label="Audit progress" className="overflow-hidden rounded-[6px] border border-[var(--text-primary)]" data-testid="workflow-stepper">
      <div className="flex flex-col gap-3 border-b border-[var(--text-primary)] p-4 sm:flex-row sm:items-end sm:justify-between">
        <div className="min-w-0">
          <p className="text-xs font-medium text-[var(--text-muted)]">
            Step {now ? nowIdx + 1 : steps.length} of {steps.length} · {doneCount} done
          </p>
          <h2 className="mt-0.5 text-lg font-bold tracking-tight">
            {now ? now.title : "Audit complete"}
          </h2>
          <p className="mt-0.5 max-w-[68ch] text-sm text-[var(--text-secondary)]">
            {now ? now.hint : "Every step is finished. You can download the report or go back to any step to change it."}
          </p>
        </div>
        {now && onOpen && (
          <button
            type="button"
            onClick={() => onOpen(now)}
            className="shrink-0 rounded-[4px] bg-[var(--text-primary)] px-4 py-2 text-sm font-semibold text-[var(--bg-canvas)] transition-transform active:scale-[0.98]"
          >
            Go to this step
          </button>
        )}
      </div>

      <ol className="grid grid-cols-2 sm:grid-cols-4 xl:grid-cols-8">
        {steps.map((s, i) => {
          const isNow = i === nowIdx;
          const isOpen = current && s.target === current;
          return (
            <li key={s.key} className="border-[var(--border-subtle)] [&:not(:last-child)]:border-r max-xl:[&:nth-child(4n)]:border-r-0 max-sm:[&:nth-child(2n)]:border-r-0 max-xl:border-b xl:border-b-0">
              <button
                type="button"
                disabled={!onOpen || !s.target}
                onClick={() => onOpen?.(s)}
                aria-current={isNow ? "step" : undefined}
                className={cn(
                  "relative flex h-full w-full flex-col items-start gap-1 p-3 text-left transition-colors disabled:cursor-default",
                  isNow ? "bg-[var(--text-primary)] text-[var(--bg-canvas)]" : "hover:bg-[var(--bg-panel)]",
                  isOpen && !isNow && "bg-[var(--bg-panel)]"
                )}
              >
                <span className="flex w-full items-center justify-between">
                  <span className={cn("text-2xl font-extrabold leading-none tabular-nums", !s.done && !isNow && "text-[var(--text-muted)]")}>
                    {i + 1}
                  </span>
                  {s.done && (
                    <motion.span
                      initial={reduce ? false : { scale: 0.6, opacity: 0 }}
                      animate={{ scale: 1, opacity: 1 }}
                      transition={{ duration: 0.25, ease: [0.22, 1, 0.36, 1] }}
                      className={cn("flex h-5 w-5 items-center justify-center rounded-full", isNow ? "bg-[var(--bg-canvas)] text-[var(--text-primary)]" : "bg-[var(--text-primary)] text-[var(--bg-canvas)]")}
                      aria-label="done"
                    >
                      <Check className="h-3 w-3" strokeWidth={3} />
                    </motion.span>
                  )}
                </span>
                <span className="text-sm font-semibold leading-snug">{s.title}</span>
                <span className={cn("text-xs", isNow ? "opacity-80" : "text-[var(--text-muted)]")}>
                  {s.done ? "Done" : isNow ? "Do this now" : "Later"}
                </span>
              </button>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
