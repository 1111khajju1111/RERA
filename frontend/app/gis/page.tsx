"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Compass, MapPin } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ProjectRequiredGate } from "@/components/ProjectRequiredGate";
import { GisMapViewer } from "@/features/gis/GisMapViewer";
import { Badge, Button, Card, CardHeader, Callout, Field, Input, PageHeader } from "@/components/ui/primitives";
import { useActiveProject } from "@/hooks/useActiveProject";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import type { Drawing } from "@/types";

interface VastuResult {
  enabled: boolean;
  advisory_disclaimer?: string;
  observations: Array<{
    room_name: string;
    room_type: string;
    detected_sector: string;
    traditionally_aligned: boolean | null;
    interpretation: string;
    optional_suggestion?: string | null;
  }>;
}

export default function GisPage() {
  const { activeProject, projectId, projectsLoading } = useActiveProject();
  const pushToast = useAppStore((s) => s.pushToast);
  const [northAngle, setNorthAngle] = useState(0);
  const [vastu, setVastu] = useState<VastuResult | null>(null);
  const [vastuBusy, setVastuBusy] = useState(false);

  const { data: drawings } = useQuery({
    queryKey: ["drawings", projectId],
    queryFn: () => apiFetch<Drawing[]>(`/api/drawings/project/${projectId}`),
    enabled: Boolean(projectId),
  });

  const runVastu = async () => {
    if (!projectId) return;
    setVastuBusy(true);
    try {
      const res = await apiFetch<VastuResult>(`/api/vastu/project/${projectId}/analyze`, {
        method: "POST",
        body: JSON.stringify({ drawing_id: drawings?.[0]?.id ?? null, north_angle_deg: northAngle }),
      });
      setVastu(res);
    } catch (err) {
      pushToast({ title: "Orientation analysis failed", description: err instanceof Error ? err.message : "", variant: "error" });
    } finally {
      setVastuBusy(false);
    }
  };

  return (
    <AppShell>
      <div className="flex flex-col gap-8">
        <PageHeader
          title="GIS Site Intelligence"
          icon={<MapPin />}
          subtitle="Place the plan on the map, see the surrounding roads and buildings, and check historical hazards near the site."
          badge={activeProject && <Badge variant="neutral">{activeProject.name}</Badge>}
        />

        <ProjectRequiredGate loading={projectsLoading} project={activeProject}>
          {(project) => (
            <div className="flex flex-col gap-8">
              <GisMapViewer projectId={project.id} primaryDrawingId={drawings?.[0]?.id} />

              <Card>
                <CardHeader
                  icon={<Compass />}
                  title="Orientation advisory (Vastu)"
                  description="Traditional, optional and informational. It is never part of any building-code or RERA result."
                  actions={
                    <div className="flex items-end gap-2">
                      <Field label="North angle (°)" htmlFor="north" className="w-32">
                        <Input id="north" type="number" value={northAngle} onChange={(e) => setNorthAngle(Number(e.target.value))} />
                      </Field>
                      <Button variant="secondary" onClick={runVastu} loading={vastuBusy} disabled={!drawings?.length}>
                        Analyze Orientation
                      </Button>
                    </div>
                  }
                />
                {!drawings?.length ? (
                  <p className="text-[13px] text-[var(--text-secondary)]">Upload a drawing to analyse room orientation.</p>
                ) : !vastu ? (
                  <p className="text-[13px] text-[var(--text-secondary)]">Set where north points on the drawing, then run the analysis.</p>
                ) : (
                  <>
                    {vastu.advisory_disclaimer && <Callout tone="neutral" className="mb-4">{vastu.advisory_disclaimer}</Callout>}
                    <div className="grid gap-4 @xl:grid-cols-2 @5xl:grid-cols-3">
                      {vastu.observations.map((obs, idx) => (
                        <div key={idx} className="rounded-[14px] bg-[var(--bg-panel)] p-4">
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-[14px] font-medium">{obs.room_name}</span>
                            <Badge variant="neutral">{obs.detected_sector}</Badge>
                          </div>
                          <p className="mt-1.5 text-[13px] leading-5 text-[var(--text-secondary)]">{obs.interpretation}</p>
                          {obs.optional_suggestion && (
                            <p className="mt-2 text-xs leading-5 text-[var(--text-muted)]">Optional: {obs.optional_suggestion}</p>
                          )}
                        </div>
                      ))}
                    </div>
                  </>
                )}
              </Card>
            </div>
          )}
        </ProjectRequiredGate>
      </div>
    </AppShell>
  );
}
