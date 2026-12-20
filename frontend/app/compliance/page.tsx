"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Play, Eye, ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EngineControlsPanel } from "@/components/EngineControlsPanel";
import { ProjectRequiredGate } from "@/components/ProjectRequiredGate";
import {
  Badge, StatusBadge,
  Button,
  Card,
  EmptyState,
  PageHeader,
  Select,
} from "@/components/ui/primitives";
import { useActiveProject } from "@/hooks/useActiveProject";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import { DecisionTrace, type TraceEntry } from "@/components/DecisionTrace";
import type { ComplianceFinding, Project, ProjectSettings } from "@/types";

export default function CompliancePage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { activeProject, projectId, projectsLoading } = useActiveProject();
  const { setHighlight, pushToast } = useAppStore();

  const [severityFilter, setSeverityFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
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
    pushToast({ title: `Finding marked ${decision}`, variant: "info" });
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
  const filteredFindings = (latestRun?.findings || []).filter((f) => {
    if (severityFilter && f.severity !== severityFilter) return false;
    if (statusFilter && f.status !== statusFilter) return false;
    return true;
  });

  return (
    <AppShell>
      <div className="space-y-5">
        <PageHeader
          title="Compliance Audit"
          subtitle="Deterministic building-code rules and RERA Act, 2016 statutory checks with traceable source evidence"
          badge={
            activeProject && (
              <Badge variant="info">{activeProject.jurisdiction}</Badge>
            )
          }
          actions={
            activeProject && (
              <Button onClick={handleRun} disabled={running}>
                <Play className="h-4 w-4" />
                {running ? "Evaluating..." : "Run Compliance Audit"}
              </Button>
            )
          }
        />

        <ProjectRequiredGate loading={projectsLoading} project={activeProject}>
          {(project) => (
            <div className="space-y-5">
              {project.settings && (
                <EngineControlsPanel
                  projectId={project.id}
                  settings={project.settings}
                  onUpdated={handleSettingsUpdated}
                  compact
                />
              )}

              {disabledBanner && (
                <Card className="border-[var(--status-review)]/40 bg-[var(--status-review)]/10 text-xs text-[var(--status-review)]">
                  {disabledBanner} Existing audit history remains preserved
                  below.
                </Card>
              )}

              {!latestRun ? (
                <EmptyState
                  icon={<ShieldCheck className="h-5 w-5" />}
                  title="No Compliance Audit Run Yet"
                  description="Click Run Compliance Audit above to evaluate extracted CAD/BIM measurements against verified rules."
                />
              ) : (
                <Card className="space-y-5">
                  <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-subtle)] pb-4">
                    <div className="flex flex-wrap gap-2">
                      <Badge variant="pass">
                        PASS: {latestRun.passed_count}
                      </Badge>
                      <Badge variant="fail">
                        FAIL: {latestRun.failed_count}
                      </Badge>
                      <Badge variant="unknown">
                        NOT DETECTED: {latestRun.not_detected_count}
                      </Badge>
                      <Badge variant="review">
                        NEEDS REVIEW: {latestRun.needs_review_count}
                      </Badge>
                    </div>

                    <div className="flex flex-wrap gap-2">
                      <Select
                        value={severityFilter}
                        onChange={(e) => setSeverityFilter(e.target.value)}
                        className="py-1 text-xs"
                      >
                        <option value="">All Severities</option>
                        <option value="Critical">Critical</option>
                        <option value="High">High</option>
                        <option value="Medium">Medium</option>
                      </Select>
                      <Select
                        value={statusFilter}
                        onChange={(e) => setStatusFilter(e.target.value)}
                        className="py-1 text-xs"
                      >
                        <option value="">All Statuses</option>
                        <option value="PASS">PASS</option>
                        <option value="FAIL">FAIL</option>
                        <option value="NOT DETECTED">NOT DETECTED</option>
                        <option value="NEEDS REVIEW">NEEDS REVIEW</option>
                      </Select>
                    </div>
                  </div>

                  {[
                    {
                      title:
                        "Physical Building-Code & Development-Control Checks",
                      items: filteredFindings.filter(
                        (f) => !f.is_statutory_rera
                      ),
                    },
                    {
                      title: "RERA Act, 2016 Statutory Obligations",
                      items: filteredFindings.filter(
                        (f) => f.is_statutory_rera
                      ),
                    },
                  ].map(
                    (group) =>
                      group.items.length > 0 && (
                        <div key={group.title} className="space-y-3">
                          <h2 className="text-xs font-bold uppercase tracking-wider text-[var(--accent-primary)]">
                            {group.title} ({group.items.length})
                          </h2>
                          {group.items.map((f) => (
                            <div
                              key={f.id}
                              className="surface-panel p-4 text-xs space-y-2"
                            >
                              <div className="flex flex-wrap items-start justify-between gap-2">
                                <div>
                                  <div className="flex flex-wrap items-center gap-2">
                                    <span className="font-bold">
                                      {f.rule_code}
                                    </span>
                                    <span className="text-[10px] text-[var(--text-muted)]">
                                      v{f.rule_version || "1.0"}
                                    </span>
                                    <span className="font-semibold">
                                      {f.rule_name}
                                    </span>
                                    <StatusBadge status={f.status} />
                                    <Badge
                                      variant={
                                        f.severity === "Critical"
                                          ? "critical"
                                          : "neutral"
                                      }
                                    >
                                      {f.severity}
                                    </Badge>
                                  </div>
                                  <p className="mt-1.5 text-sm text-[var(--text-primary)]">{f.plain_explanation || f.description}</p>
                                  {f.plain_explanation && (<p className="mt-1 text-[var(--text-muted)]">{f.description}</p>)}
                                  <p className="mt-1 text-[var(--text-muted)]">
                                    Source: {f.source_document || "rule metadata"} {f.clause_ref || ""} · rule {f.rule_verification_status === "VERIFIED" ? "verified against official source" : "not yet verified against the official source"}
                                  </p>
                                  <DecisionTrace trace={(f.decision_trace || []) as unknown as TraceEntry[]} />
                                </div>

                                <div className="flex flex-wrap gap-1.5">
                                  {f.affected_object_id && (
                                    <Button
                                      size="sm"
                                      variant="outline"
                                      onClick={() => {
                                        setHighlight(
                                          f.affected_object_id || null,
                                          f.category
                                        );
                                        router.push("/viewer-2d");
                                      }}
                                    >
                                      <Eye className="h-3.5 w-3.5" />
                                      Inspect in 2D
                                    </Button>
                                  )}
                                  <Button
                                    size="sm"
                                    variant="ghost"
                                    onClick={() =>
                                      handleReview(f.id, "APPROVED")
                                    }
                                  >
                                    Approve ({f.review_status})
                                  </Button>
                                  <Button
                                    size="sm"
                                    variant="ghost"
                                    onClick={() =>
                                      handleReview(f.id, "FLAGGED")
                                    }
                                  >
                                    Flag
                                  </Button>
                                </div>
                              </div>

                              {f.evidence_items?.length > 0 && (
                                <div className="flex flex-wrap gap-3 text-[11px] text-[var(--accent-primary)]">
                                  {f.evidence_items.map((ev) => (
                                    <span key={ev.id}>
                                      • {ev.source_document} (
                                      {ev.clause_ref || "-"}{" "}
                                      {ev.page_number
                                        ? `p.${ev.page_number}`
                                        : ""}
                                      )
                                    </span>
                                  ))}
                                </div>
                              )}
                            </div>
                          ))}
                        </div>
                      )
                  )}
                </Card>
              )}
            </div>
          )}
        </ProjectRequiredGate>
      </div>
    </AppShell>
  );
}
