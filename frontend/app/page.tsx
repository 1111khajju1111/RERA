"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Plus,
  FolderKanban,
  FileCode2,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  Flame,
  ArrowRight,
  Sparkles,
  Clock,
  UploadCloud,
  ShieldCheck,
} from "lucide-react";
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
import { BrandLogo } from "@/components/BrandLogo";
import { EngineControlsPanel } from "@/components/EngineControlsPanel";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  Modal,
  Select,
  Skeleton,
  StatDisplay,
} from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import { ProjectCreateForm } from "@/components/ProjectCreateForm";
import type { Project, ProjectSettings } from "@/types";

interface DashboardSummary {
  total_projects: number;
  total_uploaded_drawings: number;
  total_compliance_checks: number;
  passed_checks: number;
  failed_checks: number;
  not_detected_checks: number;
  needs_review_checks: number;
  critical_findings: number;
  recent_projects: Project[];
  recent_activity: Array<{
    id: string;
    project_id?: string | null;
    action_type: string;
    description: string;
    created_at: string;
  }>;
  analysis_history: Array<{
    run_id: string;
    project_id: string;
    project_name: string;
    jurisdiction: string;
    total_rules: number;
    passed: number;
    failed: number;
    not_detected: number;
    needs_review: number;
    executed_at: string;
  }>;
  compliance_trends: Array<{
    date: string;
    passed: number;
    failed: number;
    needs_review: number;
    not_detected: number;
  }>;
}

