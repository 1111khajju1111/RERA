"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Clock, History } from "lucide-react";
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

  return (
    <AppShell>
      <div className="space-y-5">
        <PageHeader
          title="Activity History"
          subtitle="Chronological UTC-stored audit trail displayed in your local timezone"
          badge={
            activeProject && <Badge variant="info">{activeProject.name}</Badge>
          }
        />

        <ProjectRequiredGate loading={projectsLoading} project={activeProject}>
          {() => (
            <Card>
              {!activity?.length ? (
                <EmptyState
                  icon={<History className="h-5 w-5" />}
                  title="No Activity Recorded"
                  description="Actions such as drawing uploads, compliance runs, and reviews appear here chronologically."
                />
              ) : (
                <div className="space-y-3">
                  {activity.map((a) => (
                    <div
                      key={a.id}
                      className="surface-panel flex items-start justify-between gap-4 p-3.5 text-xs"
                    >
                      <div className="flex items-start gap-3">
                        <Clock className="mt-0.5 h-4 w-4 shrink-0 text-[var(--accent-primary)]" />
                        <div>
                          <div className="font-semibold text-[var(--text-primary)]">
                            {a.description}
                          </div>
                          <div className="mt-0.5 text-[11px] text-[var(--text-muted)]">
                            {new Date(a.created_at).toLocaleString()}
                          </div>
                        </div>
                      </div>
                      <Badge variant="neutral">{a.action_type}</Badge>
                    </div>
                  ))}
                </div>
              )}
            </Card>
          )}
        </ProjectRequiredGate>
      </div>
    </AppShell>
  );
}
