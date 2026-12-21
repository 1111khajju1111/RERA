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
  if (isLoading) return <Skeleton className="h-48" />;
  if (!data) return null;
  const summary = data.coverage_summary;
  return (
    <section className="space-y-3" aria-labelledby="cov-h" data-testid="coverage-table">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 id="cov-h" className="text-base font-semibold">Rule coverage across India</h2>
          <p className="max-w-[72ch] text-sm text-[var(--text-secondary)]">{data.notice}</p>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            {Object.entries(summary).map(([k, v]) => `${v} ${k.toLowerCase()}`).join(" · ")}
          </p>
        </div>
        <Input className="max-w-xs" placeholder="Find a state or UT" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Find a state or union territory" />
      </div>
      <div className="max-h-[420px] overflow-auto rounded-[6px] border border-[var(--border-subtle)]">
        <table className="w-full min-w-[1400px] text-left text-sm">
          <thead className="sticky top-0 bg-[var(--bg-panel)] text-xs text-[var(--text-muted)]">
            <tr>
              <th className="px-3 py-2 font-medium">State / UT</th>
              <th className="px-3 py-2 font-medium">Status</th>
              <th className="px-3 py-2 font-medium">Official RERA source</th>
              {MATRIX_COLS.map((c) => <th key={c.key} className="px-3 py-2 font-medium">{c.label}</th>)}
              <th className="px-3 py-2 font-medium">Verified rules</th>
              <th className="min-w-[340px] px-3 py-2 font-medium">What this means</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((j) => (
              <tr key={j.code} className="border-t border-[var(--border-subtle)] align-top">
                <td className="px-3 py-2 font-medium">{j.name}{j.kind === "UT" && <span className="ml-1 text-xs text-[var(--text-muted)]">UT</span>}</td>
                <td className="px-3 py-2"><CoverageBadge status={j.coverage.status} /></td>
                <td className="px-3 py-2 text-xs">
                  {j.coverage.matrix?.rera_official_source.source?.url ? (
                    <a className="underline underline-offset-2" href={j.coverage.matrix.rera_official_source.source.url} target="_blank" rel="noreferrer">
                      {new URL(j.coverage.matrix.rera_official_source.source.url).hostname}
                    </a>
                  ) : <span className="text-[var(--text-muted)]">Not available</span>}
                </td>
                {MATRIX_COLS.map((c) => {
                  const layer = j.coverage.matrix?.layers.find((l) => l.key === c.key);
                  return (
                    <td key={c.key} className="px-3 py-2" data-layer={c.key}>
                      <CoverageBadge status={layer?.status} message={layer?.source?.note || layer?.label} />
                      {layer && layer.rule_count > 0 && <span className="ml-1 text-xs tabular-nums text-[var(--text-muted)]">{layer.rule_count}</span>}
                    </td>
                  );
                })}
                <td className="px-3 py-2 tabular-nums">{j.coverage.state_verified_rule_count} of {j.coverage.state_rule_count}</td>
                <td className="min-w-[340px] px-3 py-2 text-xs text-[var(--text-secondary)]">{j.coverage.plain_message}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
