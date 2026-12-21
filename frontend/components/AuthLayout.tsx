"use client";

import React from "react";
import { Moon, Sun } from "lucide-react";
import { BrandMark } from "@/components/BrandLogo";
import { useAppStore } from "@/stores/useAppStore";

/** Centred, quiet sign-in surface shared by the login and registration pages. */
export function AuthLayout({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
}) {
  const { theme, toggleTheme } = useAppStore();
  return (
    <div className="relative flex min-h-screen flex-col items-center bg-[var(--bg-canvas)] px-4 py-10">
      {/* soft accent glow behind the card */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-x-0 top-0 h-[420px] opacity-70"
        style={{
          background:
            "radial-gradient(60% 60% at 50% 0%, color-mix(in srgb, var(--accent-primary) 14%, transparent), transparent 70%)",
        }}
      />
      <button
        type="button"
        onClick={toggleTheme}
        className="fixed right-5 top-5 z-10 flex h-9 w-9 cursor-pointer items-center justify-center rounded-full bg-[var(--fill-secondary)] text-[var(--text-secondary)] transition-colors hover:bg-[var(--fill-secondary-hover)] hover:text-[var(--text-primary)]"
        aria-label="Toggle theme"
      >
        {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
      </button>

      <div className="relative flex w-full max-w-[420px] flex-1 flex-col justify-center">
        <div className="mb-8 flex flex-col items-center text-center">
          <BrandMark size={56} />
          <h1 className="mt-6 text-[30px] font-semibold leading-tight tracking-[-0.03em]">{title}</h1>
          <p className="mt-2 max-w-sm text-[15px] leading-6 text-[var(--text-secondary)]">{subtitle}</p>
        </div>
        <div className="rounded-[22px] bg-[var(--bg-surface)] p-7 shadow-[var(--shadow-raised)] ring-1 ring-[var(--border-subtle)] sm:p-8">
          {children}
        </div>
        {footer && <div className="mt-6 text-center text-[14px] text-[var(--text-secondary)]">{footer}</div>}
      </div>

      <p className="relative mt-10 text-center text-xs text-[var(--text-muted)]">
        RERA Auditor AI · Building plan compliance decision support. Results are not an official approval.
      </p>
    </div>
  );
}
