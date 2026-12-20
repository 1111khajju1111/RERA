"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Play, ShieldCheck, Search } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EngineControlsPanel } from "@/components/EngineControlsPanel";
import { ProjectRequiredGate } from "@/components/ProjectRequiredGate";
import {
  Badge,
  Button,
  Callout,
  Card,
  EmptyState,
  Input,
  PageHeader,
  ProportionBar,
  SegmentedControl,
  Select,
  STATUS_META,
} from "@/components/ui/primitives";
import { FindingCard } from "@/components/FindingCard";
import { formatDateTime } from "@/lib/format";
import { useActiveProject } from "@/hooks/useActiveProject";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import type { ComplianceFinding, Project, ProjectSettings } from "@/types";

export default function CompliancePage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { activeProject, projectId, projectsLoading } = useActiveProject();
  const { setHighlight, pushToast } = useAppStore();

  const [severityFilter, setSeverityFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [search, setSearch] = useState("");
  const [running, setRunning] = useState(false);
  const [disabledBanner, setDisabledBanner] = useState<string | null>(null);

  const { data: runs, refetch: refetchRuns } = useQuery({
    queryKey: ["compliance-runs", projectId],
    queryFn: () =>
      apiFetch<
        Array<{
          id: string;
          jurisdiction: string;
          rule_engine_enabled: boolean;
          rag_enabled: boolean;
          total_rules: number;
          passed_count: number;
          failed_count: number;
          not_detected_count: number;
          needs_review_count: number;
          executed_at: string;
          findings: ComplianceFinding[];
        }>
      >(`/api/compliance/project/${projectId}/runs`),
    enabled: Boolean(projectId),
  });

  const handleRun = async () => {
    if (!projectId) return;
    setRunning(true);
    setDisabledBanner(null);
    try {
      const res = await apiFetch<{ status: string; message: string }>(
        `/api/compliance/project/${projectId}/run`,
        { method: "POST" }
      );
      void queryClient.invalidateQueries({ queryKey: ["activity", projectId] });
      void queryClient.invalidateQueries({ queryKey: ["project", projectId] });
      if (res.status === "DISABLED") {
        setDisabledBanner(res.message);
        pushToast({
          title: "Rule Engine Disabled",
          description: res.message,
          variant: "info",
        });
      } else {
        pushToast({ title: "Compliance Audit Completed", variant: "success" });
      }
      await refetchRuns();
    } catch (err) {
      pushToast({
        title: "Evaluation Failed",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setRunning(false);
    }
  };

  const handleReview = async (
    findingId: string,
    decision: "APPROVED" | "FLAGGED"
  ) => {
    if (!projectId) return;
    await apiFetch(`/api/compliance/project/${projectId}/review`, {
      method: "POST",
      body: JSON.stringify({ finding_id: findingId, decision }),
    });
    await refetchRuns();
    pushToast({ title: decision === "APPROVED" ? "Finding approved" : "Finding flagged", variant: "info" });
  };

  const handleSettingsUpdated = (next: ProjectSettings) => {
    queryClient.setQueryData<Project[]>(["projects-all"], (old) =>
      old
        ? old.map((p) => (p.id === next.project_id ? { ...p, settings: next } : p))
        : old
    );
    setDisabledBanner(null);
  };

  const latestRun = runs?.[0];
  const q = search.trim().toLowerCase();
  const filteredFindings = (latestRun?.findings || []).filter((f) => {
    if (severityFilter && f.severity !== severityFilter) return false;
    if (statusFilter && f.status !== statusFilter) return false;
    if (q && !`${f.rule_code} ${f.rule_name} ${f.description}`.toLowerCase().includes(q)) return false;
    return true;
  });

  const statusChips: Array<{ key: string; label: string; count: number }> = latestRun
    ? [
        { key: "", label: "All", count: latestRun.findings.length },
        { key: "FAIL", label: "Fail", count: latestRun.failed_count },
        { key: "NEEDS REVIEW", label: "Needs review", count: latestRun.needs_review_count },
        { key: "NOT DETECTED", label: "Not detected", count: latestRun.not_detected_count },
        { key: "PASS", label: "Pass", count: latestRun.passed_count },
      ]
    : [];

  return (
    <AppShell>
      <div className="flex flex-col gap-8">
        <PageHeader
          title="Compliance Audit"
          icon={<ShieldCheck />}
          subtitle="Deterministic building-code rules and RERA Act, 2016 obligations, each with traceable source evidence."
          badge={activeProject && <Badge variant="neutral">{activeProject.jurisdiction}</Badge>}
          actions={
            activeProject && (
              <Button onClick={handleRun} loading={running} data-testid="run-compliance-btn">
                {!running && <Play className="h-4 w-4" />}
                {running ? "Evaluating..." : "Run Compliance Audit"}
              </Button>
            )
          }
        />

        <ProjectRequiredGate loading={projectsLoading} project={activeProject}>
          {(project) => (
            <div className="flex flex-col gap-6">
              {project.settings && (
                <EngineControlsPanel projectId={project.id} settings={project.settings} onUpdated={handleSettingsUpdated} compact />
              )}

              {disabledBanner && (
                <Callout tone="warning" title="Rule engine is off">
                  {disabledBanner} Existing audit history remains preserved below.
                </Callout>
              )}

              {!latestRun ? (
                <EmptyState
                  icon={<ShieldCheck />}
                  title="No compliance audit run yet"
                  description="Run the audit to check the measurements read from your drawing against the rules for this location."
                  action={
                    <Button size="sm" onClick={handleRun} loading={running}>
                      Run Compliance Audit
                    </Button>
                  }
                />
              ) : (
                <>
                  {/* Summary */}
                  <Card>
                    <div className="flex flex-col gap-5 @6xl:flex-row @6xl:items-center @6xl:justify-between">
                      <div>
                        <p className="text-[13px] text-[var(--text-muted)]">
                          Latest run · {formatDateTime(latestRun.executed_at)} · rule set {latestRun.jurisdiction} · RAG {latestRun.rag_enabled ? "on" : "off"}
                        </p>
                        <p className="mt-1 text-[22px] font-semibold tracking-[-0.025em]">
                          {latestRun.passed_count} of {latestRun.total_rules} rules passed
                        </p>
                      </div>
                      <div className="grid grid-cols-2 gap-5 @xl:grid-cols-4 @xl:gap-10">
                        {([
                          ["PASS", latestRun.passed_count],
                          ["FAIL", latestRun.failed_count],
                          ["NEEDS REVIEW", latestRun.needs_review_count],
                          ["NOT DETECTED", latestRun.not_detected_count],
                        ] as const).map(([k, v]) => {
                          const Icon = STATUS_META[k].Icon;
                          return (
                            <div key={k} className="min-w-0">
                              <p className="flex items-center gap-1 text-xs text-[var(--text-secondary)]">
                                <Icon className="h-3.5 w-3.5 shrink-0" style={{ color: STATUS_META[k].color }} aria-hidden />
                                <span className="truncate">{STATUS_META[k].label}</span>
                              </p>
                              <p className="mt-0.5 text-[22px] font-semibold tabular-nums tracking-[-0.02em]">{v}</p>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                    <ProportionBar
                      className="mt-5 h-2"
                      segments={[
                        { value: latestRun.passed_count, color: STATUS_META.PASS.color, label: "Passed" },
                        { value: latestRun.failed_count, color: STATUS_META.FAIL.color, label: "Failed" },
                        { value: latestRun.needs_review_count, color: STATUS_META["NEEDS REVIEW"].color, label: "Needs review" },
                        { value: latestRun.not_detected_count, color: STATUS_META["NOT DETECTED"].color, label: "Not detected" },
                      ]}
                    />
                  </Card>

                  {/* Filters */}
                  <div className="flex flex-col gap-3 @4xl:flex-row @4xl:items-center @4xl:justify-between">
                    <SegmentedControl
                      ariaLabel="Filter by status"
                      value={statusFilter}
                      onChange={setStatusFilter}
                      options={statusChips.map((c) => ({
                        value: c.key,
                        label: (
                          <>
                            {c.label}
                            <span className="tabular-nums text-[var(--text-muted)]">{c.count}</span>
                          </>
                        ),
                      }))}
                    />
                    <div className="flex flex-col gap-2 @xl:flex-row">
                      <div className="relative">
                        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--text-muted)]" />
                        <Input
                          aria-label="Search findings"
                          placeholder="Search rules"
                          value={search}
                          onChange={(e) => setSearch(e.target.value)}
                          className="pl-9 @xl:w-60"
                        />
                      </div>
                      <Select aria-label="Filter by severity" value={severityFilter} onChange={(e) => setSeverityFilter(e.target.value)} className="w-full @xl:w-44">
                        <option value="">All severities</option>
                        <option value="Critical">Critical</option>
                        <option value="High">High</option>
                        <option value="Medium">Medium</option>
                        <option value="Low">Low</option>
                      </Select>
                    </div>
                  </div>

                  {filteredFindings.length === 0 && (
                    <p className="rounded-[var(--radius-card)] bg-[var(--bg-panel)] px-6 py-10 text-center text-[13px] text-[var(--text-secondary)]">
                      No findings match these filters.
                    </p>
                  )}

                  {[
                    {
                      title: "Physical Building-Code & Development-Control Checks",
                      items: filteredFindings.filter((f) => !f.is_statutory_rera),
                    },
                    {
                      title: "RERA Act, 2016 Statutory Obligations",
                      items: filteredFindings.filter((f) => f.is_statutory_rera),
                    },
                  ].map(
                    (group) =>
                      group.items.length > 0 && (
                        <section key={group.title} className="flex flex-col gap-4">
                          <h2 className="flex items-baseline gap-2 text-[19px] font-semibold tracking-[-0.022em]">
                            {group.title}
                            <span className="text-[15px] font-normal tabular-nums text-[var(--text-muted)]">{group.items.length}</span>
                          </h2>
                          {group.items.map((f) => (
                            <FindingCard
                              key={f.id}
                              finding={f}
                              projectId={project.id}
                              onInspect={() => {
                                setHighlight(f.affected_object_id || null, f.category);
                                router.push("/viewer-2d");
                              }}
                              onReview={(d) => handleReview(f.id, d)}
                              onThresholdDone={() => {
                                void refetchRuns();
                                void queryClient.invalidateQueries({ queryKey: ["activity", projectId] });
                              }}
                            />
                          ))}
                        </section>
                      )
                  )}
                </>
              )}
            </div>
          )}
        </ProjectRequiredGate>
      </div>
    </AppShell>
  );
}
