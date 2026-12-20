"use client";

import React, { useEffect } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import {
  UploadCloud,
  Ruler,
  Box,
  ShieldCheck,
  Wrench,
  Bot,
  MapPin,
  FileDown,
  History,
  FileCode2,
  ChevronRight,
  BookOpen,
  Play,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import {
  Badge,
  Card,
  CardHeader,
  CoverageBadge,
  EmptyState,
  KeyValue,
  ProportionBar,
  Skeleton,
  StatDisplay,
  STATUS_META,
  buttonClasses,
} from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { formatDate, formatDateTime, pct, timeAgo } from "@/lib/format";
import { useAppStore } from "@/stores/useAppStore";
import type { ComplianceFinding, Drawing, Project } from "@/types";

interface RunSummary {
  id: string;
  jurisdiction: string;
  total_rules: number;
  passed_count: number;
  failed_count: number;
  not_detected_count: number;
  needs_review_count: number;
  executed_at: string;
  findings: ComplianceFinding[];
}

const AREAS: Array<{ href: string; label: string; text: string; icon: React.ElementType }> = [
  { href: "/drawings", label: "Drawings", text: "Upload plans, map CAD layers and check measurements.", icon: FileCode2 },
  { href: "/viewer-2d", label: "2D Viewer", text: "Inspect the vector plan and recognised elements.", icon: Ruler },
  { href: "/viewer-3d", label: "3D Explorer", text: "Walk through the model built from the plan.", icon: Box },
  { href: "/compliance", label: "Compliance Audit", text: "Run the rules and review every finding.", icon: ShieldCheck },
  { href: "/regulations", label: "Regulations & RAG", text: "See which rules apply to this location.", icon: BookOpen },
  { href: "/corrections", label: "Corrections", text: "Accept or reject suggested fixes.", icon: Wrench },
  { href: "/assistant", label: "AI Assistant", text: "Ask questions about this project's results.", icon: Bot },
  { href: "/gis", label: "GIS Site Intelligence", text: "Site context, hazards and orientation.", icon: MapPin },
  { href: "/reports", label: "Reports", text: "Export PDF, Word or Excel reports.", icon: FileDown },
  { href: "/activity", label: "Activity History", text: "Every action taken on this project.", icon: History },
];

/** Project overview: a summary of one building with links to each feature page. */
export default function ProjectOverviewPage() {
  const params = useParams<{ id: string }>();
  const projectId = params.id;
  const router = useRouter();
  const { _hasHydrated, token, setActiveProjectId } = useAppStore();

  useEffect(() => {
    if (!_hasHydrated) return;
    if (!token) {
      router.push("/login");
      return;
    }
    setActiveProjectId(projectId);
  }, [_hasHydrated, token, projectId, router, setActiveProjectId]);

  const { data: project, isLoading, error } = useQuery({
    queryKey: ["project", projectId],
    queryFn: () => apiFetch<Project>(`/api/projects/${projectId}`),
    enabled: Boolean(token && projectId),
  });

  const { data: drawings } = useQuery({
    queryKey: ["drawings", projectId],
    queryFn: () => apiFetch<Drawing[]>(`/api/drawings/project/${projectId}`),
    enabled: Boolean(token && projectId),
  });

  const { data: runs } = useQuery({
    queryKey: ["compliance-runs", projectId],
    queryFn: () => apiFetch<RunSummary[]>(`/api/compliance/project/${projectId}/runs`),
    enabled: Boolean(token && projectId),
  });

  if (!token) return null;

  const latest = runs?.[0];
  const FailIcon = STATUS_META.FAIL.Icon;
  const ReviewIcon = STATUS_META["NEEDS REVIEW"].Icon;

  return (
    <AppShell>
      {isLoading ? (
        <div className="flex flex-col gap-6">
          <Skeleton className="h-24 rounded-[var(--radius-card)]" />
          <div className="grid gap-5 @xl:grid-cols-2 @5xl:grid-cols-4">
            {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-36 rounded-[var(--radius-card)]" />)}
          </div>
          <Skeleton className="h-72 rounded-[var(--radius-card)]" />
        </div>
      ) : error || !project ? (
        <EmptyState
          icon={<FileCode2 />}
          title="Project not found"
          description="It may have been deleted, or you may not have access to it."
          action={<Link href="/projects" className={buttonClasses("primary", "sm")}>Back to projects</Link>}
        />
      ) : (
        <div className="flex flex-col gap-8">
          {/* Header */}
          <header className="flex flex-col gap-5 @4xl:flex-row @4xl:items-end @4xl:justify-between">
            <div className="min-w-0">
              <Link href="/projects" className="text-[13px] font-medium text-[var(--accent-primary)] hover:underline">
                Projects
              </Link>
              <div className="mt-1.5 flex flex-wrap items-center gap-3">
                <h1 className="text-[28px] font-semibold tracking-[-0.03em] sm:text-[34px]">{project.name}</h1>
                <CoverageBadge status={project.coverage_status} />
              </div>
              <p className="mt-2 flex flex-wrap items-center gap-x-2 text-[15px] text-[var(--text-secondary)]">
                <MapPin className="h-4 w-4 shrink-0" />
                {[project.local_authority, project.city, project.state_name].filter(Boolean).join(", ") || "Location not set"}
                <span className="text-[var(--text-muted)]">·</span>
                {project.building_category}
              </p>
              {project.description && (
                <p className="mt-2 max-w-2xl text-[15px] leading-6 text-[var(--text-secondary)]">{project.description}</p>
              )}
            </div>
            <div className="flex shrink-0 flex-wrap gap-2">
              <Link href="/drawings" className={buttonClasses("secondary")}>
                <UploadCloud className="h-4 w-4" />
                Upload drawing
              </Link>
              <Link href="/compliance" className={buttonClasses("primary")}>
                <Play className="h-4 w-4" />
                {latest ? "Open audit" : "Run audit"}
              </Link>
            </div>
          </header>

          {/* Key numbers */}
          <div className="grid grid-cols-1 gap-5 @xl:grid-cols-2 @5xl:grid-cols-4">
            <StatDisplay label="Drawings" value={project.drawings_count} hint={drawings?.length ? `${drawings.reduce((s, d) => s + d.objects_count, 0)} elements recognised` : "Nothing uploaded yet"} icon={<FileCode2 />} tone="accent" />
            <StatDisplay label="Rules checked" value={latest?.total_rules ?? 0} hint={latest ? `Last run ${timeAgo(latest.executed_at)}` : "No audit run yet"} icon={<ShieldCheck />} tone="accent" />
            <StatDisplay label="Failed" value={latest?.failed_count ?? 0} hint={latest ? `${pct(latest.failed_count, latest.total_rules)} of rules` : "—"} icon={<FailIcon />} tone={latest?.failed_count ? "error" : "default"} />
            <StatDisplay label="Needs review" value={(latest?.needs_review_count ?? 0) + (latest?.not_detected_count ?? 0)} hint={latest ? `${latest.needs_review_count} to confirm · ${latest.not_detected_count} not detected` : "—"} icon={<ReviewIcon />} tone={latest?.needs_review_count ? "warning" : "default"} />
          </div>

          <div className="grid items-start gap-6 @5xl:grid-cols-12">
            {/* Latest audit */}
            <Card className="@5xl:col-span-7">
              <CardHeader
                title="Latest audit"
                description={latest ? `${formatDateTime(latest.executed_at)} · rule set ${latest.jurisdiction}` : "No compliance audit has been run for this project."}
                actions={
                  <Link href="/compliance" className={buttonClasses("secondary", "sm")}>
                    {latest ? "View findings" : "Run audit"}
                  </Link>
                }
              />
              {latest ? (
                <>
                  <ProportionBar
                    className="h-2.5"
                    segments={[
                      { value: latest.passed_count, color: STATUS_META.PASS.color, label: "Passed" },
                      { value: latest.failed_count, color: STATUS_META.FAIL.color, label: "Failed" },
                      { value: latest.needs_review_count, color: STATUS_META["NEEDS REVIEW"].color, label: "Needs review" },
                      { value: latest.not_detected_count, color: STATUS_META["NOT DETECTED"].color, label: "Not detected" },
                    ]}
                  />
                  <dl className="mt-5 grid grid-cols-2 gap-4 @xl:grid-cols-4">
                    {([
                      ["PASS", "Passed", latest.passed_count],
                      ["FAIL", "Failed", latest.failed_count],
                      ["NEEDS REVIEW", "Needs review", latest.needs_review_count],
                      ["NOT DETECTED", "Not detected", latest.not_detected_count],
                    ] as const).map(([k, label, v]) => {
                      const Icon = STATUS_META[k].Icon;
                      return (
                        <div key={k}>
                          <dt className="flex items-center gap-1.5 text-[13px] text-[var(--text-secondary)]">
                            <Icon className="h-3.5 w-3.5" style={{ color: STATUS_META[k].color }} aria-hidden />
                            {label}
                          </dt>
                          <dd className="mt-1 text-[22px] font-semibold tabular-nums tracking-[-0.02em]">{v}</dd>
                        </div>
                      );
                    })}
                  </dl>
                </>
              ) : (
                <div className="rounded-[var(--radius-panel)] bg-[var(--bg-panel)] px-5 py-8 text-center text-[13px] text-[var(--text-secondary)]">
                  Upload a drawing, then run the audit to see results here.
                </div>
              )}
            </Card>

            {/* Details */}
            <Card className="@5xl:col-span-5">
              <CardHeader title="Project details" />
              <dl className="grid grid-cols-2 gap-x-6 gap-y-5">
                <KeyValue label="State / UT" value={project.state_name || "—"} />
                <KeyValue label="City" value={project.city || "—"} />
                <KeyValue label="Local authority" value={project.local_authority || "—"} className="col-span-2" />
                <KeyValue label="Rule set" value={project.jurisdiction} />
                <KeyValue label="Building type" value={project.building_category} />
                <KeyValue label="Use" value={project.occupancy_type || "Not set"} />
                <KeyValue label="Status" value={<Badge variant="neutral">{project.status}</Badge>} />
                <KeyValue label="Created" value={formatDate(project.created_at)} />
                <KeyValue label="Updated" value={timeAgo(project.updated_at)} />
              </dl>
            </Card>
          </div>

          {/* Drawings */}
          <Card padding="none" className="overflow-hidden">
            <div className="px-6 pt-6 sm:px-7 sm:pt-7">
              <CardHeader
                title="Drawings"
                description="Plans uploaded to this project"
                actions={<Link href="/drawings" className={buttonClasses("secondary", "sm")}>Manage drawings</Link>}
                className="mb-4"
              />
            </div>
            {!drawings?.length ? (
              <div className="px-6 pb-7 sm:px-7">
                <EmptyState
                  icon={<UploadCloud />}
                  title="No drawings yet"
                  description="Upload a DXF, PDF, image or IFC plan to start the audit."
                  action={<Link href="/drawings" className={buttonClasses("primary", "sm")}>Upload drawing</Link>}
                />
              </div>
            ) : (
              <ul className="divide-y divide-[var(--border-subtle)] border-t border-[var(--border-subtle)]">
                {drawings.map((d) => (
                  <li key={d.id} className="flex flex-wrap items-center gap-4 px-6 py-4 sm:px-7">
                    <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-[11px] bg-[var(--accent-soft)] text-[11px] font-semibold uppercase text-[var(--accent-primary)]">
                      {d.source_format.slice(0, 4)}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium">{d.title}</p>
                      <p className="text-[12.5px] text-[var(--text-muted)]">
                        {d.floor_label || d.sheet_type} · {d.objects_count} elements · {d.layers?.length ?? 0} layers · units {d.units}
                      </p>
                    </div>
                    <Badge variant={d.is_calibrated ? "pass" : "review"}>{d.is_calibrated ? "Calibrated" : "Not calibrated"}</Badge>
                    <div className="flex gap-1">
                      <Link href="/viewer-2d" className={buttonClasses("ghost", "sm")}>2D</Link>
                      <Link href="/viewer-3d" className={buttonClasses("ghost", "sm")}>3D</Link>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          {/* Feature areas */}
          <section className="flex flex-col gap-4">
            <h2 className="text-[21px] font-semibold tracking-[-0.025em]">Workspace</h2>
            <div className="grid gap-4 @xl:grid-cols-2 @5xl:grid-cols-5">
              {AREAS.map((a) => {
                const Icon = a.icon;
                return (
                  <Link
                    key={a.href}
                    href={a.href}
                    className="surface-card group flex flex-col p-5 transition-[box-shadow,transform] duration-200 hover:-translate-y-0.5 hover:shadow-[var(--shadow-raised)]"
                  >
                    <span className="flex h-10 w-10 items-center justify-center rounded-[12px] bg-[var(--accent-soft)] text-[var(--accent-primary)]">
                      <Icon className="h-5 w-5" />
                    </span>
                    <span className="mt-4 flex items-center justify-between gap-2 text-[15px] font-semibold tracking-[-0.015em]">
                      {a.label}
                      <ChevronRight className="h-4 w-4 text-[var(--text-muted)] transition-transform group-hover:translate-x-0.5" />
                    </span>
                    <span className="mt-1 text-[13px] leading-5 text-[var(--text-secondary)]">{a.text}</span>
                  </Link>
                );
              })}
            </div>
          </section>
        </div>
      )}
    </AppShell>
  );
}
