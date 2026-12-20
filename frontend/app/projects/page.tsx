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
  Skeleton, CoverageBadge } from "@/components/ui/primitives";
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

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Projects"
          subtitle="Manage building compliance projects, jurisdictions, and engine configurations"
          actions={
            <Button onClick={() => setCreateOpen(true)}>
              <Plus className="h-4 w-4" />
              New project
            </Button>
          }
        />

        {/* Search, Filter & View Toggle */}
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <div className="flex flex-1 flex-wrap gap-2">
            <div className="relative min-w-[220px] flex-1 max-w-sm">
              <Search className="absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]" />
              <Input
                placeholder="Search projects..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                className="pl-9"
              />
            </div>
            <Select
              value={jurisdictionFilter}
              onChange={(e) => setJurisdictionFilter(e.target.value)}
            >
              <option value="">All states and UTs</option>
              {(jurisdictions?.items || []).map((j) => (
                <option key={j.code} value={j.code}>{j.name}</option>
              ))}
            </Select>
          </div>

          <div className="flex items-center gap-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-1 self-start">
            <button
              onClick={() => setViewMode("grid")}
              aria-label="Grid view"
              className={`rounded-md p-1.5 cursor-pointer ${
                viewMode === "grid"
                  ? "bg-[var(--accent-soft)] text-[var(--accent-primary)]"
                  : "text-[var(--text-secondary)]"
              }`}
            >
              <LayoutGrid className="h-4 w-4" />
            </button>
            <button
              onClick={() => setViewMode("table")}
              aria-label="Table view"
              className={`rounded-md p-1.5 cursor-pointer ${
                viewMode === "table"
                  ? "bg-[var(--accent-soft)] text-[var(--accent-primary)]"
                  : "text-[var(--text-secondary)]"
              }`}
            >
              <List className="h-4 w-4" />
            </button>
          </div>
        </div>

        {isLoading ? (
          <div className="grid gap-4 md:grid-cols-3">
            {Array.from({ length: 3 }).map((_, i) => (
              <Skeleton key={i} className="h-40" />
            ))}
          </div>
        ) : filtered.length === 0 ? (
          <EmptyState
            icon={<FolderKanban className="h-5 w-5" />}
            title="No projects here yet"
            description="Create a project for your building, or change the search and location filter."
            action={
              <Button size="sm" onClick={() => setCreateOpen(true)}>
                <Plus className="h-3.5 w-3.5" />
                New project
              </Button>
            }
          />
        ) : viewMode === "grid" ? (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {filtered.map((p) => (
              <Card
                key={p.id}
                className="flex flex-col justify-between transition-colors hover:border-[var(--border-strong)]"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <Link
                      href={`/projects/${p.id}`}
                      onClick={() => setActiveProjectId(p.id)}
                      className="text-base font-semibold hover:text-[var(--accent-primary)]"
                    >
                      {p.name}
                    </Link>
                    <CoverageBadge status={p.coverage_status} />
                  </div>
                  <p className="mt-1 text-xs text-[var(--text-muted)]">
                    {[p.city, p.state_name].filter(Boolean).join(", ") || p.jurisdiction} · {p.building_category}
                  </p>
                  {p.description && (
                    <p className="mt-1.5 line-clamp-2 text-xs text-[var(--text-secondary)]">
                      {p.description}
                    </p>
                  )}
                  <div className="mt-4 flex flex-wrap gap-2 text-xs">
                    <Badge variant="neutral">Drawings: {p.drawings_count}</Badge>
                    <Badge variant="neutral">Findings: {p.findings_count}</Badge>
                    <Badge
                      variant={
                        p.settings?.rule_engine_enabled ? "pass" : "unknown"
                      }
                    >
                      Rules: {p.settings?.rule_engine_enabled ? "ON" : "OFF"}
                    </Badge>
                    <Badge variant={p.settings?.rag_enabled ? "pass" : "unknown"}>
                      RAG: {p.settings?.rag_enabled ? "ON" : "OFF"}
                    </Badge>
                  </div>
                </div>

                <div className="mt-5 flex items-center justify-between border-t border-[var(--border-subtle)] pt-3 text-xs">
                  <span className="text-[var(--text-muted)]">
                    Updated {new Date(p.updated_at).toLocaleDateString()}
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => setDeleteTarget(p)}
                      aria-label={`Delete ${p.name}`}
                      className="rounded p-1 text-[var(--text-muted)] hover:text-[var(--status-fail)] cursor-pointer"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                    <Link
                      href={`/projects/${p.id}`}
                      onClick={() => setActiveProjectId(p.id)}
                      className="inline-flex items-center gap-1 font-semibold text-[var(--accent-primary)] hover:underline"
                    >
                      Open <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        ) : (
          <Card className="overflow-x-auto p-0">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[var(--border-subtle)] bg-[var(--bg-panel)] text-[var(--text-muted)]">
                  <th className="px-4 py-3 font-medium">Name</th>
                  <th className="px-4 py-3 font-medium">Jurisdiction</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">Drawings</th>
                  <th className="px-4 py-3 font-medium">Findings</th>
                  <th className="px-4 py-3 font-medium">Modified</th>
                  <th className="px-4 py-3 text-right font-medium">Actions</th>
                </tr>
              </thead>
              <tbody>
                {filtered.map((p) => (
                  <tr
                    key={p.id}
                    className="border-b border-[var(--border-subtle)]/50 hover:bg-[var(--bg-panel)]/40"
                  >
                    <td className="px-4 py-3 font-semibold">
                      <Link
                        href={`/projects/${p.id}`}
                        onClick={() => setActiveProjectId(p.id)}
                        className="hover:text-[var(--accent-primary)]"
                      >
                        {p.name}
                      </Link>
                    </td>
                    <td className="px-4 py-3">
                      {p.state_name || p.jurisdiction}
                    </td>
                    <td className="px-4 py-3">{p.status}</td>
                    <td className="px-4 py-3">{p.drawings_count}</td>
                    <td className="px-4 py-3">{p.findings_count}</td>
                    <td className="px-4 py-3 text-[var(--text-secondary)]">
                      {new Date(p.updated_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="inline-flex items-center gap-3">
                        <button
                          onClick={() => setDeleteTarget(p)}
                          className="text-[var(--status-fail)] hover:underline cursor-pointer"
                        >
                          Delete
                        </button>
                        <Link
                          href={`/projects/${p.id}`}
                          onClick={() => setActiveProjectId(p.id)}
                          className="font-semibold text-[var(--accent-primary)] hover:underline"
                        >
                          Open
                        </Link>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        )}

        <Modal
          open={createOpen}
          onClose={() => setCreateOpen(false)}
          title="Create a project"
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
          <p className="text-xs text-[var(--text-secondary)]">
            Permanently delete <strong>{deleteTarget?.name}</strong> and all
            associated drawings, findings, and reports? This cannot be undone.
          </p>
          <div className="mt-5 flex justify-end gap-2">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setDeleteTarget(null)}
            >
              Cancel
            </Button>
            <Button variant="danger" size="sm" onClick={handleDelete}>
              Delete Project
            </Button>
          </div>
        </Modal>
      </div>
    </AppShell>
  );
}
