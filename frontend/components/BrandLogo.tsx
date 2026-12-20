"use client";

import React from "react";

/**
 * Brand mark: a drafting-blue tile with a gabled plan outline and a check stroke —
 * "a building plan, verified". Variants allow use on fixed dark/light backgrounds.
 */
export function BrandMark({
  size = 36,
  variant = "auto",
}: {
  size?: number;
  variant?: "auto" | "dark" | "light";
}) {
  const tile = variant === "auto" ? "var(--accent-primary)" : variant === "dark" ? "#6D8CFF" : "#3157D5";
  const ink = variant === "dark" ? "#0D0F14" : "#FFFFFF";
  const stroke = variant === "auto" ? "var(--accent-contrast)" : ink;
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true" className="shrink-0">
      <rect width="64" height="64" rx="15" fill={tile} />
      <path d="M17 46V26.5L32 17L47 26.5V46" stroke={stroke} strokeWidth="3.6" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M13 46H51" stroke={stroke} strokeWidth="2.4" strokeLinecap="round" opacity="0.7" />
      <path d="M25.5 35.5L30 40L39 31" stroke={stroke} strokeWidth="3.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function BrandLogo({
  compact = false,
  size = 34,
  variant = "auto",
  subtitle = "Compliance intelligence",
}: {
  compact?: boolean;
  size?: number;
  variant?: "auto" | "dark" | "light";
  subtitle?: string;
}) {
  const titleColor = variant === "dark" ? "#FFFFFF" : variant === "light" ? "#171B26" : "var(--text-primary)";
  const subColor = variant === "dark" ? "#A3AAB8" : variant === "light" ? "#626B7A" : "var(--text-muted)";
  return (
    <div className="inline-flex items-center gap-2.5 select-none">
      <BrandMark size={size} variant={variant} />
      {!compact && (
        <div className="min-w-0 leading-tight">
          <div className="text-[15px] font-semibold tracking-[-0.015em]" style={{ color: titleColor }}>
            RERA Auditor AI
          </div>
          {subtitle && (
            <div className="truncate text-xs" style={{ color: subColor }}>
              {subtitle}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
