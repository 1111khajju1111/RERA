"use client";

import React from "react";
import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import { motion, AnimatePresence } from "framer-motion";
import {
  X,
  CheckCircle2,
  XCircle,
  ScanSearch,
  CircleHelp,
  MinusCircle,
  Loader2,
  AlertTriangle,
  Info,
} from "lucide-react";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/* ------------------------------------------------------------------ */
/* Buttons                                                             */
/* ------------------------------------------------------------------ */

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "ghost" | "danger" | "outline";
  size?: "sm" | "md" | "lg" | "icon";
  loading?: boolean;
}

const BUTTON_VARIANTS: Record<NonNullable<ButtonProps["variant"]>, string> = {
  primary:
    "bg-[var(--accent-primary)] text-[var(--accent-contrast)] font-medium hover:bg-[var(--accent-hover)]",
  secondary:
    "bg-[var(--fill-secondary)] text-[var(--text-primary)] hover:bg-[var(--fill-secondary-hover)] font-medium",
  outline:
    "bg-transparent text-[var(--accent-primary)] border border-[var(--accent-primary)]/45 hover:bg-[var(--accent-soft)] font-medium",
  ghost:
    "bg-transparent text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-[var(--bg-hover)] font-medium",
  danger:
    "bg-[var(--status-fail)] text-white font-medium hover:brightness-95",
};

const BUTTON_SIZES: Record<NonNullable<ButtonProps["size"]>, string> = {
  sm: "h-8 px-3.5 text-[13px] rounded-full gap-1.5",
  md: "h-9 px-4 text-sm rounded-full gap-2",
  lg: "h-11 px-6 text-[15px] rounded-full gap-2",
  icon: "h-9 w-9 rounded-full",
};

export function buttonClasses(
  variant: ButtonProps["variant"] = "primary",
  size: ButtonProps["size"] = "md",
  className?: string
) {
  return cn(
    "inline-flex shrink-0 items-center justify-center whitespace-nowrap select-none transition-[background-color,border-color,color,box-shadow,filter] duration-150 cursor-pointer disabled:opacity-50 disabled:cursor-not-allowed disabled:pointer-events-none focus:outline-none focus-visible:ring-[3px] focus-visible:ring-[var(--accent-ring)] [&_svg]:shrink-0",
    BUTTON_VARIANTS[variant],
    BUTTON_SIZES[size],
    className
  );
}

export function Button({
  className,
  variant = "primary",
  size = "md",
  loading = false,
  disabled,
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      className={buttonClasses(variant, size, className)}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...props}
    >
      {loading && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
      {children}
    </button>
  );
}

/** Square icon-only button with an accessible label and hover tooltip. */
export function IconButton({
  label,
  className,
  children,
  variant = "ghost",
  tooltipSide = "bottom",
  ...props
}: Omit<ButtonProps, "size"> & { label: string; tooltipSide?: "bottom" | "right" | "top" }) {
  return (
    <Tooltip content={label} side={tooltipSide}>
      <button
        type="button"
        aria-label={label}
        className={buttonClasses(variant, "icon", className)}
        {...props}
      >
        {children}
      </button>
    </Tooltip>
  );
}

/* ------------------------------------------------------------------ */
/* Tooltip (CSS-only, keyboard accessible through focus-within)        */
/* ------------------------------------------------------------------ */

export function Tooltip({
  content,
  children,
  side = "top",
  className,
}: {
  content: React.ReactNode;
  children: React.ReactNode;
  side?: "top" | "bottom" | "right";
  className?: string;
}) {
  const pos = {
    top: "bottom-full left-1/2 -translate-x-1/2 mb-2",
    bottom: "top-full left-1/2 -translate-x-1/2 mt-2",
    right: "left-full top-1/2 -translate-y-1/2 ml-3",
  }[side];
  return (
    <span className={cn("group/tt relative inline-flex", className)}>
      {children}
      <span
        role="tooltip"
        className={cn(
          "pointer-events-none absolute z-[60] whitespace-nowrap rounded-md bg-[#1d1d1f]/90 px-2.5 py-1.5 text-xs font-medium text-white opacity-0 shadow-lg backdrop-blur transition-opacity duration-150 group-hover/tt:opacity-100 group-focus-within/tt:opacity-100 dark:bg-[#f5f5f7]/90 dark:text-[#1d1d1f]",
          pos
        )}
      >
        {content}
      </span>
    </span>
  );
}

