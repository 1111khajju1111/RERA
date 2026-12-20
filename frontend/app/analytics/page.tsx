"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  CartesianGrid,
} from "recharts";
import { AppShell } from "@/components/AppShell";
import { Card, CardHeader, PageHeader, ProportionBar, Select, StatDisplay, STATUS_META } from "@/components/ui/primitives";
import { BarChart3 } from "lucide-react";
import { useChartColors } from "@/hooks/useChartColors";

const CheckIcon = STATUS_META.PASS.Icon;
const FailIcon = STATUS_META.FAIL.Icon;
const ReviewIcon = STATUS_META["NEEDS REVIEW"].Icon;
const UnknownIcon = STATUS_META["NOT DETECTED"].Icon;
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import type { Project } from "@/types";

interface AnalyticsResponse {
  total_evaluated_rules: number;
  passed_rules: number;
  failed_rules: number;
  unknown_rules: number;
  needs_review_rules: number;
  critical_findings: number;
  pass_rate_pct: number | null;
  pass_rate_denominator: number;
  by_category: Array<{
    category: string;
    passed: number;
    failed: number;
    unknown: number;
    needs_review: number;
  }>;
  by_floor: Array<{
    floor: string;
    passed: number;
    failed: number;
    unknown: number;
    needs_review: number;
  }>;
}

