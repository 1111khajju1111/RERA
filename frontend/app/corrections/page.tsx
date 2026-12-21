"use client";

import React from "react";
import { useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { ProjectRequiredGate } from "@/components/ProjectRequiredGate";
import { ChatAndCorrectionsTab } from "@/features/workspace/ChatAndCorrectionsTab";
import { Badge, PageHeader } from "@/components/ui/primitives";
import { useActiveProject } from "@/hooks/useActiveProject";

export default function CorrectionsPage() {
  const queryClient = useQueryClient();
  const { activeProject, projectsLoading } = useActiveProject();

  return (
    <AppShell>
      <div className="space-y-5">
        <PageHeader
          title="Automated Fault Corrections"
          subtitle="Non-destructive before/after parameter proposals, undo/redo revisions, and compliance recheck"
          badge={
            activeProject && <Badge variant="info">{activeProject.name}</Badge>
          }
        />

        <ProjectRequiredGate loading={projectsLoading} project={activeProject}>
          {(project) => (
            <ChatAndCorrectionsTab
              projectId={project.id}
              ragEnabled={project.settings?.rag_enabled ?? true}
              onRechecked={() =>
                queryClient.invalidateQueries({
                  queryKey: ["compliance-runs", project.id],
                })
              }
            />
          )}
        </ProjectRequiredGate>
      </div>
    </AppShell>
  );
}
