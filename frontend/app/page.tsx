"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Plus,
  FolderKanban,
  FileCode2,
  ShieldCheck,
  UploadCloud,
  ArrowUpRight,
  CheckCircle2,
  AlertOctagon,
  Activity,
  ChevronRight,
  MapPin,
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
import {
  Badge,
  Button,
  Card,
  CardHeader,
  EmptyState,
  Modal,
  ProportionBar,
  SectionTitle,
  Skeleton,
  StatDisplay,
  StatusBadge,
  Callout,
  buttonClasses,
  STATUS_META,
  cn,
} from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { formatDateTime, formatShortDate, humanize, pct, timeAgo } from "@/lib/format";
import { useAppStore } from "@/stores/useAppStore";
import { useChartColors } from "@/hooks/useChartColors";
import { ProjectCreateForm } from "@/components/ProjectCreateForm";
import type { ComplianceFinding, Project } from "@/types";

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

interface RunSummary {
  id: string;
  executed_at: string;
  findings: ComplianceFinding[];
}

const SEVERITY_ORDER: Record<string, number> = { Critical: 0, High: 1, Medium: 2, Low: 3, Informational: 4 };

export default function DashboardPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { _hasHydrated, token, user, activeProjectId, setActiveProjectId, pushToast } = useAppStore();
  const [createOpen, setCreateOpen] = useState(false);
  const cc = useChartColors();

  useEffect(() => {
    if (_hasHydrated && !token) router.push("/login");
  }, [_hasHydrated, token, router]);

  const { data, isLoading, error } = useQuery({
    queryKey: ["dashboard-summary"],
    queryFn: () => apiFetch<DashboardSummary>("/api/projects/dashboard/summary"),
    enabled: Boolean(token),
  });

  const focusProject =
    data?.recent_projects?.find((p) => p.id === activeProjectId) ?? data?.recent_projects?.[0];

  const { data: focusRuns, isLoading: runsLoading } = useQuery({
    queryKey: ["compliance-runs", focusProject?.id],
    queryFn: () => apiFetch<RunSummary[]>(`/api/compliance/project/${focusProject!.id}/runs`),
    enabled: Boolean(token && focusProject?.id),
  });

  if (!token) return null;

  const total = data?.total_compliance_checks ?? 0;
  const passed = data?.passed_checks ?? 0;
  const failed = data?.failed_checks ?? 0;
  const review = data?.needs_review_checks ?? 0;
  const notDetected = data?.not_detected_checks ?? 0;

  const outcome = [
    { key: "PASS" as const, label: "Passed", value: passed },
    { key: "FAIL" as const, label: "Failed", value: failed },
    { key: "NEEDS REVIEW" as const, label: "Needs review", value: review },
    { key: "NOT DETECTED" as const, label: "Not detected", value: notDetected },
  ];

  const latestFindings = focusRuns?.[0]?.findings ?? [];
  const attention = latestFindings
    .filter((f) => f.status === "FAIL" || f.status === "NEEDS REVIEW")
    .sort((a, b) =>
      a.status !== b.status
        ? a.status === "FAIL" ? -1 : 1
        : (SEVERITY_ORDER[a.severity] ?? 9) - (SEVERITY_ORDER[b.severity] ?? 9)
    )
    .slice(0, 5);

  const trends = (data?.compliance_trends ?? []).map((t) => ({
    ...t,
    label: (() => {
      const [d, time] = t.date.split(" ");
      return `${formatShortDate(d, d)}${time ? `, ${time}` : ""}`;
    })(),
  }));

  return (
    <AppShell>
      <div className="flex flex-col gap-8">
        {/* Welcome */}
        <header className="flex flex-col gap-5 @4xl:flex-row @4xl:items-end @4xl:justify-between">
          <div className="min-w-0">
            <p className="text-[13px] font-medium text-[var(--text-muted)]" suppressHydrationWarning>
              {new Intl.DateTimeFormat("en-IN", { weekday: "long", day: "numeric", month: "long" }).format(new Date())}
            </p>
            <h1 className="mt-1 text-[28px] font-semibold tracking-[-0.025em] sm:text-[32px]">
              Welcome back, {user?.full_name?.split(" ")[0] || "Engineer"}
            </h1>
            <p className="mt-2 max-w-2xl text-[15px] leading-6 text-[var(--text-secondary)]">
              Upload a building drawing, check it against the building rules for its location, and get a clear,
              traceable report.
            </p>
          </div>

          <div className="flex shrink-0 flex-wrap gap-2">
            <Link href="/drawings" className={buttonClasses("secondary")}>
              <UploadCloud className="h-4 w-4" />
              Upload Drawing
            </Link>
            <Button onClick={() => setCreateOpen(true)} data-testid="new-project-btn">
              <Plus className="h-4 w-4" />
              New Project
            </Button>
          </div>
        </header>

        {/* KPIs */}
        {isLoading ? (
          <div className="grid grid-cols-1 gap-5 @xl:grid-cols-2 @5xl:grid-cols-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <Skeleton key={i} className="h-[150px] rounded-[var(--radius-card)]" />
            ))}
          </div>
        ) : error ? (
          <Callout tone="error" title="Could not load dashboard metrics">
            Check that the API server is running and reachable, then refresh the page.
          </Callout>
        ) : (
          <div className="grid grid-cols-1 gap-5 @xl:grid-cols-2 @5xl:grid-cols-4">
            <StatDisplay
              label="Active Projects"
              value={data?.total_projects ?? 0}
              hint={`${data?.total_uploaded_drawings ?? 0} drawings uploaded`}
              icon={<FolderKanban />}
              tone="accent"
            />
            <StatDisplay
              label="Compliance Checks"
              value={total}
              hint={`${passed} passed · ${failed} failed`}
              icon={<ShieldCheck />}
              tone="accent"
            />
            <StatDisplay
              label="Passed Rules"
              value={passed}
              hint={total ? `${pct(passed, total)} of all checks met the rule` : "Verified deterministic rules"}
              icon={<CheckCircle2 />}
              tone="success"
            />
            <StatDisplay
              label="Critical Findings"
              value={data?.critical_findings ?? 0}
              hint={`${review} need review · ${notDetected} not detected`}
              icon={<AlertOctagon />}
              tone={(data?.critical_findings ?? 0) > 0 ? "error" : "default"}
            />
          </div>
        )}

        {/* Performance + attention */}
        <div className="grid gap-6 @5xl:grid-cols-12">
          <Card className="@5xl:col-span-8">
            <CardHeader
              title="Compliance performance"
              description="Outcome of every rule check across your projects"
              actions={
                <Link href="/analytics" className={buttonClasses("ghost", "sm")}>
                  Analytics
                  <ArrowUpRight className="h-3.5 w-3.5" />
                </Link>
              }
            />

            {total === 0 && !isLoading ? (
              <EmptyState
                icon={<Activity />}
                title="No audits yet"
                description="Run a compliance audit on any project to see how its rules pass, fail or need review."
                action={
                  <Link href="/compliance" className={buttonClasses("secondary", "sm")}>
                    Go to Compliance Audit
                  </Link>
                }
              />
            ) : (
              <>
                <ProportionBar
                  className="h-2.5"
                  segments={outcome.map((o) => ({ value: o.value, color: STATUS_META[o.key].color, label: o.label }))}
                />
                <dl className="mt-5 grid grid-cols-2 gap-x-6 gap-y-4 @xl:grid-cols-4">
                  {outcome.map((o) => {
                    const Icon = STATUS_META[o.key].Icon;
                    return (
                      <div key={o.key} className="min-w-0">
                        <dt className="flex items-center gap-1.5 text-[13px] text-[var(--text-secondary)]">
                          <Icon className="h-3.5 w-3.5" style={{ color: STATUS_META[o.key].color }} aria-hidden />
                          {o.label}
                        </dt>
                        <dd className="mt-1 flex items-baseline gap-2">
                          <span className="text-xl font-semibold tabular-nums">{o.value}</span>
                          <span className="text-xs tabular-nums text-[var(--text-muted)]">{pct(o.value, total)}</span>
                        </dd>
                      </div>
                    );
                  })}
                </dl>

                {trends.length > 0 && (
                  <div className="mt-7 border-t border-[var(--border-subtle)] pt-5">
                    <div className="mb-3 flex items-center justify-between">
                      <h3 className="text-[13px] font-medium text-[var(--text-secondary)]">Results by audit date</h3>
                    </div>
                    <div className="h-56 w-full">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={trends} barCategoryGap="28%" maxBarSize={56} margin={{ top: 4, right: 4, left: -18, bottom: 0 }}>
                          <CartesianGrid vertical={false} stroke={cc.grid} />
                          <XAxis dataKey="label" tickLine={false} axisLine={false} tickMargin={8} />
                          <YAxis tickLine={false} axisLine={false} allowDecimals={false} width={44} />
                          <Tooltip cursor={{ fill: cc.panel, opacity: 0.6 }} />
                          <Bar dataKey="passed" name="Passed" stackId="s" fill={cc.pass} />
                          <Bar dataKey="failed" name="Failed" stackId="s" fill={cc.fail} />
                          <Bar dataKey="needs_review" name="Needs review" stackId="s" fill={cc.review} />
                          <Bar dataKey="not_detected" name="Not detected" stackId="s" fill={cc.muted} radius={[4, 4, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                )}
              </>
            )}
          </Card>

          <Card className="flex flex-col @5xl:col-span-4">
            <CardHeader
              title="Needs attention"
              description={focusProject ? `Latest audit · ${focusProject.name}` : "Findings from your latest audit"}
            />
            {runsLoading ? (
              <div className="space-y-3">
                {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-14" />)}
              </div>
            ) : attention.length === 0 ? (
              <div className="flex flex-1 flex-col items-center justify-center rounded-[var(--radius-panel)] bg-[var(--bg-panel)] px-5 py-10 text-center">
                <CheckCircle2 className="h-6 w-6 text-[var(--status-pass)]" aria-hidden />
                <p className="mt-3 text-sm font-medium">Nothing waiting on you</p>
                <p className="mt-1 text-[13px] text-[var(--text-secondary)]">
                  {latestFindings.length ? "No failed or review findings in the latest audit." : "Run an audit to see findings here."}
                </p>
              </div>
            ) : (
              <ul className="-mx-2 flex flex-col">
                {attention.map((f) => (
                  <li key={f.id}>
                    <Link
                      href="/compliance"
                      onClick={() => focusProject && setActiveProjectId(focusProject.id)}
                      className="flex items-start gap-3 rounded-lg px-2 py-2.5 transition-colors hover:bg-[var(--bg-hover)]"
                    >
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-xs text-[var(--text-muted)]">{f.rule_code}</span>
                          {f.severity === "Critical" && <Badge variant="critical" className="py-0 text-[11px]">Critical</Badge>}
                        </div>
                        <p className="mt-0.5 truncate text-[13.5px] font-medium">{f.rule_name}</p>
                      </div>
                      <StatusBadge status={f.status} className="mt-0.5" />
                    </Link>
                  </li>
                ))}
              </ul>
            )}
            {focusProject && (
              <Link
                href="/compliance"
                onClick={() => setActiveProjectId(focusProject.id)}
                className="mt-auto flex items-center justify-between border-t border-[var(--border-subtle)] pt-4 text-[13px] font-medium text-[var(--accent-primary)] hover:underline"
              >
                Open compliance audit
                <ChevronRight className="h-4 w-4" />
              </Link>
            )}
          </Card>
        </div>

        {/* Projects + activity */}
        <div className="grid items-start gap-6 @5xl:grid-cols-12">
          <Card className="@5xl:col-span-7" padding="none">
            <div className="px-6 pt-6">
              <CardHeader
                title="Recent projects"
                description="Your most recently updated workspaces"
                actions={
                  <Link href="/projects" className={buttonClasses("ghost", "sm")}>
                    View all
                    <ArrowUpRight className="h-3.5 w-3.5" />
                  </Link>
                }
                className="mb-3"
              />
            </div>
            {!data?.recent_projects?.length ? (
              <div className="px-6 pb-6">
                <EmptyState
                  icon={<FolderKanban />}
                  title="No projects yet"
                  description="Create a project, then upload a CAD drawing to audit it."
                  action={
                    <Button size="sm" onClick={() => setCreateOpen(true)}>
                      <Plus className="h-3.5 w-3.5" />
                      New Project
                    </Button>
                  }
                />
              </div>
            ) : (
              <ul className="divide-y divide-[var(--border-subtle)] border-t border-[var(--border-subtle)]">
                {data.recent_projects.map((p) => (
                  <li key={p.id}>
                    <Link
                      href={`/projects/${p.id}`}
                      onClick={() => setActiveProjectId(p.id)}
                      className="group flex items-center gap-4 px-6 py-4 transition-colors hover:bg-[var(--bg-hover)]"
                    >
                      <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-panel)] text-sm font-semibold text-[var(--text-secondary)]">
                        {p.name.slice(0, 1).toUpperCase()}
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-medium">{p.name}</p>
                        <p className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-0.5 text-[12.5px] text-[var(--text-muted)]">
                          {p.city && (
                            <span className="inline-flex items-center gap-1">
                              <MapPin className="h-3 w-3" />
                              {p.city}
                            </span>
                          )}
                          <span className="inline-flex items-center gap-1">
                            <FileCode2 className="h-3 w-3" />
                            {p.drawings_count} drawing{p.drawings_count === 1 ? "" : "s"}
                          </span>
                          <span>
                            Rules {p.settings?.rule_engine_enabled ? "on" : "off"} · RAG {p.settings?.rag_enabled ? "on" : "off"}
                          </span>
                        </p>
                      </div>
                      <Badge variant="info" className="hidden sm:inline-flex">{p.jurisdiction}</Badge>
                      <ChevronRight className="h-4 w-4 shrink-0 text-[var(--text-muted)] transition-transform group-hover:translate-x-0.5" />
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card className="@5xl:col-span-5">
            <CardHeader
              title="Recent activity"
              description="Audit trail across all projects"
              actions={
                <Link href="/activity" className={buttonClasses("ghost", "sm")}>
                  Full log
                  <ArrowUpRight className="h-3.5 w-3.5" />
                </Link>
              }
            />
            {!data?.recent_activity?.length ? (
              <p className="text-[13px] text-[var(--text-secondary)]">No recent audit activity recorded.</p>
            ) : (
              <ol className="relative">
                {data.recent_activity.slice(0, 6).map((act, i, arr) => (
                  <li key={act.id} className="relative flex gap-4 pb-5 last:pb-0">
                    {i < arr.length - 1 && (
                      <span className="absolute left-[5px] top-4 bottom-0 w-px bg-[var(--border-subtle)]" aria-hidden />
                    )}
                    <span className="relative mt-1.5 h-[11px] w-[11px] shrink-0 rounded-full border-2 border-[var(--accent-primary)] bg-[var(--bg-surface)]" aria-hidden />
                    <div className="min-w-0 flex-1">
                      <p className="text-[13.5px] leading-5 text-[var(--text-primary)]">{act.description}</p>
                      <p className="mt-1 text-xs text-[var(--text-muted)]">
                        {humanize(act.action_type)} · <time dateTime={act.created_at} title={formatDateTime(act.created_at)}>{timeAgo(act.created_at)}</time>
                      </p>
                    </div>
                  </li>
                ))}
              </ol>
            )}
          </Card>
        </div>

        {/* Analysis history */}
        <section className="flex flex-col gap-4">
          <SectionTitle
            title="Latest analysis history"
            description="Each compliance run, newest first"
            actions={
              <Link href="/reports" className={buttonClasses("secondary", "sm")}>
                Export reports
              </Link>
            }
          />
          <Card padding="none" className="overflow-hidden">
            {!data?.analysis_history?.length ? (
              <p className="px-6 py-8 text-[13px] text-[var(--text-secondary)]">No compliance runs executed yet.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Project</th>
                      <th>Jurisdiction</th>
                      <th className="text-right">Rules</th>
                      <th className="min-w-[200px]">Outcome</th>
                      <th className="text-right">Pass</th>
                      <th className="text-right">Fail</th>
                      <th className="text-right">Unresolved</th>
                      <th className="text-right">Run</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.analysis_history.map((run) => (
                      <tr key={run.run_id}>
                        <td className="font-medium">
                          <Link href={`/projects/${run.project_id}`} className="hover:text-[var(--accent-primary)]">
                            {run.project_name}
                          </Link>
                        </td>
                        <td className="text-[var(--text-secondary)]">{run.jurisdiction}</td>
                        <td className="text-right tabular-nums">{run.total_rules}</td>
                        <td>
                          <ProportionBar
                            segments={[
                              { value: run.passed, color: STATUS_META.PASS.color, label: "Passed" },
                              { value: run.failed, color: STATUS_META.FAIL.color, label: "Failed" },
                              { value: run.needs_review, color: STATUS_META["NEEDS REVIEW"].color, label: "Needs review" },
                              { value: run.not_detected, color: STATUS_META["NOT DETECTED"].color, label: "Not detected" },
                            ]}
                          />
                        </td>
                        <td className="text-right font-medium tabular-nums text-[var(--status-pass)]">{run.passed}</td>
                        <td className={cn("text-right font-medium tabular-nums", run.failed ? "text-[var(--status-fail)]" : "text-[var(--text-muted)]")}>{run.failed}</td>
                        <td className="text-right tabular-nums text-[var(--text-secondary)]">{run.not_detected + run.needs_review}</td>
                        <td className="whitespace-nowrap text-right text-[var(--text-secondary)]">{formatDateTime(run.executed_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </section>

        <Modal
          open={createOpen}
          onClose={() => setCreateOpen(false)}
          title="Create Compliance Audit Project"
          description="Set up a workspace for one building."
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
