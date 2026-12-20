"use client";

import React from "react";
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import { motion, AnimatePresence } from "framer-motion";
import { X, Check, TriangleAlert, ScanSearch, CircleHelp, Minus } from "lucide-react";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "ghost" | "danger" | "outline";
  size?: "sm" | "md" | "lg";
}

export function Button({
  className,
  variant = "primary",
  size = "md",
  ...props
}: ButtonProps) {
  const variants: Record<string, string> = {
    primary:
      "bg-[var(--accent-primary)] text-[var(--accent-contrast)] font-semibold hover:bg-[var(--accent-hover)]",
    secondary:
      "bg-[var(--bg-panel)] text-[var(--text-primary)] border border-[var(--border-subtle)] hover:border-[var(--border-strong)] font-medium",
    outline:
      "bg-transparent text-[var(--text-primary)] border border-[var(--border-subtle)] hover:bg-[var(--bg-panel)] font-medium",
    ghost:
      "bg-transparent text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--bg-panel)] font-medium",
    danger:
      "bg-[var(--status-error)] text-white hover:opacity-90 font-semibold",
  };
  const sizes: Record<string, string> = {
    sm: "px-3 py-1.5 text-xs rounded-[4px]",
    md: "px-4 py-2 text-sm rounded-[4px]",
    lg: "px-5 py-3 text-sm rounded-[4px]",
  };
  return (
    <button
      className={cn(
        "inline-flex items-center justify-center gap-2 transition-[background-color,border-color,transform] duration-150 active:scale-[0.98] cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-primary)]",
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    />
  );
}

export function Card({
  className,
  children,
  ...rest
}: React.HTMLAttributes<HTMLDivElement> & {
  className?: string;
  children: React.ReactNode;
}) {
  return <div {...rest} className={cn("surface-card p-5", className)}>{children}</div>;
}

export function PageHeader({
  title,
  subtitle,
  actions,
  badge,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
  badge?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col justify-between gap-3 border-b border-[var(--border-subtle)] pb-4 sm:flex-row sm:items-center">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-xl font-bold tracking-tight text-[var(--text-primary)] sm:text-2xl">
            {title}
          </h1>
          {badge}
        </div>
        {subtitle && (
          <p className="mt-1 text-xs text-[var(--text-secondary)] sm:text-sm">
            {subtitle}
          </p>
        )}
      </div>
      {actions && (
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          {actions}
        </div>
      )}
    </div>
  );
}

export function StatDisplay({
  label,
  value,
  hint,
  icon,
  tone = "default",
}: {
  label: string;
  value: string | number;
  hint?: string;
  icon?: React.ReactNode;
  tone?: "default" | "success" | "error" | "warning" | "accent";
}) {
  const toneClasses: Record<string, string> = {
    default: "text-[var(--text-primary)]",
    success: "text-[var(--text-primary)]",
    error: "text-[var(--text-primary)] underline decoration-2 underline-offset-4",
    warning: "text-[var(--text-secondary)]",
    accent: "text-[var(--text-primary)]",
  };
  return (
    <div className="surface-card p-4 transition-colors hover:border-[var(--border-strong)]">
      <div className="flex items-center justify-between text-xs font-medium text-[var(--text-secondary)]">
        <span>{label}</span>
        {icon}
      </div>
      <div className={cn("mt-2 text-2xl font-bold tabular-nums", toneClasses[tone])}>
        {value}
      </div>
      {hint && (
        <div className="mt-1 text-[11px] text-[var(--text-muted)]">{hint}</div>
      )}
    </div>
  );
}

export function Badge({
  children,
  variant = "neutral",
  className,
}: {
  children: React.ReactNode;
  variant?:
    | "pass"
    | "fail"
    | "unknown"
    | "review"
    | "critical"
    | "info"
    | "neutral"
    | "na";
  className?: string;
}) {
  const styles: Record<string, string> = {
    pass: "status-pass",
    fail: "status-fail",
    unknown: "status-unknown",
    review: "status-review",
    critical: "status-fail font-bold",
    info: "border-[var(--border-strong)] text-[var(--text-secondary)]",
    neutral:
      "bg-[var(--bg-panel)] text-[var(--text-secondary)] border-[var(--border-subtle)]",
    na: "status-na",
  };

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-[3px] border px-2 py-0.5 text-xs font-semibold",
        styles[variant],
        className
      )}
    >
      {children}
    </span>
  );
}

export function Input({
  className,
  ...props
}: React.InputHTMLAttributes<HTMLInputElement>) {
  return (
    <input
      className={cn(
        "w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3 py-2 text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:outline-none focus:ring-2 focus:ring-[var(--accent-primary)]",
        className
      )}
      {...props}
    />
  );
}

