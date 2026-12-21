"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  FolderKanban,
  LayoutGrid,
  List,
  Plus,
  Search,
  Trash2,
  ArrowRight,
  MapPin,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  Modal,
  PageHeader,
  Select,
  Skeleton,
  CoverageBadge,
  IconButton,
  SegmentedControl,
  buttonClasses,
  cn,
} from "@/components/ui/primitives";
import { formatDateTime, humanize, timeAgo } from "@/lib/format";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import type { Project } from "@/types";
import { ProjectCreateForm } from "@/components/ProjectCreateForm";
import { useJurisdictions } from "@/components/JurisdictionSelector";

export default function ProjectsPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { _hasHydrated, token, setActiveProjectId, pushToast } = useAppStore();

  const [viewMode, setViewMode] = useState<"grid" | "table">("grid");
  const [search, setSearch] = useState("");
  const [jurisdictionFilter, setJurisdictionFilter] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Project | null>(null);

  useEffect(() => {
    if (_hasHydrated && !token) router.push("/login");
  }, [_hasHydrated, token, router]);

  const { data: jurisdictions } = useJurisdictions();
  const { data: projects, isLoading } = useQuery({
    queryKey: ["projects-all"],
    queryFn: () => apiFetch<Project[]>("/api/projects"),
    enabled: Boolean(token),
  });

  const filtered = (projects || []).filter((p) => {
    const matchesSearch =
      !search.trim() ||
      p.name.toLowerCase().includes(search.toLowerCase()) ||
      (p.description || "").toLowerCase().includes(search.toLowerCase());
    const matchesJur =
      !jurisdictionFilter || p.state_code === jurisdictionFilter;
    return matchesSearch && matchesJur;
  });

  const handleDelete = async () => {
    if (!deleteTarget) return;
    try {
      await apiFetch(`/api/projects/${deleteTarget.id}`, { method: "DELETE" });
      setDeleteTarget(null);
      await queryClient.invalidateQueries({ queryKey: ["projects-all"] });
      await queryClient.invalidateQueries({ queryKey: ["projects-nav"] });
      pushToast({ title: "Project deleted", variant: "info" });
    } catch (err) {
      pushToast({
        title: "Delete failed",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    }
  };

  if (!token) return null;

  const engineChip = (on: boolean | undefined, label: string) => (
    <span className="inline-flex items-center gap-1.5 text-[12.5px] text-[var(--text-secondary)]">
      <span
        className={cn("h-1.5 w-1.5 rounded-full", on ? "bg-[var(--status-pass)]" : "bg-[var(--border-strong)]")}
        aria-hidden
      />
      {label} {on ? "on" : "off"}
    </span>
  );

  return (
    <AppShell>
      <div className="flex flex-col gap-7">
        <PageHeader
          title="Projects"
          subtitle="Each project holds one building: its drawings, rule checks, findings and reports."
          actions={
            <Button onClick={() => setCreateOpen(true)}>
              <Plus className="h-4 w-4" />
              New project
            </Button>
          }
        />

        {/* Toolbar */}
        <div className="flex flex-col gap-3 @2xl:flex-row @2xl:items-center @2xl:justify-between">
          <div className="flex flex-1 flex-col gap-3 @xl:flex-row">
            <div className="relative w-full sm:max-w-sm">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--text-muted)]" />
              <Input
                placeholder="Search projects..."
                aria-label="Search projects"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="pl-9"
              />
            </div>
            <Select
              aria-label="Filter by state or union territory"
              value={jurisdictionFilter}
              onChange={(e) => setJurisdictionFilter(e.target.value)}
              className="w-full @xl:w-60"
            >
              <option value="">All states and UTs</option>
              {(jurisdictions?.items || []).map((j) => (
                <option key={j.code} value={j.code}>{j.name}</option>
              ))}
            </Select>
          </div>

          <div className="flex items-center justify-between gap-3">
            <span className="text-[13px] tabular-nums text-[var(--text-muted)]">
              {filtered.length} of {projects?.length ?? 0} projects
            </span>
            <SegmentedControl
              ariaLabel="View mode"
              value={viewMode}
              onChange={setViewMode}
              options={[
                { value: "grid", label: <span className="sr-only sm:not-sr-only">Grid</span>, icon: <LayoutGrid aria-label="Grid view" /> },
                { value: "table", label: <span className="sr-only sm:not-sr-only">Table</span>, icon: <List aria-label="Table view" /> },
              ]}
            />
          </div>
        </div>

        {isLoading ? (
          <div className="grid gap-5 @2xl:grid-cols-2 @5xl:grid-cols-3">
            {Array.from({ length: 3 }).map((_, i) => (
              <Skeleton key={i} className="h-56 rounded-[var(--radius-card)]" />
            ))}
          </div>
        ) : filtered.length === 0 ? (
          <EmptyState
            icon={<FolderKanban />}
            title={projects?.length ? "No projects match" : "No projects here yet"}
            description="Create a project for your building, or change the search and location filter."
            action={
              <Button size="sm" onClick={() => setCreateOpen(true)}>
                <Plus className="h-3.5 w-3.5" />
                New project
              </Button>
            }
          />
        ) : viewMode === "grid" ? (
          <div className="grid gap-5 @2xl:grid-cols-2 @5xl:grid-cols-3">
            {filtered.map((p) => (
              <article
                key={p.id}
                className="surface-card group relative flex flex-col transition-[border-color,box-shadow] duration-150 hover:border-[var(--border-strong)] hover:shadow-[var(--shadow-raised)]"
              >
                <div className="flex flex-1 flex-col p-5 sm:p-6">
                  <div className="flex items-start justify-between gap-3">
                    <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-panel)] text-sm font-semibold text-[var(--text-secondary)]">
                      {p.name.slice(0, 1).toUpperCase()}
                    </span>
                    <CoverageBadge status={p.coverage_status} />
                  </div>
                  <h3 className="mt-4 text-[15px] font-semibold leading-6">
                    <Link
                      href={`/projects/${p.id}`}
                      onClick={() => setActiveProjectId(p.id)}
                      className="after:absolute after:inset-0 after:rounded-[var(--radius-card)] focus:outline-none focus-visible:after:ring-[3px] focus-visible:after:ring-[var(--accent-ring)]"
                    >
                      {p.name}
                    </Link>
                  </h3>
                  <p className="mt-1 flex items-center gap-1.5 text-[13px] text-[var(--text-muted)]">
                    <MapPin className="h-3.5 w-3.5 shrink-0" />
                    <span className="truncate">
                      {[p.city, p.state_name].filter(Boolean).join(", ") || p.jurisdiction} · {p.building_category}
                    </span>
                  </p>
                  {p.description && (
                    <p className="mt-3 line-clamp-2 text-[13px] leading-5 text-[var(--text-secondary)]">
                      {p.description}
                    </p>
                  )}

                  <dl className="mt-5 grid grid-cols-2 gap-3">
                    <div className="rounded-lg bg-[var(--bg-panel)] px-3 py-2.5">
                      <dt className="text-xs text-[var(--text-muted)]">Drawings</dt>
                      <dd className="mt-0.5 text-lg font-semibold tabular-nums">{p.drawings_count}</dd>
                    </div>
                    <div className="rounded-lg bg-[var(--bg-panel)] px-3 py-2.5">
                      <dt className="text-xs text-[var(--text-muted)]">Findings</dt>
                      <dd className="mt-0.5 text-lg font-semibold tabular-nums">{p.findings_count}</dd>
                    </div>
                  </dl>

                  <div className="mt-4 flex flex-wrap gap-x-4 gap-y-1">
                    {engineChip(p.settings?.rule_engine_enabled, "Rule engine")}
                    {engineChip(p.settings?.rag_enabled, "RAG")}
                  </div>
                </div>

                <div className="relative flex items-center justify-between border-t border-[var(--border-subtle)] px-5 py-3 sm:px-6">
                  <span className="text-xs text-[var(--text-muted)]" title={formatDateTime(p.updated_at)}>
                    Updated {timeAgo(p.updated_at)}
                  </span>
                  <div className="relative z-10 flex items-center gap-1">
                    <IconButton
                      label={`Delete ${p.name}`}
                      onClick={() => setDeleteTarget(p)}
                      className="h-8 w-8 hover:text-[var(--status-fail)]"
                    >
                      <Trash2 className="h-4 w-4" />
                    </IconButton>
                    <Link
                      href={`/projects/${p.id}`}
                      onClick={() => setActiveProjectId(p.id)}
                      className={buttonClasses("ghost", "sm", "text-[var(--accent-primary)] hover:text-[var(--accent-primary)]")}
                    >
                      Open <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  </div>
                </div>
              </article>
            ))}
          </div>
        ) : (
          <Card padding="none" className="overflow-hidden">
            <div className="overflow-x-auto">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Jurisdiction</th>
                    <th>Coverage</th>
                    <th>Status</th>
                    <th className="text-right">Drawings</th>
                    <th className="text-right">Findings</th>
                    <th>Engines</th>
                    <th>Modified</th>
                    <th className="text-right">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {filtered.map((p) => (
                    <tr key={p.id}>
                      <td className="font-medium">
                        <Link
                          href={`/projects/${p.id}`}
                          onClick={() => setActiveProjectId(p.id)}
                          className="hover:text-[var(--accent-primary)]"
                        >
                          {p.name}
                        </Link>
                        <div className="text-xs font-normal text-[var(--text-muted)]">{p.building_category}</div>
                      </td>
                      <td className="text-[var(--text-secondary)]">
                        {[p.city, p.state_name || p.jurisdiction].filter(Boolean).join(", ")}
                      </td>
                      <td><CoverageBadge status={p.coverage_status} /></td>
                      <td><Badge variant="neutral">{humanize(p.status)}</Badge></td>
                      <td className="text-right tabular-nums">{p.drawings_count}</td>
                      <td className="text-right tabular-nums">{p.findings_count}</td>
                      <td>
                        <div className="flex flex-col gap-0.5">
                          {engineChip(p.settings?.rule_engine_enabled, "Rules")}
                          {engineChip(p.settings?.rag_enabled, "RAG")}
                        </div>
                      </td>
                      <td className="whitespace-nowrap text-[var(--text-secondary)]">
                        {formatDateTime(p.updated_at)}
                      </td>
                      <td className="text-right">
                        <div className="inline-flex items-center gap-1">
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => setDeleteTarget(p)}
                            className="text-[var(--status-fail)] hover:bg-[var(--status-fail-bg)] hover:text-[var(--status-fail)]"
                          >
                            Delete
                          </Button>
                          <Link
                            href={`/projects/${p.id}`}
                            onClick={() => setActiveProjectId(p.id)}
                            className={buttonClasses("secondary", "sm")}
                          >
                            Open
                          </Link>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        )}

        <Modal
          open={createOpen}
          onClose={() => setCreateOpen(false)}
          title="Create a project"
          description="Set up a workspace for one building."
        >
          <ProjectCreateForm
            onCancel={() => setCreateOpen(false)}
            onCreated={async (created) => {
              setActiveProjectId(created.id);
              setCreateOpen(false);
              await queryClient.invalidateQueries({ queryKey: ["projects-all"] });
              await queryClient.invalidateQueries({ queryKey: ["projects-nav"] });
              pushToast({ title: "Project created", variant: "success" });
              router.push(`/projects/${created.id}`);
            }}
          />
        </Modal>

        <Modal
          open={Boolean(deleteTarget)}
          onClose={() => setDeleteTarget(null)}
          title="Delete Project?"
        >
          <div className="flex gap-4">
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-[var(--status-fail-bg)] text-[var(--status-fail)]">
              <Trash2 className="h-5 w-5" />
            </span>
            <p className="text-sm leading-6 text-[var(--text-secondary)]">
              Permanently delete <strong className="text-[var(--text-primary)]">{deleteTarget?.name}</strong> and all
              associated drawings, findings, and reports? This cannot be undone.
            </p>
          </div>
          <div className="-mx-6 -mb-5 mt-6 flex justify-end gap-2 border-t border-[var(--border-subtle)] bg-[var(--bg-panel)] px-6 py-4">
            <Button variant="secondary" onClick={() => setDeleteTarget(null)}>
              Cancel
            </Button>
            <Button variant="danger" onClick={handleDelete}>
              Delete Project
            </Button>
          </div>
        </Modal>
      </div>
    </AppShell>
  );
}
