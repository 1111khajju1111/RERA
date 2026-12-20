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

type Pt = { x: number | null; y: number | null };

const axis = { stroke: "var(--text-muted)", fontSize: 11, tickLine: false } as const;
const tooltipStyle = {
  contentStyle: {
    background: "var(--bg-elevated)",
    border: "1px solid var(--border-strong)",
    borderRadius: 4,
    fontSize: 12,
    color: "var(--text-primary)",
  },
  labelStyle: { color: "var(--text-secondary)" },
  itemStyle: { color: "var(--text-primary)" },
};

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
    <figure className="surface-card p-4">
      <figcaption className="mb-2">
        <span className="text-sm font-semibold">{title}</span>
        {caption && <span className="mt-0.5 block text-xs text-[var(--text-muted)]">{caption}</span>}
      </figcaption>
      <div style={{ height }}>{children}</div>
    </figure>
  );
}

/** ROC or PR curve with the chance diagonal shown as a dashed reference. */
export function CurveChart({ data, kind }: { data: Pt[]; kind: "roc" | "pr" }) {
  const isRoc = kind === "roc";
  return (
    <ChartFrame
      title={isRoc ? "ROC curve" : "Precision-recall curve"}
      caption={isRoc ? "Solid: this system. Dashed: random guessing." : "How precision changes as more positives are recovered."}
    >
      <ResponsiveContainer>
        <LineChart data={data} margin={{ top: 6, right: 12, bottom: 18, left: 0 }}>
          <CartesianGrid stroke="var(--chart-grid)" vertical={false} />
          <XAxis dataKey="x" type="number" domain={[0, 1]} {...axis} label={{ value: isRoc ? "False positive rate" : "Recall", position: "insideBottom", offset: -8, fill: "var(--text-muted)", fontSize: 11 }} />
          <YAxis type="number" domain={[0, 1]} {...axis} width={34} />
          <Tooltip {...tooltipStyle} formatter={(v: number) => fmt(v)} labelFormatter={(l) => `${isRoc ? "FPR" : "Recall"} ${fmt(Number(l))}`} />
          {isRoc && <ReferenceLine segment={[{ x: 0, y: 0 }, { x: 1, y: 1 }]} stroke="var(--chart-2)" strokeDasharray="4 4" />}
          <Line type="stepAfter" dataKey="y" name={isRoc ? "True positive rate" : "Precision"} stroke="var(--chart-1)" strokeWidth={2} dot={false} animationDuration={450} />
        </LineChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/** Predicted vs actual with the perfect-prediction line. */
export function ScatterTruthChart({ data, unit }: { data: Pt[]; unit?: string }) {
  const vals = data.flatMap((d) => [d.x ?? 0, d.y ?? 0]);
  const max = vals.length ? Math.max(...vals) : 1;
  const min = vals.length ? Math.min(0, ...vals) : 0;
  return (
    <ChartFrame title="Predicted against actual" caption="Points on the dashed line are perfect. Distance from it is the error.">
      <ResponsiveContainer>
        <ScatterChart margin={{ top: 6, right: 12, bottom: 18, left: 0 }}>
          <CartesianGrid stroke="var(--chart-grid)" />
          <XAxis dataKey="x" type="number" name="Actual" domain={[min, max]} {...axis} label={{ value: `Actual${unit ? ` (${unit})` : ""}`, position: "insideBottom", offset: -8, fill: "var(--text-muted)", fontSize: 11 }} />
          <YAxis dataKey="y" type="number" name="Predicted" domain={[min, max]} {...axis} width={44} />
          <ReferenceLine segment={[{ x: min, y: min }, { x: max, y: max }]} stroke="var(--chart-2)" strokeDasharray="4 4" />
          <Tooltip {...tooltipStyle} formatter={(v: number) => fmt(v)} />
          <Scatter data={data} fill="var(--chart-1)" shape="circle" />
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
  return (
    <ChartFrame title={title} caption={caption}>
      <ResponsiveContainer>
        <BarChart data={data.map((d) => ({ ...d, y: d.y ?? 0, missing: d.y === null }))} margin={{ top: 6, right: 12, bottom: 18, left: 0 }}>
          <CartesianGrid stroke="var(--chart-grid)" vertical={false} />
          <XAxis dataKey="x" {...axis} label={xLabel ? { value: xLabel, position: "insideBottom", offset: -8, fill: "var(--text-muted)", fontSize: 11 } : undefined} />
          <YAxis {...axis} width={36} domain={domain} />
          <Tooltip {...tooltipStyle} cursor={{ fill: "var(--accent-soft)" }} formatter={(v: number, _n, p) => ((p?.payload as { missing?: boolean })?.missing ? "Not enough data" : fmt(v))} />
          <Bar dataKey="y" name={valueName} fill="var(--chart-1)" radius={[4, 4, 0, 0]} maxBarSize={44} animationDuration={450} />
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/** Two or more runs compared on shared metrics; identity carried by grey step AND legend. */
export function CompareBars({ rows, runs }: { rows: Array<{ metric: string; values: Record<string, number | null> }>; runs: Array<{ id: string; label: string }> }) {
  const fills = ["var(--chart-1)", "var(--chart-2)", "var(--chart-3)"];
  const data = rows.map((r) => ({ metric: r.metric, ...Object.fromEntries(runs.map((x) => [x.id, r.values[x.id] ?? 0])) }));
  return (
    <ChartFrame title="Run comparison" caption="Only metrics between 0 and 1 are drawn; the table lists every metric." height={280}>
      <ResponsiveContainer>
        <BarChart data={data} margin={{ top: 6, right: 12, bottom: 30, left: 0 }}>
          <CartesianGrid stroke="var(--chart-grid)" vertical={false} />
          <XAxis dataKey="metric" {...axis} interval={0} angle={-20} textAnchor="end" height={50} />
          <YAxis {...axis} width={34} domain={[0, 1]} />
          <Tooltip {...tooltipStyle} cursor={{ fill: "var(--accent-soft)" }} formatter={(v: number) => fmt(v)} />
          <Legend wrapperStyle={{ fontSize: 12, color: "var(--text-secondary)" }} />
          {runs.slice(0, 3).map((r, i) => (
            <Bar key={r.id} dataKey={r.id} name={r.label} fill={fills[i]} stroke="var(--text-primary)" strokeWidth={i === 2 ? 1 : 0} radius={[3, 3, 0, 0]} maxBarSize={22} />
          ))}
        </BarChart>
      </ResponsiveContainer>
    </ChartFrame>
  );
}

/** Confusion matrix as a monochrome intensity grid. Every cell prints its count. */
export function ConfusionMatrix({ labels, matrix, axes }: { labels: string[]; matrix: number[][]; axes?: string }) {
  const max = Math.max(1, ...matrix.flat());
  return (
    <figure className="surface-card overflow-x-auto p-4">
      <figcaption className="mb-3">
        <span className="text-sm font-semibold">Confusion matrix</span>
        <span className="mt-0.5 block text-xs text-[var(--text-muted)]">{axes ? `${axes.charAt(0).toUpperCase()}${axes.slice(1)}.` : "Rows are the correct label, columns are what the system said."} Darker cells hold more items; the diagonal is correct.</span>
      </figcaption>
      <table className="border-collapse text-xs" data-testid="confusion-matrix">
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
                    className="h-11 min-w-[52px] border border-[var(--bg-canvas)] text-center font-semibold tabular-nums"
                    style={{
                      background: `color-mix(in srgb, var(--text-primary) ${Math.round(t * 92)}%, var(--bg-panel))`,
                      color: dark ? "var(--bg-canvas)" : "var(--text-primary)",
                      outline: i === j ? "1.5px solid var(--text-primary)" : undefined,
                      outlineOffset: -3,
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
