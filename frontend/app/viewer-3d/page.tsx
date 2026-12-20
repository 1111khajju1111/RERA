"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Box } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ProjectRequiredGate } from "@/components/ProjectRequiredGate";
import {
  Building3DViewer,
  type Scene3DData,
} from "@/features/viewer3d/Building3DViewer";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  PageHeader,
  Select,
} from "@/components/ui/primitives";
import { useActiveProject } from "@/hooks/useActiveProject";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import type { Drawing } from "@/types";

export default function Viewer3DPage() {
  const { activeProject, projectId, projectsLoading } = useActiveProject();
  const highlightedObjectId = useAppStore((s) => s.highlightedObjectId);
  const [selectedDrawingId, setSelectedDrawingId] = useState<string | null>(
    null
  );
  const [wallHeight, setWallHeight] = useState("");
  const [slabThick, setSlabThick] = useState("");

  const { data: drawings } = useQuery({
    queryKey: ["drawings", projectId],
    queryFn: () => apiFetch<Drawing[]>(`/api/drawings/project/${projectId}`),
    enabled: Boolean(projectId),
  });

  const activeDrawingId = selectedDrawingId || drawings?.[0]?.id || null;

  const { data: scene3d, refetch: refetchScene } = useQuery({
    queryKey: ["scene3d", activeDrawingId, wallHeight, slabThick],
    queryFn: () =>
      apiFetch<Scene3DData>(`/api/drawings/${activeDrawingId}/3d-scene`, {
        method: "POST",
        body: JSON.stringify({
          wall_height_m: wallHeight ? parseFloat(wallHeight) : null,
          slab_thickness_m: slabThick ? parseFloat(slabThick) : null,
        }),
      }),
    enabled: Boolean(activeDrawingId),
  });

  return (
    <AppShell>
      <div className="space-y-5">
        <PageHeader
          title="3D Building Explorer & First-Person Walk"
          subtitle="Extruded CAD/BIM geometry with floor stacking, cutaway sectioning, and WASD/touch walkthrough"
          badge={
            activeProject && <Badge variant="info">{activeProject.name}</Badge>
          }
          actions={
            drawings &&
            drawings.length > 0 && (
              <Select
                value={activeDrawingId || ""}
                onChange={(e) => setSelectedDrawingId(e.target.value)}
              >
                {drawings.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.title} ({d.source_format.toUpperCase()})
                  </option>
                ))}
              </Select>
            )
          }
        />

        <ProjectRequiredGate loading={projectsLoading} project={activeProject}>
          {() =>
            !scene3d ? (
              <EmptyState
                icon={<Box className="h-5 w-5" />}
                title="No 3D Model Available"
                description="Upload a DXF or IFC drawing first to extrude walls, openings, and room volumes."
                action={
                  <Link href="/drawings">
                    <Button size="sm">Go to Drawings</Button>
                  </Link>
                }
              />
            ) : (
              <div className="space-y-4">
                <Card className="flex flex-wrap items-end gap-3 p-4 text-xs">
                  <div>
                    <label className="mb-1 block text-[var(--text-secondary)]">
                      Wall Height (m)
                    </label>
                    <Input
                      type="number"
                      step="0.1"
                      placeholder="3.0 (estimated)"
                      value={wallHeight}
                      onChange={(e) => setWallHeight(e.target.value)}
                      className="w-36"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-[var(--text-secondary)]">
                      Slab Thickness (m)
                    </label>
                    <Input
                      type="number"
                      step="0.01"
                      placeholder="0.15 (estimated)"
                      value={slabThick}
                      onChange={(e) => setSlabThick(e.target.value)}
                      className="w-36"
                    />
                  </div>
                  <Button size="sm" onClick={() => refetchScene()}>
                    Rebuild 3D Scene
                  </Button>
                </Card>

                <Building3DViewer
                  scene={scene3d}
                  highlightedObjectId={highlightedObjectId}
                />
              </div>
            )
          }
        </ProjectRequiredGate>
      </div>
    </AppShell>
  );
}