/* ------------------------------------------------------------------ */
/* Cards & layout                                                      */
/* ------------------------------------------------------------------ */

export function Card({
  className,
  children,
  padding = "md",
  ...rest
}: React.HTMLAttributes<HTMLDivElement> & {
  className?: string;
  children: React.ReactNode;
  padding?: "none" | "sm" | "md" | "lg";
}) {
  const pad = { none: "", sm: "p-4", md: "p-5 sm:p-7", lg: "p-6 sm:p-8" }[padding];
  return (
    <div {...rest} className={cn("surface-card min-w-0", pad, className)}>
      {children}
    </div>
  );
}

/** Heading row inside a card: title, optional description and trailing actions. */
export function CardHeader({
  title,
  description,
  icon,
  actions,
  className,
}: {
  title: React.ReactNode;
  description?: React.ReactNode;
  icon?: React.ReactNode;
  actions?: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("mb-5 flex flex-wrap items-start justify-between gap-x-4 gap-y-2", className)}>
      <div className="flex min-w-0 items-start gap-3">
        {icon && (
          <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-[9px] bg-[var(--accent-soft)] text-[var(--accent-primary)] [&_svg]:h-4 [&_svg]:w-4">
            {icon}
          </div>
        )}
        <div className="min-w-0">
          <h2 className="text-[17px] font-semibold leading-6 tracking-[-0.02em] text-[var(--text-primary)]">{title}</h2>
          {description && (
            <p className="mt-0.5 text-[13px] leading-5 text-[var(--text-secondary)]">{description}</p>
          )}
        </div>
      </div>
      {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
  badge,
  icon,
}: {
  title: string;
  subtitle?: React.ReactNode;
  actions?: React.ReactNode;
  badge?: React.ReactNode;
  icon?: React.ReactNode;
}) {
  return (
    <header className="flex flex-col justify-between gap-5 pb-2 @3xl:flex-row @3xl:items-end">
      <div className="flex min-w-0 items-start gap-4">
        {icon && (
          <div className="hidden h-12 w-12 shrink-0 items-center justify-center rounded-[14px] bg-[var(--accent-soft)] text-[var(--accent-primary)] sm:flex [&_svg]:h-6 [&_svg]:w-6">
            {icon}
          </div>
        )}
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-[28px] font-semibold tracking-[-0.03em] text-[var(--text-primary)] sm:text-[34px] sm:leading-10">
              {title}
            </h1>
            {badge}
          </div>
          {subtitle && (
            <p className="mt-2 max-w-3xl text-[15px] leading-6 text-[var(--text-secondary)]">
              {subtitle}
            </p>
          )}
        </div>
      </div>
      {actions && (
        <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>
      )}
    </header>
  );
}

/** Standard vertical rhythm for a page body. */
export function PageStack({ className, children }: { className?: string; children: React.ReactNode }) {
  return <div className={cn("flex flex-col gap-8", className)}>{children}</div>;
}

