"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { ProjectRequiredGate } from "@/components/ProjectRequiredGate";
import { GisMapViewer } from "@/features/gis/GisMapViewer";
import { Badge, PageHeader } from "@/components/ui/primitives";
import { useActiveProject } from "@/hooks/useActiveProject";
import { apiFetch } from "@/lib/api";
import type { Drawing } from "@/types";

export default function GisPage() {
  const { activeProject, projectId, projectsLoading } = useActiveProject();

  const { data: drawings } = useQuery({
    queryKey: ["drawings", projectId],
    queryFn: () => apiFetch<Drawing[]>(`/api/drawings/project/${projectId}`),
    enabled: Boolean(projectId),
  });

  return (
    <AppShell>
      <div className="space-y-5">
        <PageHeader
          title="GIS Site Intelligence"
          subtitle="Interactive OpenStreetMap site placement, footprint projection, planning checklist, and historical hazard indicators"
          badge={
            activeProject && <Badge variant="info">{activeProject.name}</Badge>
          }
        />

        <ProjectRequiredGate loading={projectsLoading} project={activeProject}>
          {(project) => (
            <GisMapViewer
              projectId={project.id}
              primaryDrawingId={drawings?.[0]?.id}
            />
          )}
        </ProjectRequiredGate>
      </div>
    </AppShell>
  );
}
