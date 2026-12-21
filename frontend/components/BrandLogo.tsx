"use client";

import React from "react";

export function BrandMark({
  size = 36,
  variant = "auto",
}: {
  size?: number;
  variant?: "auto" | "dark" | "light";
}) {
  // Solid square in the ink colour with the drawing cut out in the paper colour.
  const ink = variant === "dark" ? "#FFFFFF" : variant === "light" ? "#000000" : "var(--text-primary)";
  const paper = variant === "dark" ? "#000000" : variant === "light" ? "#FFFFFF" : "var(--bg-canvas)";
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" className="shrink-0">
      <rect width="64" height="64" rx="8" fill={ink} />
      <path d="M15 47V25L32 14.5L49 25V47" stroke={paper} strokeWidth="3.4" strokeLinecap="square" strokeLinejoin="miter" />
      <path d="M11 47H53" stroke={paper} strokeWidth="2" strokeLinecap="square" />
      <path d="M25.5 37.5L30.5 42.5L40 33" stroke={paper} strokeWidth="3.6" strokeLinecap="square" strokeLinejoin="miter" />
    </svg>
  );
}

export function BrandLogo({
  compact = false,
  size = 34,
  variant = "auto",
  subtitle = "Compliance & CAD/BIM Intelligence",
}: {
  compact?: boolean;
  size?: number;
  variant?: "auto" | "dark" | "light";
  subtitle?: string;
}) {
  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      <BrandMark size={size} variant={variant} />
      {!compact && (
        <div className="min-w-0 leading-tight">
          <div className="flex items-center gap-1.5 text-sm font-bold tracking-tight text-[var(--text-primary)]">
            <span>RERA AUDITOR</span>
            <span className="rounded-[3px] border border-[var(--text-primary)] px-1.5 py-0.5 text-[10px] font-extrabold">
              AI
            </span>
          </div>
          {subtitle && (
            <div className="truncate text-[10px] font-medium text-[var(--text-muted)]">
              {subtitle}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