export function SectionTitle({
  title,
  description,
  actions,
  className,
}: {
  title: React.ReactNode;
  description?: React.ReactNode;
  actions?: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-wrap items-end justify-between gap-3", className)}>
      <div className="min-w-0">
        <h2 className="text-[21px] font-semibold tracking-[-0.025em]">{title}</h2>
        {description && <p className="mt-0.5 text-[13px] text-[var(--text-secondary)]">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Metrics                                                             */
/* ------------------------------------------------------------------ */

export function StatDisplay({
  label,
  value,
  hint,
  icon,
  tone = "default",
  footer,
}: {
  label: string;
  value: string | number;
  hint?: React.ReactNode;
  icon?: React.ReactNode;
  tone?: "default" | "success" | "error" | "warning" | "accent";
  footer?: React.ReactNode;
}) {
  const iconTone: Record<string, string> = {
    default: "bg-[var(--bg-panel)] text-[var(--text-secondary)]",
    accent: "bg-[var(--accent-soft)] text-[var(--accent-primary)]",
    success: "bg-[var(--status-pass-bg)] text-[var(--status-pass)]",
    error: "bg-[var(--status-fail-bg)] text-[var(--status-fail)]",
    warning: "bg-[var(--status-review-bg)] text-[var(--status-review)]",
  };
  return (
    <div className="surface-card flex min-w-0 flex-col p-5 @6xl:p-6">
      <div className="flex items-start justify-between gap-3">
        <span className="text-[13px] font-medium text-[var(--text-secondary)]">{label}</span>
        {icon && (
          <span
            className={cn(
              "flex h-8 w-8 shrink-0 items-center justify-center rounded-full [&_svg]:h-4 [&_svg]:w-4 [&_svg]:!text-current",
              iconTone[tone]
            )}
          >
            {icon}
          </span>
        )}
      </div>
      <div className="mt-4 text-[34px] font-semibold leading-none tracking-[-0.035em] tabular-nums text-[var(--text-primary)]">
        {value}
      </div>
      {hint && (
        <div className="mt-2.5 text-[12.5px] leading-5 text-[var(--text-muted)]">{hint}</div>
      )}
      {footer && <div className="mt-4 border-t border-[var(--border-subtle)] pt-3">{footer}</div>}
    </div>
  );
}

/** Horizontal stacked proportion bar with an accessible text summary. */
export function ProportionBar({
  segments,
  className,
  label,
}: {
  segments: Array<{ value: number; color: string; label: string }>;
  className?: string;
  label?: string;
}) {
  const total = segments.reduce((s, x) => s + x.value, 0);
  return (
    <div
      className={cn("flex h-2 w-full gap-[2px] overflow-hidden rounded-full bg-[var(--bg-panel)]", className)}
      role="img"
      aria-label={
        label ??
        segments.map((s) => `${s.label}: ${s.value}`).join(", ")
      }
    >
      {total > 0 &&
        segments
          .filter((s) => s.value > 0)
          .map((s) => (
            <span
              key={s.label}
              style={{ width: `${(s.value / total) * 100}%`, background: s.color }}
              className="h-full first:rounded-l-full last:rounded-r-full"
            />
          ))}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Badges                                                              */
/* ------------------------------------------------------------------ */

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
    | "na"
    | "accent";
  className?: string;
}) {
  const styles: Record<string, string> = {
    pass: "status-pass",
    fail: "status-fail",
    unknown: "status-unknown",
    review: "status-review",
    critical: "status-fail font-semibold",
    info: "border-[var(--border-subtle)] bg-[var(--bg-panel)] text-[var(--text-secondary)]",
    accent: "border-transparent bg-[var(--accent-soft)] text-[var(--accent-primary)]",
    neutral:
      "bg-[var(--bg-panel)] text-[var(--text-secondary)] border-[var(--border-subtle)]",
    na: "status-na",
  };

  return (
    <span
      className={cn(
        "inline-flex max-w-full items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium leading-5 whitespace-nowrap",
        styles[variant],
        className
      )}
    >
      {children}
    </span>
  );
}

/* ------------------------------------------------------------------ */
/* Forms                                                               */
/* ------------------------------------------------------------------ */

const CONTROL =
  "w-full rounded-[var(--radius-control)] border border-[var(--border-strong)]/70 bg-[var(--bg-surface)] text-sm text-[var(--text-primary)] placeholder:text-[var(--text-muted)] transition-[border-color,box-shadow] duration-150 hover:border-[var(--border-strong)] focus:border-[var(--accent-primary)] focus:outline-none focus:ring-[3px] focus:ring-[var(--accent-ring)] disabled:cursor-not-allowed disabled:opacity-60 aria-[invalid=true]:border-[var(--status-fail)]";

export function Input({
  className,
  ...props
}: React.InputHTMLAttributes<HTMLInputElement>) {
  return <input className={cn(CONTROL, "h-10 px-3.5", className)} {...props} />;
}

export function Textarea({
  className,
  ...props
}: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea className={cn(CONTROL, "min-h-[96px] px-3 py-2.5 leading-6", className)} {...props} />;
}

export function Select({
  className,
  ...props
}: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className={cn(
        CONTROL,
        "h-10 w-auto cursor-pointer appearance-none bg-[length:16px] bg-[right_10px_center] bg-no-repeat pr-9 pl-3",
        "bg-[url(\"data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23929aaa' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='m6 9 6 6 6-6'/%3E%3C/svg%3E\")]",
        className
      )}
      {...props}
    />
  );
}

/** Label + control + description/error, with consistent spacing. */
export function Field({
  label,
  htmlFor,
  description,
  error,
  required,
  children,
  className,
}: {
  label: React.ReactNode;
  htmlFor?: string;
  description?: React.ReactNode;
  error?: React.ReactNode;
  required?: boolean;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex min-w-0 flex-col gap-1.5", className)}>
      <label htmlFor={htmlFor} className="text-[13px] font-medium text-[var(--text-primary)]">
        {label}
        {required && (
          <span className="ml-0.5 text-[var(--status-fail)]" aria-hidden>
            *
          </span>
        )}
      </label>
      {children}
      {error ? (
        <p role="alert" className="flex items-center gap-1.5 text-xs text-[var(--status-fail)]">
          <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden />
          {error}
        </p>
      ) : description ? (
        <p className="text-xs leading-5 text-[var(--text-muted)]">{description}</p>
      ) : null}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Segmented control / tabs                                            */
/* ------------------------------------------------------------------ */

export function SegmentedControl<T extends string>({
  value,
  onChange,
  options,
  className,
  ariaLabel,
  size = "md",
}: {
  value: T;
  onChange: (v: T) => void;
  options: Array<{ value: T; label: React.ReactNode; icon?: React.ReactNode; testId?: string }>;
  className?: string;
  ariaLabel?: string;
  size?: "sm" | "md";
}) {
  return (
    <div
      role="tablist"
      aria-label={ariaLabel}
      className={cn(
        "inline-flex max-w-full items-center gap-0.5 overflow-x-auto rounded-full bg-[var(--fill-secondary)] p-[3px]",
        className
      )}
    >
      {options.map((o) => {
        const active = o.value === value;
        return (
          <button
            key={o.value}
            type="button"
            role="tab"
            aria-selected={active}
            data-testid={o.testId}
            onClick={() => onChange(o.value)}
            className={cn(
              "inline-flex shrink-0 cursor-pointer items-center gap-1.5 rounded-full font-medium whitespace-nowrap transition-colors [&_svg]:h-4 [&_svg]:w-4",
              size === "sm" ? "h-7 px-3 text-xs" : "h-8 px-4 text-[13px]",
              active
                ? "bg-[var(--bg-surface)] text-[var(--text-primary)] shadow-[0_1px_3px_rgba(0,0,0,0.1),0_0_0_0.5px_rgba(0,0,0,0.04)] dark:bg-[#5a5a5e]"
                : "text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            )}
          >
            {o.icon}
            {o.label}
          </button>
        );
      })}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Feedback                                                            */
/* ------------------------------------------------------------------ */

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      aria-hidden
      className={cn(
        "animate-pulse rounded-[var(--radius-control)] bg-[var(--bg-panel)]",
        className
      )}
    />
  );
}

export function Spinner({ className }: { className?: string }) {
  return <Loader2 className={cn("h-4 w-4 animate-spin text-[var(--text-muted)]", className)} aria-label="Loading" />;
}

export function Callout({
  tone = "info",
  title,
  children,
  className,
  icon,
}: {
  tone?: "info" | "warning" | "error" | "success" | "neutral";
  title?: React.ReactNode;
  children?: React.ReactNode;
  className?: string;
  icon?: React.ReactNode;
}) {
  const map = {
    info: { cls: "border-[var(--accent-primary)]/25 bg-[var(--accent-soft)] text-[var(--accent-primary)]", Icon: Info },
    warning: { cls: "border-[var(--status-review-border)] bg-[var(--status-review-bg)] text-[var(--status-review)]", Icon: AlertTriangle },
    error: { cls: "border-[var(--status-fail-border)] bg-[var(--status-fail-bg)] text-[var(--status-fail)]", Icon: XCircle },
    success: { cls: "border-[var(--status-pass-border)] bg-[var(--status-pass-bg)] text-[var(--status-pass)]", Icon: CheckCircle2 },
    neutral: { cls: "border-[var(--border-subtle)] bg-[var(--bg-panel)] text-[var(--text-secondary)]", Icon: Info },
  }[tone];
  const Icon = map.Icon;
  return (
    <div className={cn("flex items-start gap-3 rounded-[var(--radius-panel)] border px-4 py-3.5", map.cls, className)}>
      <span className="mt-0.5 shrink-0 [&_svg]:h-4 [&_svg]:w-4">{icon ?? <Icon aria-hidden />}</span>
      <div className="min-w-0 text-[13px] leading-5">
        {title && <p className="font-semibold">{title}</p>}
        {children && <div className={cn("text-[var(--text-secondary)]", title && "mt-0.5")}>{children}</div>}
      </div>
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  className,
}: {
  icon?: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-[var(--radius-card)] bg-[var(--bg-panel)] px-6 py-14 text-center",
        className
      )}
    >
      {icon && (
        <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-[var(--bg-surface)] text-[var(--text-secondary)] shadow-[var(--shadow-card)] [&_svg]:h-5 [&_svg]:w-5">
          {icon}
        </div>
      )}
      <h3 className="text-[17px] font-semibold tracking-[-0.02em] text-[var(--text-primary)]">
        {title}
      </h3>
      <p className="mt-1.5 max-w-md text-[13px] leading-5 text-[var(--text-secondary)]">
        {description}
      </p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function Modal({
  open,
  onClose,
  title,
  description,
  children,
  size = "md",
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  children: React.ReactNode;
  size?: "md" | "lg";
}) {
  React.useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  return (
    <AnimatePresence>
      {open && (
        <div
          className="fixed inset-0 z-50 flex items-end justify-center p-0 sm:items-center sm:p-4"
          role="dialog"
          aria-modal="true"
          aria-label={title}
        >
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={onClose}
            className="fixed inset-0 bg-black/30 backdrop-blur-sm"
          />
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 12 }}
            transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
            className={cn(
              "relative z-10 max-h-[calc(100dvh-1rem)] w-full overflow-y-auto rounded-t-[22px] bg-[var(--bg-elevated)] shadow-[var(--shadow-popover)] sm:max-h-[calc(100dvh-2rem)] sm:rounded-[22px]",
              size === "lg" ? "sm:max-w-2xl" : "sm:max-w-lg"
            )}
          >
            <div className="flex items-start justify-between gap-4 border-b border-[var(--border-subtle)] px-6 py-5">
              <div className="min-w-0">
                <h2 className="text-[19px] font-semibold tracking-[-0.022em] text-[var(--text-primary)]">
                  {title}
                </h2>
                {description && (
                  <p className="mt-1 text-[13px] text-[var(--text-secondary)]">{description}</p>
                )}
              </div>
              <button
                type="button"
                onClick={onClose}
                className="-mr-1.5 rounded-lg p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
                aria-label="Close dialog"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="px-6 py-5">{children}</div>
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
    <div className="flex items-center justify-between gap-5">
      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <span className="text-sm font-medium text-[var(--text-primary)]">
            {label}
          </span>
          <span
            className={cn(
              "rounded-md px-1.5 py-px text-[11px] font-semibold",
              checked
                ? "bg-[var(--status-pass-bg)] text-[var(--status-pass)]"
                : "bg-[var(--bg-panel)] text-[var(--text-muted)]"
            )}
          >
            {checked ? "ON" : "OFF"}
          </span>
        </div>
        {description && (
          <p className="mt-1 text-[13px] leading-5 text-[var(--text-secondary)]">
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
          "relative inline-flex h-[30px] w-[50px] shrink-0 cursor-pointer items-center rounded-full p-0.5 transition-colors duration-150 focus:outline-none focus-visible:ring-[3px] focus-visible:ring-[var(--accent-ring)] disabled:cursor-not-allowed disabled:opacity-50",
          checked ? "bg-[#34c759]" : "bg-[var(--fill-secondary-hover)]"
        )}
      >
        <motion.span
          layout
          transition={{ type: "spring", stiffness: 600, damping: 36 }}
          className={cn(
            "inline-block h-[26px] w-[26px] rounded-full bg-white shadow-[0_2px_4px_rgba(0,0,0,0.2),0_0_0_0.5px_rgba(0,0,0,0.04)]",
            checked ? "ml-auto" : "mr-auto"
          )}
        />
      </button>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Compliance status                                                   */
/* ------------------------------------------------------------------ */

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

export const STATUS_META: Record<
  ComplianceStatus,
  { cls: string; Icon: React.ElementType; label: string; color: string }
> = {
  PASS: { cls: "status-pass", Icon: CheckCircle2, label: "Pass", color: "var(--status-pass)" },
  FAIL: { cls: "status-fail", Icon: XCircle, label: "Fail", color: "var(--status-fail)" },
  "NEEDS REVIEW": { cls: "status-review", Icon: ScanSearch, label: "Needs review", color: "var(--status-review)" },
  "NOT DETECTED": { cls: "status-unknown", Icon: CircleHelp, label: "Not detected", color: "var(--status-muted)" },
  "NOT APPLICABLE": { cls: "status-na", Icon: MinusCircle, label: "Not applicable", color: "var(--status-na)" },
};

/** Status chip: icon + word + tint. Never relies on colour alone. */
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
  const m = STATUS_META[s] ?? STATUS_META["NOT DETECTED"];
  const Icon = m.Icon;
  return (
    <span
      title={STATUS_PLAIN[s]}
      data-status={s}
      className={cn(
        "inline-flex shrink-0 items-center gap-1.5 rounded-full font-medium whitespace-nowrap",
        size === "md" ? "px-3 py-1 text-[13px]" : "px-2.5 py-0.5 text-xs leading-5",
        m.cls,
        className
      )}
    >
      <Icon className={size === "md" ? "h-4 w-4" : "h-3.5 w-3.5"} aria-hidden strokeWidth={2} />
      {m.label}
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
  const Icon = s === "VERIFIED" ? CheckCircle2 : cls === "status-review" ? ScanSearch : CircleHelp;
  return (
    <span title={message} data-coverage={s} className={cn("inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium leading-5 whitespace-nowrap", cls)}>
      <Icon className="h-3.5 w-3.5" aria-hidden />
      {label}
    </span>
  );
}

/** Label / value pair for metadata lists. */
export function KeyValue({
  label,
  value,
  className,
  mono,
}: {
  label: React.ReactNode;
  value: React.ReactNode;
  className?: string;
  mono?: boolean;
}) {
  return (
    <div className={cn("flex min-w-0 flex-col gap-1", className)}>
      <dt className="text-xs text-[var(--text-muted)]">{label}</dt>
      <dd className={cn("truncate text-sm font-medium text-[var(--text-primary)]", mono && "font-mono text-[13px] tabular-nums")}>
        {value}
      </dd>
    </div>
  );
}
