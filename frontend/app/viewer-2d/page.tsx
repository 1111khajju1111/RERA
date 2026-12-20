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
  Card,
  EmptyState,
  KeyValue,
  PageHeader,
  Select,
  buttonClasses,
} from "@/components/ui/primitives";
import { humanize } from "@/lib/format";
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
      <div className="flex flex-col gap-6">
        <PageHeader
          title="2D Viewer"
          icon={<Ruler />}
          subtitle="Inspect the vector plan, measure distances and select recognised elements."
          badge={activeProject && <Badge variant="neutral">{activeProject.name}</Badge>}
          actions={
            drawings &&
            drawings.length > 1 && (
              <Select aria-label="Choose drawing" value={activeDrawingId || ""} onChange={(e) => setSelectedDrawingId(e.target.value)} className="w-64">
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
                icon={<Ruler />}
                title="No 2D drawing available"
                description="Upload a DXF or vector plan on the Drawings page first."
                action={<Link href="/drawings" className={buttonClasses("primary", "sm")}>Upload Drawing</Link>}
              />
            ) : (
              <div className="grid gap-6 @4xl:grid-cols-[minmax(0,1fr)_280px]">
                <div className="min-w-0">
                  <Plan2DViewer
                    tall
                    bounds={details.drawing.bounds_json}
                    geometries={details.geometries as Parameters<typeof Plan2DViewer>[0]["geometries"]}
                    layers={details.layers}
                    objects={details.detected_objects}
                    highlightedObjectId={highlightedObjectId}
                    onSelectObject={(o) => {
                      setSelectedObj(o);
                      setHighlight(o.id, o.object_type);
                    }}
                  />
                </div>

                <div className="flex flex-col gap-5">
                  <Card padding="sm">
                    <h2 className="text-[15px] font-semibold tracking-[-0.015em]">Drawing</h2>
                    <dl className="mt-3 grid grid-cols-2 gap-3">
                      <KeyValue label="Units" value={details.drawing.units} />
                      <KeyValue label="Scale" value={details.drawing.is_calibrated ? "Calibrated" : "Not calibrated"} />
                      <KeyValue label="Elements" value={details.detected_objects.length} />
                      <KeyValue label="Layers" value={details.layers.length} />
                    </dl>
                  </Card>

                  <Card padding="sm">
                    <div className="flex items-center justify-between">
                      <h2 className="flex items-center gap-2 text-[15px] font-semibold tracking-[-0.015em]">
                        <Layers className="h-4 w-4 text-[var(--accent-primary)]" />
                        Layers
                      </h2>
                      <span className="text-xs tabular-nums text-[var(--text-muted)]">
                        {details.layers.filter((l) => l.is_visible).length}/{details.layers.length} shown
                      </span>
                    </div>
                    <div className="-mx-2 mt-3 max-h-60 overflow-y-auto">
                      {details.layers.map((l) => (
                        <label
                          key={l.id}
                          className="flex cursor-pointer items-center justify-between gap-2 rounded-lg px-2 py-1.5 text-[13px] hover:bg-[var(--bg-hover)]"
                        >
                          <span className="min-w-0 truncate font-mono text-[12.5px]">{l.layer_name}</span>
                          <span className="flex shrink-0 items-center gap-2">
                            <span className="text-xs tabular-nums text-[var(--text-muted)]">{l.entity_count}</span>
                            <input
                              type="checkbox"
                              checked={l.is_visible}
                              aria-label={`Show layer ${l.layer_name}`}
                              onChange={(e) => toggleLayerVisibility(l.id, e.target.checked)}
                              className="h-4 w-4"
                            />
                          </span>
                        </label>
                      ))}
                    </div>
                  </Card>

                  <Card padding="sm">
                    <h2 className="text-[15px] font-semibold tracking-[-0.015em]">Selected element</h2>
                    {!selectedObj ? (
                      <p className="mt-2 text-[13px] leading-5 text-[var(--text-secondary)]">
                        Click any outlined element on the plan to see its details.
                      </p>
                    ) : (
                      <dl className="mt-3 grid grid-cols-2 gap-3">
                        <KeyValue label="Type" value={<span className="capitalize">{selectedObj.object_type.replace(/_/g, " ")}</span>} />
                        <KeyValue label="Label" value={selectedObj.label || "—"} />
                        <KeyValue label="Confidence" value={`${(selectedObj.confidence * 100).toFixed(0)}%`} />
                        <KeyValue label="Pipeline" value={selectedObj.pipeline_source} />
                        <div className="col-span-2">
                          <Badge variant={selectedObj.recognition_status === "VERIFIED" ? "pass" : "review"}>
                            {humanize(selectedObj.recognition_status)}
                          </Badge>
                        </div>
                      </dl>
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