export function Select({
  className,
  ...props
}: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className={cn(
        "rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-3 py-2 text-sm text-[var(--text-primary)] focus:outline-none focus:ring-2 focus:ring-[var(--accent-primary)]",
        className
      )}
      {...props}
    />
  );
}

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      className={cn(
        "animate-pulse rounded-[4px] bg-[var(--bg-panel)]",
        className
      )}
    />
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: {
  icon?: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="surface-panel flex flex-col items-center justify-center px-6 py-10 text-center">
      {icon && (
        <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-[4px] border border-[var(--border-subtle)] text-[var(--text-primary)]">
          {icon}
        </div>
      )}
      <h3 className="text-sm font-semibold text-[var(--text-primary)]">
        {title}
      </h3>
      <p className="mt-1 max-w-md text-xs text-[var(--text-secondary)]">
        {description}
      </p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function Modal({
  open,
  onClose,
  title,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <AnimatePresence>
      {open && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          role="dialog"
          aria-modal="true"
          aria-label={title}
        >
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-black/75"
          />
          <motion.div
            initial={{ opacity: 0, scale: 0.97, y: 8 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.97, y: 8 }}
            transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
            className="surface-card relative z-10 max-h-[calc(100vh-2rem)] w-full max-w-lg overflow-y-auto p-6"
          >
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-base font-bold text-[var(--text-primary)]">
                {title}
              </h2>
              <button
                onClick={onClose}
                className="rounded-lg p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-panel)]"
                aria-label="Close dialog"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            {children}
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}

export function AnimatedSwitch({
  checked,
  onChange,
  disabled,
  label,
  description,
  testId,
}: {
  checked: boolean;
  onChange: (next: boolean) => void;
  disabled?: boolean;
  label: string;
  description?: string;
  testId?: string;
}) {
  return (
    <div className="flex items-center justify-between gap-4">
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <span className="text-sm font-medium text-[var(--text-primary)]">
            {label}
          </span>
          <span
            className={cn(
              "rounded px-1.5 py-0.5 text-[10px] font-bold tracking-wider uppercase",
              checked
                ? "bg-[var(--text-primary)] text-[var(--bg-canvas)]"
                : "border border-[var(--border-subtle)] text-[var(--text-muted)]"
            )}
          >
            {checked ? "ON" : "OFF"}
          </span>
        </div>
        {description && (
          <p className="mt-0.5 text-xs text-[var(--text-secondary)]">
            {description}
          </p>
        )}
      </div>

      <button
        type="button"
        role="switch"
        aria-checked={checked}
        aria-label={label}
        data-testid={testId}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={cn(
          "relative inline-flex h-7 w-13 shrink-0 cursor-pointer items-center rounded-full border p-0.5 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--accent-primary)] disabled:opacity-50",
          checked
            ? "border-[var(--text-primary)] bg-[var(--text-primary)]"
            : "border-[var(--border-strong)] bg-[var(--bg-canvas)]"
        )}
      >
        <motion.span
          layout
          transition={{ type: "spring", stiffness: 500, damping: 32 }}
          className={cn(
            "inline-block h-5.5 w-5.5 rounded-full shadow-sm",
            checked ? "ml-auto bg-[var(--bg-canvas)]" : "mr-auto bg-[var(--text-muted)]"
          )}
        />
      </button>
    </div>
  );
}


export type ComplianceStatus = "PASS" | "FAIL" | "NOT DETECTED" | "NEEDS REVIEW" | "NOT APPLICABLE";

export const STATUS_PLAIN: Record<ComplianceStatus, string> = {
  PASS: "This meets the rule.",
  FAIL: "This does not meet the rule.",
  "NOT DETECTED":
    "We could not clearly find this information in your drawing. Please check it manually.",
  "NEEDS REVIEW":
    "We found something, but a person needs to confirm it before it can be trusted.",
  "NOT APPLICABLE": "This rule does not apply to this project.",
};

/** Monochrome status chip: icon + word + border pattern. Never relies on colour. */
export function StatusBadge({
  status,
  className,
  size = "sm",
}: {
  status: string;
  className?: string;
  size?: "sm" | "md";
}) {
  const s = (status || "").toUpperCase().replace(/_/g, " ") as ComplianceStatus;
  const map: Record<string, { cls: string; Icon: React.ElementType }> = {
    PASS: { cls: "status-pass", Icon: Check },
    FAIL: { cls: "status-fail", Icon: TriangleAlert },
    "NEEDS REVIEW": { cls: "status-review", Icon: ScanSearch },
    "NOT DETECTED": { cls: "status-unknown", Icon: CircleHelp },
    "NOT APPLICABLE": { cls: "status-na", Icon: Minus },
  };
  const m = map[s] ?? map["NOT DETECTED"];
  const Icon = m.Icon;
  return (
    <span
      title={STATUS_PLAIN[s]}
      data-status={s}
      className={cn(
        "inline-flex shrink-0 items-center gap-1.5 rounded-[3px] font-semibold whitespace-nowrap",
        size === "md" ? "px-2.5 py-1 text-sm" : "px-2 py-0.5 text-xs",
        m.cls,
        className
      )}
    >
      <Icon className={size === "md" ? "h-4 w-4" : "h-3.5 w-3.5"} aria-hidden strokeWidth={2.25} />
      {s === "PASS" ? "Pass" : s === "FAIL" ? "Fail" : s === "NEEDS REVIEW" ? "Needs review" : s === "NOT APPLICABLE" ? "Not applicable" : "Not detected"}
    </span>
  );
}

/** Coverage status for a jurisdiction, with plain explanation available as title. */
export function CoverageBadge({ status, message }: { status?: string | null; message?: string }) {
  const s = (status || "NOT AVAILABLE").toUpperCase();
  const cls =
    s === "VERIFIED"
      ? "status-pass"
      : s === "PARTIALLY VERIFIED"
        ? "status-review"
        : s === "NEEDS REVIEW" || s === "NEEDS HUMAN REVIEW" || s === "NOT VERIFIED"
          ? "status-review"
          : "status-unknown";
  const label =
    s === "VERIFIED" ? "Rules verified"
      : s === "PARTIALLY VERIFIED" ? "Partly verified"
      : s === "NEEDS REVIEW" || s === "NEEDS HUMAN REVIEW" ? "Needs human review"
      : s === "NOT VERIFIED" ? "Source listed, not verified"
      : s === "OFFICIAL SOURCE LISTED" ? "Official source listed"
      : "Not available";
  return (
    <span title={message} data-coverage={s} className={cn("inline-flex items-center gap-1.5 rounded-[3px] px-2 py-0.5 text-xs font-semibold whitespace-nowrap", cls)}>
      {label}
    </span>
  );
}
