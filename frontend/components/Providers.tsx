"use client";

import React, { useEffect, useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import { X, CheckCircle2, AlertTriangle, Info } from "lucide-react";
import { useAppStore } from "@/stores/useAppStore";

export function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 15_000,
            retry: 1,
          },
        },
      })
  );

  const theme = useAppStore((s) => s.theme);
  const toasts = useAppStore((s) => s.toasts);
  const dismissToast = useAppStore((s) => s.dismissToast);

  useEffect(() => {
    const root = document.documentElement;
    if (theme === "dark") {
      root.classList.add("dark");
    } else {
      root.classList.remove("dark");
    }
  }, [theme]);

  return (
    <QueryClientProvider client={queryClient}>
      {/* Framer Motion follows the OS "reduce motion" setting (CSS animations already do, see globals.css) */}
      <MotionConfig reducedMotion="user">
      {children}
      <div
        aria-live="polite"
        className="fixed bottom-5 right-5 z-[80] flex w-[calc(100vw-2.5rem)] max-w-sm flex-col gap-2"
      >
        <AnimatePresence>
          {toasts.map((t) => (
            <motion.div
              key={t.id}
              initial={{ opacity: 0, y: 16, scale: 0.96 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: 12, scale: 0.96 }}
              className="flex items-start gap-3 rounded-[16px] border border-[var(--border-subtle)] bg-[var(--glass)] p-4 shadow-[var(--shadow-popover)] backdrop-blur-xl"
            >
              {t.variant === "success" && (
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[var(--status-pass)]" />
              )}
              {t.variant === "error" && (
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--status-fail)]" />
              )}
              {t.variant === "info" && (
                <Info className="mt-0.5 h-4 w-4 shrink-0 text-[var(--accent-primary)]" />
              )}
              <div className="min-w-0 flex-1">
                <p className="text-[13.5px] font-semibold text-[var(--text-primary)]">
                  {t.title}
                </p>
                {t.description && (
                  <p className="mt-0.5 text-[13px] leading-5 text-[var(--text-secondary)]">
                    {t.description}
                  </p>
                )}
              </div>
              <button
                onClick={() => dismissToast(t.id)}
                className="cursor-pointer rounded-full p-0.5 text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                aria-label="Dismiss notification"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
      </MotionConfig>
    </QueryClientProvider>
  );
}
