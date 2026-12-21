"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Layers, Ruler } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ProjectRequiredGate } from "@/components/ProjectRequiredGate";
import { Plan2DViewer } from "@/features/viewer2d/Plan2DViewer";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  PageHeader,
  Select,
} from "@/components/ui/primitives";
import { useActiveProject } from "@/hooks/useActiveProject";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import type { DetectedObject, Drawing, DrawingLayer } from "@/types";

export default function Viewer2DPage() {
  const { activeProject, projectId, projectsLoading } = useActiveProject();
  const { highlightedObjectId, setHighlight } = useAppStore();
  const [selectedDrawingId, setSelectedDrawingId] = useState<string | null>(
    null
  );
  const [selectedObj, setSelectedObj] = useState<DetectedObject | null>(null);

  const { data: drawings } = useQuery({
    queryKey: ["drawings", projectId],
    queryFn: () => apiFetch<Drawing[]>(`/api/drawings/project/${projectId}`),
    enabled: Boolean(projectId),
  });

  const activeDrawingId = selectedDrawingId || drawings?.[0]?.id || null;

  const { data: details, refetch: refetchDetails } = useQuery({
    queryKey: ["drawing-details", activeDrawingId],
    queryFn: () =>
      apiFetch<{
        drawing: Drawing;
        layers: DrawingLayer[];
        geometries: Array<{
          id: string;
          entity_type: string;
          layer_name?: string | null;
          coordinates: Record<string, unknown>;
        }>;
        detected_objects: DetectedObject[];
      }>(`/api/drawings/${activeDrawingId}/details`),
    enabled: Boolean(activeDrawingId),
  });

  const toggleLayerVisibility = async (
    layerId: string,
    is_visible: boolean
  ) => {
    if (!activeDrawingId) return;
    await apiFetch(`/api/cad/${activeDrawingId}/layers`, {
      method: "PUT",
      body: JSON.stringify({ mappings: [{ layer_id: layerId, is_visible }] }),
    });
    await refetchDetails();
  };

  return (
    <AppShell>
      <div className="space-y-5">
        <PageHeader
          title="2D Vector CAD Viewer"
          subtitle="Inspect layers, measure distances, select architectural objects, and locate highlighted violations"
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
                    {d.title} ({d.units})
                  </option>
                ))}
              </Select>
            )
          }
        />

        <ProjectRequiredGate loading={projectsLoading} project={activeProject}>
          {() =>
            !details ? (
              <EmptyState
                icon={<Ruler className="h-5 w-5" />}
                title="No 2D Drawing Available"
                description="Upload a DXF or vector plan in the Drawings workspace first."
                action={
                  <Link href="/drawings">
                    <Button size="sm">Upload Drawing</Button>
                  </Link>
                }
              />
            ) : (
              <div className="grid gap-5 lg:grid-cols-12">
                <div className="lg:col-span-9">
                  <Plan2DViewer
                    bounds={details.drawing.bounds_json}
                    geometries={
                      details.geometries as Parameters<
                        typeof Plan2DViewer
                      >[0]["geometries"]
                    }
                    layers={details.layers}
                    objects={details.detected_objects}
                    highlightedObjectId={highlightedObjectId}
                    onSelectObject={(o) => {
                      setSelectedObj(o);
                      setHighlight(o.id, o.object_type);
                    }}
                  />
                </div>

                <div className="space-y-4 lg:col-span-3">
                  <Card className="space-y-2.5 p-4">
                    <div className="flex items-center gap-2 text-xs font-semibold">
                      <Layers className="h-4 w-4 text-[var(--accent-primary)]" />
                      Layer Visibility
                    </div>
                    <div className="max-h-48 space-y-1.5 overflow-y-auto text-xs">
                      {details.layers.map((l) => (
                        <label
                          key={l.id}
                          className="flex items-center justify-between gap-2 rounded px-2 py-1 hover:bg-[var(--bg-panel)] cursor-pointer"
                        >
                          <span className="truncate font-mono">
                            {l.layer_name}
                          </span>
                          <input
                            type="checkbox"
                            checked={l.is_visible}
                            onChange={(e) =>
                              toggleLayerVisibility(l.id, e.target.checked)
                            }
                          />
                        </label>
                      ))}
                    </div>
                  </Card>

                  <Card className="space-y-2 p-4 text-xs">
                    <div className="font-semibold">Selected Object Details</div>
                    {!selectedObj ? (
                      <p className="text-[var(--text-secondary)]">
                        Click any highlighted object on the 2D plan to inspect
                        its geometry and confidence.
                      </p>
                    ) : (
                      <div className="space-y-1.5">
                        <div>
                          <span className="text-[var(--text-muted)]">
                            Type:{" "}
                          </span>
                          <strong>{selectedObj.object_type}</strong>
                        </div>
                        <div>
                          <span className="text-[var(--text-muted)]">
                            Label:{" "}
                          </span>
                          {selectedObj.label || "-"}
                        </div>
                        <div>
                          <span className="text-[var(--text-muted)]">
                            Confidence:{" "}
                          </span>
                          {(selectedObj.confidence * 100).toFixed(0)}%
                        </div>
                        <Badge
                          variant={
                            selectedObj.recognition_status === "VERIFIED"
                              ? "pass"
                              : "review"
                          }
                        >
                          {selectedObj.recognition_status}
                        </Badge>
                      </div>
                    )}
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
