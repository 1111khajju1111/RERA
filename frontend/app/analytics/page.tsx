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
import { Card, PageHeader, Select, StatDisplay } from "@/components/ui/primitives";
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

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Compliance Analytics"
          subtitle="Pass-rate denominators strictly exclude NOT DETECTED & NEEDS REVIEW rules"
          actions={
            <div className="flex flex-wrap gap-2">
              <Select
                value={projectId}
                onChange={(e) => setProjectId(e.target.value)}
                className="py-1.5 text-xs"
              >
                <option value="">All Projects</option>
                {projects?.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </Select>
              <Select
                value={severity}
                onChange={(e) => setSeverity(e.target.value)}
                className="py-1.5 text-xs"
              >
                <option value="">All Severities</option>
                <option value="Critical">Critical</option>
                <option value="High">High</option>
                <option value="Medium">Medium</option>
              </Select>
              <Select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="py-1.5 text-xs"
              >
                <option value="">All Statuses</option>
                <option value="PASS">PASS</option>
                <option value="FAIL">FAIL</option>
                <option value="NOT DETECTED">NOT DETECTED</option>
                <option value="NEEDS REVIEW">NEEDS REVIEW</option>
              </Select>
            </div>
          }
        />

        <div className="grid grid-cols-2 gap-3 md:grid-cols-6">
          <StatDisplay label="Total Rules" value={data?.total_evaluated_rules ?? 0} />
          <StatDisplay label="Passed" value={data?.passed_rules ?? 0} tone="success" />
          <StatDisplay label="Failed" value={data?.failed_rules ?? 0} tone="error" />
          <StatDisplay label="Unknown" value={data?.unknown_rules ?? 0} />
          <StatDisplay label="Needs Review" value={data?.needs_review_rules ?? 0} tone="warning" />
          <StatDisplay
            label="Verified Pass Rate"
            value={
              data?.pass_rate_pct !== null && data?.pass_rate_pct !== undefined
                ? `${data.pass_rate_pct}%`
                : "N/A"
            }
            hint={`${data?.passed_rules ?? 0} / ${data?.pass_rate_denominator ?? 0} assessed`}
            tone="accent"
          />
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <h2 className="mb-3 text-sm font-semibold">
              Category-wise Compliance Breakdown
            </h2>
            {!data?.by_category?.length ? (
              <p className="text-xs text-[var(--text-secondary)]">
                No compliance findings match the selected filters.
              </p>
            ) : (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.by_category}>
                    <CartesianGrid
                      strokeDasharray="3 3"
                      stroke="rgba(189, 189, 189, 0.15)"
                    />
                    <XAxis dataKey="category" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Bar dataKey="passed" fill="#F2F2F2" />
                    <Bar dataKey="failed" fill="#FFFFFF" />
                    <Bar dataKey="unknown" fill="#777777" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </Card>

          <Card>
            <h2 className="mb-3 text-sm font-semibold">
              Floor-wise Findings Distribution
            </h2>
            {!data?.by_floor?.length ? (
              <p className="text-xs text-[var(--text-secondary)]">
                No floor-level findings available yet.
              </p>
            ) : (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.by_floor}>
                    <CartesianGrid
                      strokeDasharray="3 3"
                      stroke="rgba(189, 189, 189, 0.15)"
                    />
                    <XAxis dataKey="floor" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Bar dataKey="passed" fill="#F2F2F2" />
                    <Bar dataKey="failed" fill="#FFFFFF" />
                    <Bar dataKey="needs_review" fill="#BDBDBD" />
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
