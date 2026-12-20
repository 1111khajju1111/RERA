"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Clock, History, ShieldCheck, FileCode2, FileDown, Wrench, UserCheck, FolderKanban } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ProjectRequiredGate } from "@/components/ProjectRequiredGate";
import {
  Badge,
  Card,
  EmptyState,
  PageHeader,
} from "@/components/ui/primitives";
import { useActiveProject } from "@/hooks/useActiveProject";
import { apiFetch } from "@/lib/api";
import { formatDate, humanize } from "@/lib/format";

export default function ActivityPage() {
  const { activeProject, projectId, projectsLoading } = useActiveProject();

  const { data: activity } = useQuery({
    queryKey: ["activity", projectId],
    queryFn: () =>
      apiFetch<
        Array<{
          id: string;
          action_type: string;
          description: string;
          entity_type?: string | null;
          created_at: string;
        }>
      >(`/api/activity/project/${projectId}?limit=100`),
    enabled: Boolean(projectId),
  });

  const groups: Array<{ day: string; items: NonNullable<typeof activity> }> = [];
  (activity ?? []).forEach((a) => {
    const day = formatDate(a.created_at);
    const g = groups[groups.length - 1];
    if (g && g.day === day) g.items.push(a);
    else groups.push({ day, items: [a] });
  });

  const iconFor = (t: string) => {
    const k = t.toUpperCase();
    if (k.includes("COMPLIANCE")) return ShieldCheck;
    if (k.includes("DRAWING") || k.includes("UPLOAD") || k.includes("SAMPLE")) return FileCode2;
    if (k.includes("REPORT")) return FileDown;
    if (k.includes("CORRECTION")) return Wrench;
    if (k.includes("REVIEW") || k.includes("VERIF")) return UserCheck;
    if (k.includes("PROJECT")) return FolderKanban;
    return Clock;
  };

  return (
    <AppShell>
      <div className="flex flex-col gap-8">
        <PageHeader
          title="Activity History"
          icon={<History />}
          subtitle="Every action taken on this project, newest first, shown in your local time."
          badge={activeProject && <Badge variant="neutral">{activeProject.name}</Badge>}
        />

        <ProjectRequiredGate loading={projectsLoading} project={activeProject}>
          {() =>
            !activity?.length ? (
              <EmptyState
                icon={<History />}
                title="No activity recorded"
                description="Drawing uploads, compliance runs, reviews and reports will appear here as they happen."
              />
            ) : (
              <div className="flex flex-col gap-8">
                {groups.map((g) => (
                  <section key={g.day}>
                    <h2 className="mb-3 text-[13px] font-semibold text-[var(--text-secondary)]">{g.day}</h2>
                    <Card padding="none">
                      <ol>
                        {g.items.map((a, i) => {
                          const Icon = iconFor(a.action_type);
                          return (
                            <li key={a.id} className="relative flex gap-4 px-5 py-4 sm:px-6">
                              {i < g.items.length - 1 && (
                                <span className="absolute left-[39px] top-12 bottom-0 w-px bg-[var(--border-subtle)] sm:left-[43px]" aria-hidden />
                              )}
                              <span className="relative flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[var(--accent-soft)] text-[var(--accent-primary)]">
                                <Icon className="h-4 w-4" />
                              </span>
                              <div className="min-w-0 flex-1 pt-0.5">
                                <p className="text-[14px] leading-6">{a.description}</p>
                                <p className="mt-0.5 text-xs text-[var(--text-muted)]">
                                  {humanize(a.action_type)} ·{" "}
                                  <time dateTime={a.created_at}>
                                    {new Intl.DateTimeFormat("en-IN", { hour: "2-digit", minute: "2-digit" }).format(new Date(a.created_at))}
                                  </time>
                                </p>
                              </div>
                            </li>
                          );
                        })}
                      </ol>
                    </Card>
                  </section>
                ))}
              </div>
            )
          }
        </ProjectRequiredGate>
      </div>
    </AppShell>
  );
}
