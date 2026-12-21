"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Wrench, Check, X, Undo2, RefreshCw, Sparkles, ArrowRight, ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ProjectRequiredGate } from "@/components/ProjectRequiredGate";
import {
  Badge,
  Button,
  Callout,
  EmptyState,
  PageHeader,
  SegmentedControl,
  Skeleton,
  cn,
} from "@/components/ui/primitives";
import { useActiveProject } from "@/hooks/useActiveProject";
import { apiFetch } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { useAppStore } from "@/stores/useAppStore";
import type { CorrectionProposal } from "@/types";

type Filter = "ALL" | "PROPOSED" | "ACCEPTED" | "REJECTED";

const STATUS_LABEL: Record<CorrectionProposal["status"], string> = {
  PROPOSED: "Awaiting decision",
  ACCEPTED: "Accepted",
  REJECTED: "Rejected",
};

export default function CorrectionsPage() {
  const queryClient = useQueryClient();
  const { activeProject, projectId, projectsLoading } = useActiveProject();
  const pushToast = useAppStore((s) => s.pushToast);
  const [filter, setFilter] = useState<Filter>("ALL");
  const [busy, setBusy] = useState<string | null>(null);

  const { data: proposals, refetch, isLoading } = useQuery({
    queryKey: ["corrections", projectId],
    queryFn: () => apiFetch<CorrectionProposal[]>(`/api/corrections/project/${projectId}`),
    enabled: Boolean(projectId),
  });

  const run = async (key: string, fn: () => Promise<void>) => {
    setBusy(key);
    try {
      await fn();
    } finally {
      setBusy(null);
    }
  };

  const handleGenerate = () =>
    run("generate", async () => {
      try {
        await apiFetch(`/api/corrections/project/${projectId}/generate`, { method: "POST" });
        await refetch();
        pushToast({ title: "Correction proposals generated", variant: "success" });
      } catch (err) {
        pushToast({ title: "Failed generating corrections", description: err instanceof Error ? err.message : "Error", variant: "error" });
      }
    });

  const handleDecide = (proposalId: string, decision: "ACCEPTED" | "REJECTED") =>
    run(proposalId, async () => {
      try {
        await apiFetch(`/api/corrections/${proposalId}/decide`, { method: "POST", body: JSON.stringify({ decision }) });
        await refetch();
        pushToast({ title: decision === "ACCEPTED" ? "Suggestion accepted" : "Suggestion rejected", variant: "info" });
      } catch (err) {
        pushToast({ title: "Decision failed", description: err instanceof Error ? err.message : "Error", variant: "error" });
      }
    });

  const handleUndo = () =>
    run("undo", async () => {
      try {
        await apiFetch(`/api/corrections/project/${projectId}/undo`, { method: "POST" });
        await refetch();
        pushToast({ title: "Reverted last correction decision", variant: "info" });
      } catch (err) {
        pushToast({ title: "Nothing to undo", description: err instanceof Error ? err.message : "Error", variant: "error" });
      }
    });

  const handleRecheck = () =>
    run("recheck", async () => {
      try {
        const res = await apiFetch<{ status: string; note?: string }>(`/api/corrections/project/${projectId}/recheck`, { method: "POST" });
        await queryClient.invalidateQueries({ queryKey: ["compliance-runs", projectId] });
        pushToast({ title: "Proposed Compliance Rechecked", description: res.note || res.status, variant: "success" });
      } catch (err) {
        pushToast({ title: "Recheck failed", description: err instanceof Error ? err.message : "Error", variant: "error" });
      }
    });

  const list = (proposals ?? []).filter((p) => filter === "ALL" || p.status === filter);
  const count = (s: Filter) => (s === "ALL" ? proposals?.length ?? 0 : proposals?.filter((p) => p.status === s).length ?? 0);

  return (
    <AppShell>
      <div className="flex flex-col gap-8">
        <PageHeader
          title="Corrections"
          icon={<Wrench />}
          subtitle="Suggested changes that would fix failed rules. Decide on each one; your original drawing is never changed."
          badge={activeProject && <Badge variant="neutral">{activeProject.name}</Badge>}
          actions={
            activeProject && (
              <>
                <Button variant="secondary" onClick={handleUndo} loading={busy === "undo"}>
                  {busy !== "undo" && <Undo2 className="h-4 w-4" />}
                  Undo
                </Button>
                <Button variant="secondary" onClick={handleRecheck} loading={busy === "recheck"}>
                  {busy !== "recheck" && <RefreshCw className="h-4 w-4" />}
                  Recheck
                </Button>
                <Button onClick={handleGenerate} loading={busy === "generate"}>
                  {busy !== "generate" && <Sparkles className="h-4 w-4" />}
                  Generate Proposals
                </Button>
              </>
            )
          }
        />

        <ProjectRequiredGate loading={projectsLoading} project={activeProject}>
          {() => (
            <div className="flex flex-col gap-6">
              <Callout tone="neutral" icon={<ShieldCheck />} title="Non-destructive by design">
                Proposals live on a separate revision layer. Original drawing files are never overwritten, and every change needs a
                professional engineer&apos;s sign-off.
              </Callout>

              {isLoading ? (
                <div className="grid gap-5 @4xl:grid-cols-2">
                  {Array.from({ length: 2 }).map((_, i) => <Skeleton key={i} className="h-56 rounded-[var(--radius-card)]" />)}
                </div>
              ) : !proposals?.length ? (
                <EmptyState
                  icon={<Wrench />}
                  title="No correction proposals yet"
                  description="Run the compliance audit, then generate proposals for the rules that failed."
                  action={
                    <Button size="sm" onClick={handleGenerate} loading={busy === "generate"}>
                      Generate Proposals
                    </Button>
                  }
                />
              ) : (
                <>
                  <SegmentedControl
                    ariaLabel="Filter proposals"
                    value={filter}
                    onChange={setFilter}
                    options={(["ALL", "PROPOSED", "ACCEPTED", "REJECTED"] as Filter[]).map((f) => ({
                      value: f,
                      label: (
                        <>
                          {f === "ALL" ? "All" : STATUS_LABEL[f]}
                          <span className="tabular-nums text-[var(--text-muted)]">{count(f)}</span>
                        </>
                      ),
                    }))}
                  />

                  <div className="grid gap-5 @4xl:grid-cols-2">
                    {list.map((p) => (
                      <article key={p.id} className="surface-card flex flex-col p-6">
                        <div className="flex items-start justify-between gap-3">
                          <h3 className="text-[16px] font-semibold leading-6 tracking-[-0.018em]">{p.title}</h3>
                          <Badge variant={p.status === "ACCEPTED" ? "pass" : p.status === "REJECTED" ? "fail" : "review"}>
                            {STATUS_LABEL[p.status]}
                          </Badge>
                        </div>
                        <p className="mt-2 text-[13.5px] leading-6 text-[var(--text-secondary)]">{p.rationale}</p>

                        {/* Before → after */}
                        <div className="mt-5 grid grid-cols-[1fr_auto_1fr] items-stretch gap-2">
                          <div className="rounded-[12px] bg-[var(--status-fail-bg)] px-4 py-3">
                            <p className="text-[11.5px] font-medium text-[var(--status-fail)]">Current</p>
                            <p className="mt-0.5 text-[18px] font-semibold tabular-nums">
                              {String(p.original_parameters.value ?? "—")}{" "}
                              <span className="text-[13px] font-normal text-[var(--text-secondary)]">{String(p.original_parameters.unit ?? "")}</span>
                            </p>
                          </div>
                          <span className="flex items-center text-[var(--text-muted)]">
                            <ArrowRight className="h-4 w-4" />
                          </span>
                          <div className="rounded-[12px] bg-[var(--status-pass-bg)] px-4 py-3">
                            <p className="text-[11.5px] font-medium text-[var(--status-pass)]">Suggested</p>
                            <p className="mt-0.5 text-[18px] font-semibold tabular-nums">
                              {String(p.proposed_parameters.value ?? "—")}{" "}
                              <span className="text-[13px] font-normal text-[var(--text-secondary)]">{String(p.proposed_parameters.unit ?? "")}</span>
                            </p>
                          </div>
                        </div>

                        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-[var(--border-subtle)] pt-4">
                          <p className="text-xs text-[var(--text-muted)]">
                            {p.requires_professional_approval ? "Needs engineer sign-off · " : ""}
                            {formatDateTime(p.created_at)}
                          </p>
                          <div className="flex gap-2">
                            <Button
                              size="sm"
                              variant={p.status === "REJECTED" ? "danger" : "ghost"}
                              disabled={busy === p.id}
                              onClick={() => handleDecide(p.id, "REJECTED")}
                            >
                              <X className="h-3.5 w-3.5" />
                              Reject
                            </Button>
                            <Button
                              size="sm"
                              variant={p.status === "ACCEPTED" ? "primary" : "secondary"}
                              disabled={busy === p.id}
                              onClick={() => handleDecide(p.id, "ACCEPTED")}
                              className={cn(p.status === "ACCEPTED" && "bg-[var(--status-pass)] hover:bg-[var(--status-pass)]")}
                            >
                              <Check className="h-3.5 w-3.5" />
                              Accept
                            </Button>
                          </div>
                        </div>
                      </article>
                    ))}
                  </div>
                </>
              )}
            </div>
          )}
        </ProjectRequiredGate>
      </div>
    </AppShell>
  );
}
