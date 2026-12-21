"use client";

import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import type { ComplianceFinding, Drawing, Project } from "@/types";

export interface WorkflowStepInfo {
  key: string;
  title: string;
  /** What the person should do, in plain words. */
  hint: string;
  /** Short status line shown in the detail card. */
  detail: string;
  done: boolean;
  /** Route that holds this step's feature. */
  href: string;
}

/**
 * The guided audit workflow for the active project, derived from live API data.
 * Query keys match the feature pages, so this shares their cache and refreshes with them.
 */
export function useWorkflow() {
  const { token, activeProjectId } = useAppStore();
  const enabled = Boolean(token && activeProjectId);
  const pid = activeProjectId;

  const project = useQuery({
    queryKey: ["project", pid],
    queryFn: () => apiFetch<Project>(`/api/projects/${pid}`),
    enabled,
  });
  const drawings = useQuery({
    queryKey: ["drawings", pid],
    queryFn: () => apiFetch<Drawing[]>(`/api/drawings/project/${pid}`),
    enabled,
  });
  const runs = useQuery({
    queryKey: ["compliance-runs", pid],
    queryFn: () =>
      apiFetch<Array<{ id: string; executed_at: string; findings: ComplianceFinding[] }>>(
        `/api/compliance/project/${pid}/runs`
      ),
    enabled,
  });
  const corrections = useQuery({
    queryKey: ["corrections", pid],
    queryFn: () => apiFetch<Array<{ id: string; status: string }>>(`/api/corrections/project/${pid}`),
    enabled,
  });
  const reports = useQuery({
    queryKey: ["reports", pid],
    queryFn: () => apiFetch<Array<{ id: string }>>(`/api/reports/project/${pid}`),
    enabled,
  });

  const p = project.data;
  if (!p) return { project: null, steps: [] as WorkflowStepInfo[], loading: project.isLoading };

  const dCount = drawings.data?.length ?? p.drawings_count ?? 0;
  const objects = (drawings.data ?? []).reduce((s, d) => s + (d.objects_count || 0), 0);
  const latest = runs.data?.[0];
  const reviewed = latest ? latest.findings.filter((f) => f.review_status !== "PENDING_REVIEW").length : 0;
  const corrList = corrections.data ?? [];
  const corrDone = corrList.filter((c) => c.status !== "PROPOSED").length;
  const repCount = reports.data?.length ?? 0;

  const steps: WorkflowStepInfo[] = [
    {
      key: "project",
      title: "Create project",
      hint: "Give the project a name and say where the building is.",
      detail: `${p.name} · ${[p.city, p.state_name].filter(Boolean).join(", ") || p.jurisdiction}`,
      done: true,
      href: `/projects/${p.id}`,
    },
    {
      key: "upload",
      title: "Upload drawing",
      hint: "Upload your building drawing (DXF works best; PDF, PNG, JPG, SVG and IFC are also read). We will read its measurements and find the building elements.",
      detail: dCount ? `${dCount} drawing${dCount === 1 ? "" : "s"} uploaded` : "No drawing uploaded yet",
      done: dCount > 0,
      href: "/drawings",
    },
    {
      key: "extract",
      title: "Check measurements",
      hint: "Look at what we found in the drawing: rooms, walls, setbacks and sizes. Correct anything that looks wrong before running the check.",
      detail: objects ? `${objects} building elements recognised` : "Nothing recognised yet",
      done: dCount > 0 && objects > 0,
      href: "/viewer-2d",
    },
    {
      key: "rules",
      title: "Confirm location rules",
      hint: "Make sure the State, city and local authority are right. This decides which building rules apply.",
      detail: p.state_code ? `Rule set ${p.jurisdiction}` : "Location not set",
      done: Boolean(p.state_code),
      href: "/regulations",
    },
    {
      key: "audit",
      title: "Run compliance check",
      hint: "Run the rule check. Every rule gets its own result: pass, fail, not detected, needs review or not applicable.",
      detail: latest ? `${runs.data?.length} run${runs.data?.length === 1 ? "" : "s"} · ${latest.findings.length} rules checked` : "Not run yet",
      done: (runs.data?.length ?? 0) > 0,
      href: "/compliance",
    },
    {
      key: "findings",
      title: "Understand findings",
      hint: "Read each result. For anything that failed or needs review, see what was measured, what the rule asks for, and mark it reviewed.",
      detail: latest ? `${reviewed} of ${latest.findings.length} findings reviewed` : "Waiting for an audit",
      done: Boolean(latest && reviewed > 0),
      href: "/compliance",
    },
    {
      key: "corrections",
      title: "Review corrections",
      hint: "We suggest changes that would fix failed rules. Accept or reject each one. Your original drawing is never changed.",
      detail: corrList.length ? `${corrDone} of ${corrList.length} suggestions decided` : "No suggestions yet",
      done: corrDone > 0,
      href: "/corrections",
    },
    {
      key: "report",
      title: "Download report",
      hint: "Create a PDF, Word or Excel report. It is preliminary decision support, not official approval.",
      detail: repCount ? `${repCount} report${repCount === 1 ? "" : "s"} generated` : "No report yet",
      done: repCount > 0,
      href: "/reports",
    },
  ];

  return { project: p, steps, loading: false };
}
