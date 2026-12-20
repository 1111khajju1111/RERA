"use client";

import { useEffect, useState } from "react";
import { useAppStore } from "@/stores/useAppStore";

/**
 * Resolves design-token colours to concrete hex values for chart libraries
 * (Recharts, MapLibre, Three.js) that cannot read CSS variables. Re-reads on theme change.
 */
const TOKENS = {
  pass: "--status-pass",
  fail: "--status-fail",
  review: "--status-review",
  muted: "--status-muted",
  na: "--status-na",
  accent: "--accent-primary",
  c1: "--chart-1",
  c2: "--chart-2",
  c3: "--chart-3",
  c4: "--chart-4",
  grid: "--chart-grid",
  axis: "--chart-axis",
  text: "--text-primary",
  textSecondary: "--text-secondary",
  surface: "--bg-surface",
  panel: "--bg-panel",
  border: "--border-subtle",
} as const;

export type ChartColors = Record<keyof typeof TOKENS, string>;

const LIGHT_FALLBACK: ChartColors = {
  pass: "#248a3d",
  fail: "#d70015",
  review: "#b25000",
  muted: "#6e6e73",
  na: "#8e8e93",
  accent: "#0071e3",
  c1: "#0071e3",
  c2: "#5e5ce6",
  c3: "#30b0c7",
  c4: "#bf5af2",
  grid: "#ececf0",
  axis: "#86868b",
  text: "#1d1d1f",
  textSecondary: "#6e6e73",
  surface: "#ffffff",
  panel: "#f5f5f7",
  border: "#e5e5ea",
};

export function useChartColors(): ChartColors {
  const theme = useAppStore((s) => s.theme);
  const [colors, setColors] = useState<ChartColors>(LIGHT_FALLBACK);

  useEffect(() => {
    // Wait a frame so the <html> class change from Providers has applied.
    const id = requestAnimationFrame(() => {
      const cs = getComputedStyle(document.documentElement);
      const next = { ...LIGHT_FALLBACK };
      (Object.keys(TOKENS) as Array<keyof typeof TOKENS>).forEach((k) => {
        const v = cs.getPropertyValue(TOKENS[k]).trim();
        if (v) next[k] = v;
      });
      setColors(next);
    });
    return () => cancelAnimationFrame(id);
  }, [theme]);

  return colors;
}