export default function AnalyticsPage() {
  const router = useRouter();
  const { _hasHydrated, token } = useAppStore();
  const [projectId, setProjectId] = useState("");
  const [severity, setSeverity] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const cc = useChartColors();

  useEffect(() => {
    if (_hasHydrated && !token) router.push("/login");
  }, [_hasHydrated, token, router]);

  const { data: projects } = useQuery({
    queryKey: ["projects-list"],
    queryFn: () => apiFetch<Project[]>("/api/projects"),
    enabled: Boolean(token),
  });

  const params = new URLSearchParams();
  if (projectId) params.set("project_id", projectId);
  if (severity) params.set("severity", severity);
  if (statusFilter) params.set("status", statusFilter);

  const { data } = useQuery({
    queryKey: ["compliance-analytics", projectId, severity, statusFilter],
    queryFn: () =>
      apiFetch<AnalyticsResponse>(`/api/analytics?${params.toString()}`),
    enabled: Boolean(token),
  });

  if (!token) return null;

  const legend = (
    <div className="flex flex-wrap gap-x-4 gap-y-1.5 text-xs text-[var(--text-secondary)]">
      {[
        ["Passed", cc.pass],
        ["Failed", cc.fail],
        ["Needs review", cc.review],
        ["Not detected", cc.muted],
      ].map(([l, c]) => (
        <span key={l} className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-[3px]" style={{ background: c }} />
          {l}
        </span>
      ))}
    </div>
  );

  const bars = (
    <>
      <Bar dataKey="passed" name="Passed" stackId="s" fill={cc.pass} maxBarSize={28} />
      <Bar dataKey="failed" name="Failed" stackId="s" fill={cc.fail} maxBarSize={28} />
      <Bar dataKey="needs_review" name="Needs review" stackId="s" fill={cc.review} maxBarSize={28} />
      <Bar dataKey="unknown" name="Not detected" stackId="s" fill={cc.muted} maxBarSize={28} />
    </>
  );

  const catHeight = Math.max(240, (data?.by_category?.length ?? 0) * 44 + 40);

  return (
    <AppShell>
      <div className="flex flex-col gap-8">
        <PageHeader
          title="Analytics"
          icon={<BarChart3 />}
          subtitle="How rules are performing across projects. The pass rate only counts rules that could be assessed — not detected and needs-review results are excluded."
        />

        <div className="flex flex-col gap-3 @2xl:flex-row">
          <Select aria-label="Project" value={projectId} onChange={(e) => setProjectId(e.target.value)} className="w-full @2xl:w-64">
            <option value="">All projects</option>
            {projects?.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </Select>
          <Select aria-label="Severity" value={severity} onChange={(e) => setSeverity(e.target.value)} className="w-full @2xl:w-44">
            <option value="">All severities</option>
            <option value="Critical">Critical</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
          </Select>
          <Select aria-label="Status" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="w-full @2xl:w-44">
            <option value="">All statuses</option>
            <option value="PASS">Pass</option>
            <option value="FAIL">Fail</option>
            <option value="NOT DETECTED">Not detected</option>
            <option value="NEEDS REVIEW">Needs review</option>
          </Select>
        </div>

        <div className="grid gap-5 @4xl:grid-cols-[1.2fr_2fr]">
          <div className="surface-card flex flex-col justify-between p-6">
            <div>
              <p className="text-[13px] font-medium text-[var(--text-secondary)]">Verified pass rate</p>
              <p className="mt-3 text-[56px] font-semibold leading-none tracking-[-0.045em] tabular-nums">
                {data?.pass_rate_pct !== null && data?.pass_rate_pct !== undefined ? `${data.pass_rate_pct}%` : "N/A"}
              </p>
              <p className="mt-3 text-[13px] text-[var(--text-muted)]">
                {data?.passed_rules ?? 0} passed of {data?.pass_rate_denominator ?? 0} rules that could be assessed
              </p>
            </div>
            <ProportionBar
              className="mt-6 h-2.5"
              segments={[
                { value: data?.passed_rules ?? 0, color: STATUS_META.PASS.color, label: "Passed" },
                { value: data?.failed_rules ?? 0, color: STATUS_META.FAIL.color, label: "Failed" },
                { value: data?.needs_review_rules ?? 0, color: STATUS_META["NEEDS REVIEW"].color, label: "Needs review" },
                { value: data?.unknown_rules ?? 0, color: STATUS_META["NOT DETECTED"].color, label: "Not detected" },
              ]}
            />
          </div>
          <div className="grid grid-cols-2 gap-5 @2xl:grid-cols-3">
            <StatDisplay label="Rules evaluated" value={data?.total_evaluated_rules ?? 0} />
            <StatDisplay label="Passed" value={data?.passed_rules ?? 0} tone="success" icon={<CheckIcon />} />
            <StatDisplay label="Failed" value={data?.failed_rules ?? 0} tone="error" icon={<FailIcon />} />
            <StatDisplay label="Needs review" value={data?.needs_review_rules ?? 0} tone="warning" icon={<ReviewIcon />} />
            <StatDisplay label="Not detected" value={data?.unknown_rules ?? 0} icon={<UnknownIcon />} />
            <StatDisplay label="Critical findings" value={data?.critical_findings ?? 0} tone={(data?.critical_findings ?? 0) > 0 ? "error" : "default"} />
          </div>
        </div>

        <div className="grid items-start gap-6 @5xl:grid-cols-2">
          <Card>
            <CardHeader title="By category" description="Outcome of each rule category" actions={legend} />
            {!data?.by_category?.length ? (
              <p className="rounded-[12px] bg-[var(--bg-panel)] px-5 py-10 text-center text-[13px] text-[var(--text-secondary)]">
                No compliance findings match the selected filters.
              </p>
            ) : (
              <div style={{ height: catHeight }}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.by_category} layout="vertical" margin={{ top: 0, right: 8, left: 8, bottom: 0 }} barCategoryGap="30%">
                    <CartesianGrid horizontal={false} stroke={cc.grid} />
                    <XAxis type="number" allowDecimals={false} tickLine={false} axisLine={false} />
                    <YAxis type="category" dataKey="category" width={150} tickLine={false} axisLine={false} />
                    <Tooltip cursor={{ fill: cc.panel, opacity: 0.6 }} />
                    {bars}
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </Card>

          <Card>
            <CardHeader title="By floor" description="Where in the building findings occur" actions={legend} />
            {!data?.by_floor?.length ? (
              <p className="rounded-[12px] bg-[var(--bg-panel)] px-5 py-10 text-center text-[13px] text-[var(--text-secondary)]">
                No floor-level findings available yet.
              </p>
            ) : (
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.by_floor} margin={{ top: 4, right: 4, left: -16, bottom: 0 }}>
                    <CartesianGrid vertical={false} stroke={cc.grid} />
                    <XAxis dataKey="floor" tickLine={false} axisLine={false} tickMargin={8} />
                    <YAxis allowDecimals={false} tickLine={false} axisLine={false} />
                    <Tooltip cursor={{ fill: cc.panel, opacity: 0.6 }} />
                    {bars}
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
