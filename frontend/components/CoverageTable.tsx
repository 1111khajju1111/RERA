"use client";

import React, { useMemo, useState } from "react";
import { CoverageBadge, Input, Skeleton } from "@/components/ui/primitives";
import { useJurisdictions } from "@/components/JurisdictionSelector";

const MATRIX_COLS = [
  { key: "state_building", label: "State building rules" },
  { key: "local_bylaws", label: "Local bye-laws" },
  { key: "fire", label: "Fire" },
  { key: "accessibility", label: "Accessibility" },
];

/** Transparent rule coverage for every State and Union Territory, layer by layer. */
export function CoverageTable() {
  const { data, isLoading } = useJurisdictions();
  const [q, setQ] = useState("");
  const rows = useMemo(
    () => (data?.items || []).filter((j) => !q.trim() || j.name.toLowerCase().includes(q.toLowerCase())),
    [data, q]
  );
  if (isLoading) return <Skeleton className="h-48 rounded-[var(--radius-card)]" />;
  if (!data) return null;
  const summary = data.coverage_summary;
  return (
    <section className="flex flex-col gap-4" aria-labelledby="cov-h" data-testid="coverage-table">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 id="cov-h" className="text-[21px] font-semibold tracking-[-0.025em]">Rule coverage across India</h2>
          <p className="mt-1 max-w-[72ch] text-[14px] leading-6 text-[var(--text-secondary)]">{data.notice}</p>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            {Object.entries(summary).map(([k, v]) => `${v} ${k.toLowerCase()}`).join(" · ")}
          </p>
        </div>
        <Input className="max-w-xs rounded-full" placeholder="Find a state or UT" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Find a state or union territory" />
      </div>
      <div className="surface-card max-h-[560px] overflow-auto">
        <table className="data-table min-w-[1400px]">
          <thead className="z-10">
            <tr>
              <th className="sticky left-0 z-20">State / UT</th>
              <th>Status</th>
              <th>Official RERA source</th>
              {MATRIX_COLS.map((c) => <th key={c.key}>{c.label}</th>)}
              <th>Verified rules</th>
              <th className="min-w-[340px]">What this means</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((j) => (
              <tr key={j.code} className="align-top">
                <td className="sticky left-0 bg-[var(--bg-surface)] font-medium">{j.name}{j.kind === "UT" && <span className="ml-1 text-xs text-[var(--text-muted)]">UT</span>}</td>
                <td><CoverageBadge status={j.coverage.status} /></td>
                <td className="text-xs">
                  {j.coverage.matrix?.rera_official_source.source?.url ? (
                    <a className="text-[var(--accent-primary)] hover:underline" href={j.coverage.matrix.rera_official_source.source.url} target="_blank" rel="noreferrer">
                      {new URL(j.coverage.matrix.rera_official_source.source.url).hostname}
                    </a>
                  ) : <span className="text-[var(--text-muted)]">Not available</span>}
                </td>
                {MATRIX_COLS.map((c) => {
                  const layer = j.coverage.matrix?.layers.find((l) => l.key === c.key);
                  return (
                    <td key={c.key} data-layer={c.key}>
                      <CoverageBadge status={layer?.status} message={layer?.source?.note || layer?.label} />
                      {layer && layer.rule_count > 0 && <span className="ml-1 text-xs tabular-nums text-[var(--text-muted)]">{layer.rule_count}</span>}
                    </td>
                  );
                })}
                <td className="tabular-nums">{j.coverage.state_verified_rule_count} of {j.coverage.state_rule_count}</td>
                <td className="min-w-[340px] text-xs leading-5 text-[var(--text-secondary)]">{j.coverage.plain_message}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
