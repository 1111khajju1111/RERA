"use client";

import React from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useChartColors } from "@/hooks/useChartColors";

type Pt = { x: number | null; y: number | null };

const axis = { fontSize: 12, tickLine: false, axisLine: false } as const;
const tooltipStyle = {};

export function fmt(v: unknown, digits = 3): string {
  if (v === null || v === undefined) return "Not enough data";
  if (typeof v === "number") {
    if (!Number.isFinite(v)) return "Not enough data";
    return Number.isInteger(v) ? v.toLocaleString() : v.toFixed(digits);
  }
  if (typeof v === "boolean") return v ? "yes" : "no";
  return String(v);
}

function ChartFrame({ title, caption, children, height = 240 }: { title: string; caption?: string; children: React.ReactNode; height?: number }) {
  return (
    <figure className="surface-card p-5 @6xl:p-6">
      <figcaption className="mb-4">
        <span className="text-[15px] font-semibold tracking-[-0.015em]">{title}</span>
        {caption && <span className="mt-0.5 block text-[13px] text-[var(--text-secondary)]">{caption}</span>}
      </figcaption>
      <div style={{ height }}>{children}</div>
    </figure>
  );
}

/** ROC or PR curve with the chance diagonal shown as a dashed reference. */
export function CurveChart({ data, kind }: { data: Pt[]; kind: "roc" | "pr" }) {
  const cc = useChartColors();
  const isRoc = kind === "roc";
  return (
    <ChartFrame
      title={isRoc ? "ROC curve" : "Precision-recall curve"}
      caption={isRoc ? "Solid: this system. Dashed: random guessing." : "How precision changes as more positives are recovered."}
    >
      <ResponsiveContainer>
        <LineChart data={data} margin={{ top: 6, right: 12, bottom: 18, left: 0 }}>
          <CartesianGrid stroke={cc.grid} vertical={false} />
          <XAxis dataKey="x" type="number" domain={[0, 1]} {...axis} label={{ value: isRoc ? "False positive rate" : "Recall", position: "insideBottom", offset: -8, fill: cc.axis, fontSize: 12 }} />
          <YAxis type="number" domain={[0, 1]} {...axis} width={34} />
          <Tooltip {...tooltipStyle} formatter={(v: number) => fmt(v)} labelFormatter={(l) => `${isRoc ? "FPR" : "Recall"} ${fmt(Number(l))}`} />
          {isRoc && <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} stroke={cc.axis} strokeDasharray="4 4" />}
          <Line type="stepAfter" dataKey="y" name={isRoc ? "True positive rate" : "Precision"} stroke={cc.c1} strokeWidth={2.25} dot={false} animationDuration={450} />
        </LineChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/** Predicted vs actual with the perfect-prediction line. */
export function ScatterTruthChart({ data, unit }: { data: Pt[]; unit?: string }) {
  const cc = useChartColors();
  const vals = data.flatMap((d) => [d.x ?? 0, d.y ?? 0]);
  const max = vals.length ? Math.max(...vals) : 1;
  const min = vals.length ? Math.min(0, ...vals) : 0;
  return (
    <ChartFrame title="Predicted against actual" caption="Points on the dashed line are perfect. Distance from it is the error.">
      <ResponsiveContainer>
        <ScatterChart margin={{ top: 6, right: 12, bottom: 18, left: 0 }}>
          <CartesianGrid stroke={cc.grid} />
          <XAxis dataKey="x" type="number" name="Actual" domain={[min, max]} {...axis} label={{ value: `Actual${unit ? ` (${unit})` : ""}`, position: "insideBottom", offset: -8, fill: cc.axis, fontSize: 12 }} />
          <YAxis dataKey="y" type="number" name="Predicted" domain={[min, max]} {...axis} width={44} />
          <ReferenceLine segment={[{ x: min, y: min }, { x: max, y: max }]} stroke={cc.axis} strokeDasharray="4 4" />
          <Tooltip {...tooltipStyle} formatter={(v: number) => fmt(v)} />
          <Scatter data={data} fill={cc.c1} shape="circle" />
        </ScatterChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

export function BarsChart({ data, title, caption, xLabel, valueName = "Value", domain }: {
  data: Array<{ x: string | number; y: number | null }>;
  title: string;
  caption?: string;
  xLabel?: string;
  valueName?: string;
  domain?: [number, number];
}) {
  const cc = useChartColors();
  return (
    <ChartFrame title={title} caption={caption}>
      <ResponsiveContainer>
        <BarChart data={data.map((d) => ({ ...d, y: d.y ?? 0, missing: d.y === null }))} margin={{ top: 6, right: 12, bottom: 18, left: 0 }}>
          <CartesianGrid stroke={cc.grid} vertical={false} />
          <XAxis dataKey="x" {...axis} label={xLabel ? { value: xLabel, position: "insideBottom", offset: -8, fill: cc.axis, fontSize: 12 } : undefined} />
          <YAxis {...axis} width={36} domain={domain} />
          <Tooltip {...tooltipStyle} cursor={{ fill: cc.panel, opacity: 0.6 }} formatter={(v: number, _n, p) => ((p?.payload as { missing?: boolean })?.missing ? "Not enough data" : fmt(v))} />
          <Bar dataKey="y" name={valueName} fill={cc.c1} radius={[6, 6, 0, 0]} maxBarSize={44} animationDuration={450} />
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/** Two or more runs compared on shared metrics; identity carried by grey step AND legend. */
export function CompareBars({ rows, runs }: { rows: Array<{ metric: string; values: Record<string, number | null> }>; runs: Array<{ id: string; label: string }> }) {
  const cc = useChartColors();
  const fills = [cc.c1, cc.c2, cc.c3];
  const data = rows.map((r) => ({ metric: r.metric, ...Object.fromEntries(runs.map((x) => [x.id, r.values[x.id] ?? 0])) }));
  return (
    <ChartFrame title="Run comparison" caption="Only metrics between 0 and 1 are drawn; the table lists every metric." height={280}>
      <ResponsiveContainer>
        <BarChart data={data} margin={{ top: 6, right: 12, bottom: 30, left: 0 }}>
          <CartesianGrid stroke={cc.grid} vertical={false} />
          <XAxis dataKey="metric" {...axis} interval={0} angle={-20} textAnchor="end" height={50} />
          <YAxis {...axis} width={34} domain={[0, 1]} />
          <Tooltip {...tooltipStyle} cursor={{ fill: cc.panel, opacity: 0.6 }} formatter={(v: number) => fmt(v)} />
          <Legend wrapperStyle={{ fontSize: 12 }} />
          {runs.slice(0, 3).map((r, i) => (
            <Bar key={r.id} dataKey={r.id} name={r.label} fill={fills[i]} radius={[4, 4, 0, 0]} maxBarSize={22} />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/** Confusion matrix as an accent-intensity grid. Every cell prints its count. */
export function ConfusionMatrix({ labels, matrix, axes }: { labels: string[]; matrix: number[][]; axes?: string }) {
  const max = Math.max(1, ...matrix.flat());
  return (
    <figure className="surface-card overflow-x-auto p-5 @6xl:p-6">
      <figcaption className="mb-4">
        <span className="text-[15px] font-semibold tracking-[-0.015em]">Confusion matrix</span>
        <span className="mt-0.5 block text-[13px] text-[var(--text-secondary)]">{axes ? `${axes.charAt(0).toUpperCase()}${axes.slice(1)}.` : "Rows are the correct label, columns are what the system said."} Deeper blue cells hold more items; outlined diagonal cells are correct.</span>
      </figcaption>
      <table className="border-separate border-spacing-1 text-xs" data-testid="confusion-matrix">
        <thead>
          <tr>
            <th className="p-1" />
            {labels.map((l) => (
              <th key={l} scope="col" className="max-w-[90px] p-1.5 text-left font-semibold text-[var(--text-secondary)]">{l}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {matrix.map((row, i) => (
            <tr key={labels[i]}>
              <th scope="row" className="p-1.5 pr-3 text-left font-semibold text-[var(--text-secondary)]">{labels[i]}</th>
              {row.map((v, j) => {
                const t = v / max;
                const dark = t > 0.55;
                return (
                  <td
                    key={j}
                    title={`${labels[i]} → ${labels[j]}: ${v}`}
                    className="h-12 min-w-[56px] rounded-[8px] text-center font-semibold tabular-nums"
                    style={{
                      background: `color-mix(in srgb, var(--accent-primary) ${Math.round(t * 88)}%, var(--bg-panel))`,
                      color: dark ? "#ffffff" : "var(--text-primary)",
                      boxShadow: i === j ? "inset 0 0 0 2px var(--status-pass)" : undefined,
                    }}
                  >
                    {v}
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </figure>
  );
}
