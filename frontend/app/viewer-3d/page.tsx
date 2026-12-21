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
  Field,
  Input,
  KeyValue,
  PageHeader,
  Select,
  Skeleton,
  buttonClasses,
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
      <div className="flex flex-col gap-6">
        <PageHeader
          title="3D Explorer"
          icon={<Box />}
          subtitle="A model extruded from the plan. Orbit around it, cut it away or walk through it in first person."
          badge={activeProject && <Badge variant="neutral">{activeProject.name}</Badge>}
          actions={
            drawings &&
            drawings.length > 1 && (
              <Select aria-label="Choose drawing" value={activeDrawingId || ""} onChange={(e) => setSelectedDrawingId(e.target.value)} className="w-64">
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
            !activeDrawingId ? (
              <EmptyState
                icon={<Box />}
                title="No 3D model available"
                description="Upload a DXF or IFC drawing first to extrude walls, openings and room volumes."
                action={<Link href="/drawings" className={buttonClasses("primary", "sm")}>Go to Drawings</Link>}
              />
            ) : !scene3d ? (
              <Skeleton className="h-[60vh] rounded-[var(--radius-card)]" />
            ) : (
              <div className="grid gap-6 @4xl:grid-cols-[minmax(0,1fr)_260px]">
                <div className="min-w-0">
                  <Building3DViewer tall scene={scene3d} highlightedObjectId={highlightedObjectId} />
                </div>
                <div className="flex flex-col gap-5">
                  <Card padding="sm">
                    <h2 className="text-[15px] font-semibold tracking-[-0.015em]">Model settings</h2>
                    <p className="mt-1 text-[13px] leading-5 text-[var(--text-secondary)]">Leave blank to use a labelled estimate.</p>
                    <div className="mt-4 flex flex-col gap-4">
                      <Field label="Wall height (m)" htmlFor="wall-h">
                        <Input id="wall-h" type="number" step="0.1" placeholder="3.0 (estimated)" value={wallHeight} onChange={(e) => setWallHeight(e.target.value)} />
                      </Field>
                      <Field label="Slab thickness (m)" htmlFor="slab-t">
                        <Input id="slab-t" type="number" step="0.01" placeholder="0.15 (estimated)" value={slabThick} onChange={(e) => setSlabThick(e.target.value)} />
                      </Field>
                      <Button variant="secondary" onClick={() => refetchScene()}>
                        Rebuild 3D Scene
                      </Button>
                    </div>
                  </Card>
                  <Card padding="sm">
                    <h2 className="text-[15px] font-semibold tracking-[-0.015em]">Model</h2>
                    <dl className="mt-3 grid grid-cols-2 gap-3">
                      <KeyValue label="Walls" value={scene3d.walls.length} />
                      <KeyValue label="Doors" value={scene3d.doors.length} />
                      <KeyValue label="Windows" value={scene3d.windows.length} />
                      <KeyValue label="Rooms" value={scene3d.rooms.length} />
                      <KeyValue label="Floors" value={Math.max(1, scene3d.floors.length)} />
                      <KeyValue label="Wall height" value={`${scene3d.parameters.wall_height_m} m`} />
                    </dl>
                  </Card>
                  <Card padding="sm">
                    <h2 className="text-[15px] font-semibold tracking-[-0.015em]">Controls</h2>
                    <ul className="mt-2 space-y-1.5 text-[13px] text-[var(--text-secondary)]">
                      <li>Drag to orbit, scroll to zoom</li>
                      <li>Walk with W A S D or the arrow keys</li>
                      <li>Click a wall, door or window to select it</li>
                    </ul>
                  </Card>
                </div>
              </div>
            )
          }
        </ProjectRequiredGate>
      </div>
    </AppShell>
  );
}