export default function DashboardPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { _hasHydrated, token, user, setActiveProjectId, pushToast } = useAppStore();
  const [createOpen, setCreateOpen] = useState(false);
  const [demoLoading, setDemoLoading] = useState(false);

  useEffect(() => {
    if (_hasHydrated && !token) router.push("/login");
  }, [_hasHydrated, token, router]);

  const { data, isLoading, error } = useQuery({
    queryKey: ["dashboard-summary"],
    queryFn: () => apiFetch<DashboardSummary>("/api/projects/dashboard/summary"),
    enabled: Boolean(token),
  });

  const handleLaunchGuidedDemo = async () => {
    setDemoLoading(true);
    try {
      const created = await apiFetch<Project>("/api/projects", {
        method: "POST",
        body: JSON.stringify({
          name: "Guided Exhibition Demo — Pune Residential",
          description:
            "Sample DXF plan demonstrating setback, corridor, room-area, and parking compliance auditing.",
          state_code: "MH",
          city: "Pune",
          local_authority: "Pune Municipal Corporation",
          building_category: "Residential",
        }),
      });
      await apiFetch(
        `/api/projects/${created.id}/load-sample-demo?variant=noncompliant`,
        { method: "POST" }
      );
      await apiFetch(
        `/api/compliance/project/${created.id}/run?include_ai_explanations=false`,
        { method: "POST" }
      );
      setActiveProjectId(created.id);
      pushToast({
        title: "Guided Demo Ready",
        description: "Sample DXF parsed and audited.",
        variant: "success",
      });
      await queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
      await queryClient.invalidateQueries({ queryKey: ["projects-nav"] });
      router.push(`/projects/${created.id}`);
    } catch (err) {
      pushToast({
        title: "Demo launch failed",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setDemoLoading(false);
    }
  };

  if (!token) return null;

  const firstProject = data?.recent_projects?.[0];

  const handleSettingsUpdated = (next: ProjectSettings) => {
    queryClient.setQueryData<DashboardSummary>(["dashboard-summary"], (old) => {
      if (!old) return old;
      return {
        ...old,
        recent_projects: old.recent_projects.map((p) =>
          p.id === next.project_id ? { ...p, settings: next } : p
        ),
      };
    });
  };

  return (
    <AppShell>
      <div className="space-y-6">
        {/* Executive Welcome & Quick Actions */}
        <div className="surface-card flex flex-col justify-between gap-5 p-6 lg:flex-row lg:items-center">
          <div className="space-y-2">
            <div className="flex items-center gap-3">
              <BrandLogo compact size={38} />
              <div>
                <h1 className="text-xl font-bold tracking-tight sm:text-2xl">
                  Welcome back, {user?.full_name?.split(" ")[0] || "Engineer"}
                </h1>
                <p className="text-xs text-[var(--text-secondary)] sm:text-sm">
                  Upload a building drawing, check it against the building rules for its location, and get a clear report.
                </p>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <Button
              variant="secondary"
              onClick={handleLaunchGuidedDemo}
              disabled={demoLoading}
            >
              <Sparkles className="h-4 w-4 text-[var(--accent-primary)]" />
              {demoLoading ? "Preparing Sample..." : "Guided Sample Demo"}
            </Button>
            <Link href="/drawings">
              <Button variant="outline">
                <UploadCloud className="h-4 w-4" />
                Upload Drawing
              </Button>
            </Link>
            <Button
              onClick={() => setCreateOpen(true)}
              data-testid="new-project-btn"
            >
              <Plus className="h-4 w-4" />
              New Project
            </Button>
          </div>
        </div>

        {/* Visual Hierarchy KPIs: 4 Primary Metrics + Compact Secondary Strip */}
        {isLoading ? (
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="h-28" />
            ))}
          </div>
        ) : error ? (
          <Card className="border-[var(--status-fail)]/40 text-sm text-[var(--status-fail)]">
            Could not load dashboard metrics. Ensure the FastAPI backend is
            running on port 8000.
          </Card>
        ) : (
          <>
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              <StatDisplay
                label="Active Projects"
                value={data?.total_projects ?? 0}
                hint={`${data?.total_uploaded_drawings ?? 0} drawings uploaded`}
                icon={
                  <FolderKanban className="h-4 w-4 text-[var(--accent-primary)]" />
                }
                tone="accent"
              />
              <StatDisplay
                label="Compliance Checks"
                value={data?.total_compliance_checks ?? 0}
                hint={`${data?.passed_checks ?? 0} passed • ${data?.failed_checks ?? 0} failed`}
                icon={<ShieldCheck className="h-4 w-4 text-[var(--accent-primary)]" />}
              />
              <StatDisplay
                label="Passed Rules"
                value={data?.passed_checks ?? 0}
                hint="Verified deterministic rules"
                icon={<CheckCircle2 className="h-4 w-4 text-[var(--status-pass)]" />}
                tone="success"
              />
              <StatDisplay
                label="Critical Findings"
                value={data?.critical_findings ?? 0}
                hint={`${data?.needs_review_checks ?? 0} needs review • ${data?.not_detected_checks ?? 0} not detected`}
                icon={<Flame className="h-4 w-4 text-[var(--status-fail)]" />}
                tone={(data?.critical_findings ?? 0) > 0 ? "error" : "default"}
              />
            </div>

            <div className="surface-panel flex flex-wrap items-center justify-between gap-4 px-4 py-2.5 text-xs text-[var(--text-secondary)]">
              <div className="flex flex-wrap items-center gap-5">
                <span className="flex items-center gap-1.5">
                  <FileCode2 className="h-3.5 w-3.5 text-[var(--accent-primary)]" />
                  Drawings: <strong className="text-[var(--text-primary)]">{data?.total_uploaded_drawings ?? 0}</strong>
                </span>
                <span className="flex items-center gap-1.5">
                  <XCircle className="h-3.5 w-3.5 text-[var(--status-fail)]" />
                  Failed: <strong className="text-[var(--status-fail)]">{data?.failed_checks ?? 0}</strong>
                </span>
                <span className="flex items-center gap-1.5">
                  <AlertTriangle className="h-3.5 w-3.5 text-[var(--status-review)]" />
                  Needs Review: <strong className="text-[var(--status-review)]">{data?.needs_review_checks ?? 0}</strong>
                </span>
              </div>
              <Link
                href="/analytics"
                className="font-medium text-[var(--accent-primary)] hover:underline"
              >
                Full Analytics Breakdown →
              </Link>
            </div>
          </>
        )}

        {/* Rule Engine & RAG Independent Controls */}
        {firstProject?.settings && (
          <div className="space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="text-[var(--text-secondary)]">
                Latest Project Controls:{" "}
                <strong className="text-[var(--text-primary)]">
                  {firstProject.name}
                </strong>
              </span>
              <Link
                href={`/projects/${firstProject.id}`}
                className="font-medium text-[var(--accent-primary)] hover:underline"
              >
                Open Workspace →
              </Link>
            </div>
            <EngineControlsPanel
              projectId={firstProject.id}
              settings={firstProject.settings}
              onUpdated={handleSettingsUpdated}
              compact
            />
          </div>
        )}

        {/* Trend Chart & Recent Projects Table */}
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-sm font-semibold">
                Compliance Evaluation Trends
              </h2>
              <Link
                href="/analytics"
                className="text-xs text-[var(--accent-primary)] hover:underline"
              >
                Details
              </Link>
            </div>
            {!data?.compliance_trends?.length ? (
              <EmptyState
                title="No Trend Data Yet"
                description="Run a compliance evaluation on any project to visualize PASS/FAIL/NEEDS REVIEW history."
                action={
                  <Link href="/compliance">
                    <Button size="sm" variant="secondary">
                      Go to Compliance Audit
                    </Button>
                  </Link>
                }
              />
            ) : (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.compliance_trends}>
                    <CartesianGrid
                      strokeDasharray="3 3"
                      stroke="rgba(119, 119, 119, 0.16)"
                    />
                    <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 10 }} />
                    <Tooltip />
                    <Bar dataKey="passed" name="PASS" fill="#F2F2F2" radius={[3, 3, 0, 0]} />
                    <Bar dataKey="failed" name="FAIL" fill="#FFFFFF" radius={[3, 3, 0, 0]} />
                    <Bar
                      dataKey="needs_review"
                      name="NEEDS REVIEW"
                      fill="#BDBDBD"
                      radius={[3, 3, 0, 0]}
                    />
                    <Bar
                      dataKey="not_detected"
                      name="NOT DETECTED"
                      fill="#777777"
                      radius={[3, 3, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </Card>

          <Card className="lg:col-span-6">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-sm font-semibold">Recent Projects</h2>
              <Link
                href="/projects"
                className="text-xs text-[var(--accent-primary)] hover:underline"
              >
                View All →
              </Link>
            </div>
            {!data?.recent_projects?.length ? (
              <EmptyState
                icon={<FolderKanban className="h-5 w-5" />}
                title="No Projects Created"
                description="Create a project or launch the Guided Sample Demo to audit CAD drawings."
                action={
                  <Button size="sm" onClick={() => setCreateOpen(true)}>
                    <Plus className="h-3.5 w-3.5" />
                    New Project
                  </Button>
                }
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[var(--border-subtle)] text-[var(--text-muted)]">
                      <th className="py-2 pr-3 font-medium">Project</th>
                      <th className="py-2 pr-3 font-medium">Jurisdiction</th>
                      <th className="py-2 pr-3 font-medium">Drawings</th>
                      <th className="py-2 pr-3 font-medium">Engines</th>
                      <th className="py-2 text-right font-medium">Open</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.recent_projects.map((p) => (
                      <tr
                        key={p.id}
                        className="border-b border-[var(--border-subtle)]/50 hover:bg-[var(--bg-panel)]/50"
                      >
                        <td className="py-2.5 pr-3 font-semibold">
                          <Link
                            href={`/projects/${p.id}`}
                            onClick={() => setActiveProjectId(p.id)}
                            className="hover:text-[var(--accent-primary)]"
                          >
                            {p.name}
                          </Link>
                        </td>
                        <td className="py-2.5 pr-3">
                          <Badge variant="info">{p.jurisdiction}</Badge>
                        </td>
                        <td className="py-2.5 pr-3 tabular-nums">
                          {p.drawings_count}
                        </td>
                        <td className="py-2.5 pr-3 text-[11px] text-[var(--text-secondary)]">
                          Rule:{p.settings?.rule_engine_enabled ? "ON" : "OFF"} •
                          RAG:{p.settings?.rag_enabled ? "ON" : "OFF"}
                        </td>
                        <td className="py-2.5 text-right">
                          <Link
                            href={`/projects/${p.id}`}
                            onClick={() => setActiveProjectId(p.id)}
                            className="inline-flex items-center gap-1 text-[var(--accent-primary)] hover:underline"
                          >
                            Workspace <ArrowRight className="h-3 w-3" />
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>

        {/* Analysis History & Recent Activity Timeline */}
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-7">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-sm font-semibold">Recent Analysis Runs</h2>
              <Link
                href="/reports"
                className="text-xs text-[var(--accent-primary)] hover:underline"
              >
                Export Reports →
              </Link>
            </div>
            {!data?.analysis_history?.length ? (
              <p className="text-xs text-[var(--text-secondary)]">
                No compliance runs executed yet.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[var(--border-subtle)] text-[var(--text-muted)]">
                      <th className="py-2 pr-3 font-medium">Project</th>
                      <th className="py-2 pr-3 font-medium">PASS</th>
                      <th className="py-2 pr-3 font-medium">FAIL</th>
                      <th className="py-2 pr-3 font-medium">Unknown</th>
                      <th className="py-2 font-medium">Timestamp</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.analysis_history.map((run) => (
                      <tr
                        key={run.run_id}
                        className="border-b border-[var(--border-subtle)]/50"
                      >
                        <td className="py-2 pr-3 font-medium">
                          <Link
                            href={`/projects/${run.project_id}`}
                            className="hover:text-[var(--accent-primary)]"
                          >
                            {run.project_name}
                          </Link>
                        </td>
                        <td className="py-2 pr-3 font-semibold text-[var(--status-pass)]">
                          {run.passed}
                        </td>
                        <td className="py-2 pr-3 font-semibold text-[var(--status-fail)]">
                          {run.failed}
                        </td>
                        <td className="py-2 pr-3 text-[var(--text-secondary)]">
                          {run.not_detected + run.needs_review}
                        </td>
                        <td className="py-2 text-[var(--text-secondary)]">
                          {new Date(run.executed_at).toLocaleString()}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <Card className="lg:col-span-5">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-sm font-semibold">Activity Timeline</h2>
              <Link
                href="/activity"
                className="text-xs text-[var(--accent-primary)] hover:underline"
              >
                Full Log →
              </Link>
            </div>
            {!data?.recent_activity?.length ? (
              <p className="text-xs text-[var(--text-secondary)]">
                No recent audit activity recorded.
              </p>
            ) : (
              <div className="space-y-3">
                {data.recent_activity.slice(0, 6).map((act) => (
                  <div key={act.id} className="flex items-start gap-2.5 text-xs">
                    <Clock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--accent-primary)]" />
                    <div className="min-w-0 flex-1">
                      <div className="font-medium text-[var(--text-primary)]">
                        {act.description}
                      </div>
                      <div className="text-[11px] text-[var(--text-muted)]">
                        {act.action_type} •{" "}
                        {new Date(act.created_at).toLocaleString()}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>

        {/* Create Project Modal */}
        <Modal
          open={createOpen}
          onClose={() => setCreateOpen(false)}
          title="Create Compliance Audit Project"
        >
          <ProjectCreateForm
            onCancel={() => setCreateOpen(false)}
            onCreated={async (created) => {
              setActiveProjectId(created.id);
              pushToast({ title: "Project created", description: created.name, variant: "success" });
              setCreateOpen(false);
              await queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
              await queryClient.invalidateQueries({ queryKey: ["projects-nav"] });
              router.push(`/projects/${created.id}`);
            }}
          />
        </Modal>
      </div>
    </AppShell>
  );
}
