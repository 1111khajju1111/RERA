"use client";

import React from "react";
import { useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/AppShell";
import { EngineControlsPanel } from "@/components/EngineControlsPanel";
import { ProjectRequiredGate } from "@/components/ProjectRequiredGate";
import { ChatAndCorrectionsTab } from "@/features/workspace/ChatAndCorrectionsTab";
import { Badge, PageHeader } from "@/components/ui/primitives";
import { useActiveProject } from "@/hooks/useActiveProject";
import type { Project, ProjectSettings } from "@/types";

export default function AssistantPage() {
  const queryClient = useQueryClient();
  const { activeProject, projectsLoading } = useActiveProject();

  const handleSettingsUpdated = (next: ProjectSettings) => {
    queryClient.setQueryData<Project[]>(["projects-all"], (old) =>
      old
        ? old.map((p) => (p.id === next.project_id ? { ...p, settings: next } : p))
        : old
    );
  };

  return (
    <AppShell>
      <div className="space-y-5">
        <PageHeader
          title="RERA AUDITOR AI ASSISTANT"
          subtitle="Project-aware conversational compliance intelligence with traceable regulatory citations"
          badge={
            activeProject && <Badge variant="info">{activeProject.name}</Badge>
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
              <ChatAndCorrectionsTab
                projectId={project.id}
                ragEnabled={project.settings?.rag_enabled ?? true}
                onRechecked={() =>
                  queryClient.invalidateQueries({
                    queryKey: ["compliance-runs", project.id],
                  })
                }
              />
            </div>
          )}
        </ProjectRequiredGate>
      </div>
    </AppShell>
  );
}
