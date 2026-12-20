"use client";

import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { createPortal } from "react-dom";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { ArrowRight, Check, X } from "lucide-react";
import { cn, buttonClasses } from "@/components/ui/primitives";
import { useWorkflow, type WorkflowStepInfo } from "@/hooks/useWorkflow";

const ROW = 58; // vertical distance between nodes (px)
const BULB = 30; // diameter of the reservoir bulb at the bottom (px)

/**
 * Step-by-step audit guide drawn as a thermometer: the first step sits at the bottom next to the
 * bulb and the fill rises through the nodes as steps are completed. Hover or click a node to see
 * the full details of that step and open the page where it is done.
 */
export function WorkflowGuide({
  inline = false,
  onNavigate,
  onClose,
}: {
  /** Inline mode (mobile drawer): details expand under the label instead of a floating card. */
  inline?: boolean;
  onNavigate?: () => void;
  onClose?: () => void;
}) {
  const { project, steps } = useWorkflow();
  const pathname = usePathname();
  const reduce = useReducedMotion();
  const [hovered, setHovered] = useState<number | null>(null);
  const [pinned, setPinned] = useState<number | null>(null);
  const [anchor, setAnchor] = useState<DOMRect | null>(null);
  const nodeRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const shown = pinned ?? hovered;

  const measure = useCallback((i: number | null) => {
    if (i === null) return setAnchor(null);
    const el = nodeRefs.current[i];
    if (el) setAnchor(el.getBoundingClientRect());
  }, []);

  useLayoutEffect(() => {
    if (!inline) measure(shown);
  }, [shown, inline, measure]);

  useEffect(() => {
    if (inline || shown === null) return;
    const onScroll = () => measure(shown);
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && (setPinned(null), setHovered(null));
    window.addEventListener("scroll", onScroll, true);
    window.addEventListener("resize", onScroll);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("scroll", onScroll, true);
      window.removeEventListener("resize", onScroll);
      window.removeEventListener("keydown", onKey);
    };
  }, [shown, inline, measure]);

  // Close a pinned card when the route changes.
  useEffect(() => {
    setPinned(null);
    setHovered(null);
  }, [pathname]);

  if (!project || steps.length === 0) return null;

  const n = steps.length;
  const firstOpen = steps.findIndex((s) => !s.done);
  const allDone = firstOpen === -1;
  const reached = allDone ? n - 1 : firstOpen; // node the mercury reaches
  const doneCount = steps.filter((s) => s.done).length;
  const pct = Math.round((doneCount / n) * 100);

  const listH = n * ROW;
  const tubeTop = ROW / 2 - 6;
  const tubeBottomPad = 12; // tube runs into the bulb
  const tubeH = listH - tubeTop + tubeBottomPad;
  const fillH = allDone ? tubeH : tubeBottomPad + reached * ROW + ROW / 2;

  const stateOf = (i: number, s: WorkflowStepInfo) =>
    s.done ? "done" : i === firstOpen ? "now" : "later";

  return (
    <div className="flex flex-col" data-testid="workflow-stepper" aria-label="Audit progress">
      {/* Header */}
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="text-xs font-medium text-[var(--text-muted)]">Audit guide</p>
          <p className="mt-0.5 truncate text-[15px] font-semibold tracking-[-0.02em]" title={project.name}>
            {project.name}
          </p>
        </div>
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            aria-label="Hide audit guide"
            className="-mr-1 cursor-pointer rounded-full p-1.5 text-[var(--text-muted)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      <div className="mt-4 flex items-baseline gap-2">
        <span className="text-[34px] font-semibold leading-none tracking-[-0.04em] tabular-nums">{pct}%</span>
        <span className="text-[13px] text-[var(--text-secondary)]">
          {doneCount} of {n} steps
        </span>
      </div>
      <p className="mt-1.5 text-[13px] leading-5 text-[var(--text-secondary)]">
        {allDone ? "Every step is finished." : (
          <>Next: <span className="font-medium text-[var(--text-primary)]">{steps[firstOpen].title}</span></>
        )}
      </p>

      {/* Thermometer */}
      <div className="relative mt-6 select-none" style={{ paddingBottom: BULB + 6 }}>
        {/* Tube */}
        <div
          className="absolute left-[15px] w-[8px] rounded-full bg-[var(--fill-secondary)]"
          style={{ top: tubeTop, height: tubeH }}
          aria-hidden
        >
          <motion.div
            className="absolute inset-x-0 bottom-0 rounded-full"
            style={{ background: "linear-gradient(to top, var(--accent-primary), color-mix(in srgb, var(--accent-primary) 70%, #5ac8fa))" }}
            initial={reduce ? false : { height: 0 }}
            animate={{ height: fillH }}
            transition={{ duration: reduce ? 0 : 1.1, ease: [0.22, 1, 0.36, 1] }}
          />
        </div>
        {/* Bulb */}
        <div
          className="absolute left-[4px] flex items-center justify-center rounded-full bg-[var(--accent-primary)] shadow-[0_4px_14px_color-mix(in_srgb,var(--accent-primary)_35%,transparent)]"
          style={{ top: listH + tubeBottomPad - 6, width: BULB, height: BULB }}
          aria-hidden
        >
          <span className="h-3 w-3 rounded-full bg-white/35" />
        </div>

        <ol className="relative flex flex-col-reverse" style={{ height: listH }}>
          {steps.map((s, i) => {
            const st = stateOf(i, s);
            const isActive = shown === i;
            const onThisPage = pathname === s.href || (s.href !== "/" && pathname.startsWith(`${s.href}/`));
            return (
              <li key={s.key} className="relative" style={{ height: ROW }}>
                <button
                  ref={(el) => {
                    nodeRefs.current[i] = el;
                  }}
                  type="button"
                  aria-expanded={isActive}
                  aria-current={st === "now" ? "step" : undefined}
                  onMouseEnter={() => !inline && setHovered(i)}
                  onMouseLeave={() => !inline && setHovered(null)}
                  onFocus={() => !inline && setHovered(i)}
                  onBlur={() => !inline && setHovered(null)}
                  onClick={() => setPinned((p) => (p === i ? null : i))}
                  className={cn(
                    "group flex h-full w-full cursor-pointer items-center gap-3.5 rounded-xl pr-2 text-left transition-colors",
                    isActive ? "bg-[var(--bg-hover)]" : "hover:bg-[var(--bg-hover)]"
                  )}
                >
                  <span className="relative flex w-[38px] shrink-0 justify-center">
                    {st === "now" && !reduce && (
                      <span className="absolute inset-0 m-auto h-6 w-6 animate-ping rounded-full bg-[var(--accent-primary)]/25" aria-hidden />
                    )}
                    <motion.span
                      initial={false}
                      animate={{ scale: isActive ? 1.12 : 1 }}
                      className={cn(
                        "relative z-10 flex h-[22px] w-[22px] items-center justify-center rounded-full text-[11px] font-semibold tabular-nums transition-colors",
                        st === "done" && "bg-[var(--accent-primary)] text-white ring-[3px] ring-[var(--bg-surface)]",
                        st === "now" && "bg-[var(--bg-surface)] text-[var(--accent-primary)] ring-[3px] ring-[var(--accent-primary)]",
                        st === "later" && "bg-[var(--bg-surface)] text-[var(--text-muted)] ring-[1.5px] ring-[var(--border-strong)]"
                      )}
                    >
                      {st === "done" ? <Check className="h-3 w-3" strokeWidth={3.25} aria-label="done" /> : i + 1}
                    </motion.span>
                  </span>
                  <span className="min-w-0 flex-1">
                    <span
                      className={cn(
                        "block truncate text-[13.5px] font-medium leading-5",
                        st === "later" && "text-[var(--text-secondary)]",
                        onThisPage && "text-[var(--accent-primary)]"
                      )}
                    >
                      {s.title}
                    </span>
                    <span
                      className={cn(
                        "block text-xs",
                        st === "now" ? "font-medium text-[var(--accent-primary)]" : "text-[var(--text-muted)]"
                      )}
                    >
                      {st === "done" ? "Done" : st === "now" ? "Do this now" : "Later"}
                    </span>
                  </span>
                </button>

                {/* Inline details (drawer) */}
                {inline && (
                  <AnimatePresence initial={false}>
                    {isActive && (
                      <motion.div
                        initial={{ height: 0, opacity: 0 }}
                        animate={{ height: "auto", opacity: 1 }}
                        exit={{ height: 0, opacity: 0 }}
                        className="absolute bottom-full left-[52px] right-0 z-20 mb-1 overflow-hidden"
                      >
                        <StepCard step={s} index={i} total={n} state={st} onNavigate={onNavigate} compact />
                      </motion.div>
                    )}
                  </AnimatePresence>
                )}
              </li>
            );
          })}
        </ol>
      </div>

      {/* Floating details card (rail). Portalled: the rail's backdrop blur would otherwise clip it. */}
      {!inline && typeof document !== "undefined" && createPortal(
        <AnimatePresence>
          {shown !== null && anchor && (
            <motion.div
              key={shown}
              initial={{ opacity: 0, x: 8 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 8 }}
              transition={{ duration: 0.16 }}
              onMouseEnter={() => setHovered(shown)}
              onMouseLeave={() => setHovered(null)}
              className="fixed z-[65] w-[300px]"
              style={{
                top: Math.max(12, Math.min(anchor.top + anchor.height / 2 - 90, (typeof window !== "undefined" ? window.innerHeight : 900) - 260)),
                right: (typeof window !== "undefined" ? window.innerWidth : 1440) - anchor.left + 12,
              }}
              role="dialog"
              aria-label={`${steps[shown].title} details`}
            >
              <StepCard
                step={steps[shown]}
                index={shown}
                total={n}
                state={stateOf(shown, steps[shown])}
                onNavigate={() => {
                  setPinned(null);
                  setHovered(null);
                  onNavigate?.();
                }}
              />
            </motion.div>
          )}
        </AnimatePresence>,
        document.body
      )}
    </div>
  );
}

function StepCard({
  step,
  index,
  total,
  state,
  onNavigate,
  compact,
}: {
  step: WorkflowStepInfo;
  index: number;
  total: number;
  state: "done" | "now" | "later";
  onNavigate?: () => void;
  compact?: boolean;
}) {
  return (
    <div
      className={cn(
        "rounded-[16px] border border-[var(--border-subtle)] bg-[var(--bg-elevated)]",
        compact ? "p-4 shadow-[var(--shadow-raised)]" : "p-5 shadow-[var(--shadow-popover)]"
      )}
    >
      <div className="flex items-center justify-between gap-3">
        <span className="text-xs font-medium tabular-nums text-[var(--text-muted)]">
          Step {index + 1} of {total}
        </span>
        <span
          className={cn(
            "rounded-full px-2.5 py-0.5 text-[11px] font-medium",
            state === "done" && "bg-[var(--status-pass-bg)] text-[var(--status-pass)]",
            state === "now" && "bg-[var(--accent-soft)] text-[var(--accent-primary)]",
            state === "later" && "bg-[var(--fill-secondary)] text-[var(--text-secondary)]"
          )}
        >
          {state === "done" ? "Done" : state === "now" ? "Do this now" : "Later"}
        </span>
      </div>
      <h3 className="mt-2 text-[16px] font-semibold tracking-[-0.02em]">{step.title}</h3>
      <p className="mt-1.5 text-[13px] leading-5 text-[var(--text-secondary)]">{step.hint}</p>
      <p className="mt-3 rounded-[10px] bg-[var(--bg-panel)] px-3 py-2 text-[12.5px] text-[var(--text-primary)]">{step.detail}</p>
      <Link
        href={step.href}
        onClick={onNavigate}
        className={buttonClasses(state === "now" ? "primary" : "secondary", "sm", "mt-4 w-full")}
      >
        {state === "done" ? "Review this step" : "Go to this step"}
        <ArrowRight className="h-3.5 w-3.5" />
      </Link>
    </div>
  );
}
