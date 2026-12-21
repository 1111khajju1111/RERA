"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { UploadCloud, Layers, CheckCircle2, FileCode2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ProjectRequiredGate } from "@/components/ProjectRequiredGate";
import { ProtectedImage } from "@/components/ProtectedImage";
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
import type {
  DetectedObject,
  Drawing,
  DrawingLayer,
  UploadedFileRecord,
} from "@/types";

export default function DrawingsPage() {
  const { activeProject, projectId, projectsLoading } = useActiveProject();
  const pushToast = useAppStore((s) => s.pushToast);

  const [selectedDrawingId, setSelectedDrawingId] = useState<string | null>(
    null
  );
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [uploading, setUploading] = useState(false);
  const [calibPx, setCalibPx] = useState("100");
  const [calibMeters, setCalibMeters] = useState("5");

  const { data: uploads, refetch: refetchUploads } = useQuery({
    queryKey: ["uploads", projectId],
    queryFn: () =>
      apiFetch<UploadedFileRecord[]>(`/api/uploads/project/${projectId}`),
    enabled: Boolean(projectId),
  });

  const { data: drawings, refetch: refetchDrawings } = useQuery({
    queryKey: ["drawings", projectId],
    queryFn: () => apiFetch<Drawing[]>(`/api/drawings/project/${projectId}`),
    enabled: Boolean(projectId),
  });

  const activeDrawingId = selectedDrawingId || drawings?.[0]?.id || null;

  const { data: details, refetch: refetchDetails } = useQuery({
    queryKey: ["drawing-details", activeDrawingId],
    queryFn: () =>
      apiFetch<{
        drawing: Drawing & {
          has_original_image: boolean;
          has_annotated_image: boolean;
        };
        layers: DrawingLayer[];
        detected_objects: DetectedObject[];
        rooms: Array<{ id: string; name: string }>;
      }>(`/api/drawings/${activeDrawingId}/details`),
    enabled: Boolean(activeDrawingId),
  });

  const handleUpload = async (file: File) => {
    if (!projectId) return;
    setUploading(true);
    setUploadProgress(25);
    const fd = new FormData();
    fd.append("file", file);
    fd.append("drawing_category", "floor_plan");
    fd.append("floor_label", "Ground Floor");
    fd.append("process_sync", "true");
    try {
      setUploadProgress(65);
      await apiFetch(`/api/uploads/project/${projectId}`, {
        method: "POST",
        body: fd,
      });
      setUploadProgress(100);
      pushToast({
        title: "Drawing Uploaded & Parsed",
        description: file.name,
        variant: "success",
      });
      await Promise.all([refetchUploads(), refetchDrawings()]);
    } catch (err) {
      pushToast({
        title: "Upload Validation Error",
        description: err instanceof Error ? err.message : "Invalid file",
        variant: "error",
      });
    } finally {
      setUploading(false);
      setTimeout(() => setUploadProgress(0), 800);
    }
  };

  const handleLayerChange = async (
    layerId: string,
    mapped_category: string
  ) => {
    if (!activeDrawingId) return;
    await apiFetch(`/api/cad/${activeDrawingId}/layers`, {
      method: "PUT",
      body: JSON.stringify({
        mappings: [{ layer_id: layerId, mapped_category }],
      }),
    });
    await Promise.all([refetchDetails(), refetchDrawings()]);
    pushToast({ title: "CAD Layer Remapped", variant: "success" });
  };

  const handleVerifyObject = async (objId: string) => {
    await apiFetch(`/api/objects/${objId}`, {
      method: "PATCH",
      body: JSON.stringify({ manually_verified: true }),
    });
    await refetchDetails();
    pushToast({ title: "Object Verified", variant: "success" });
  };

  const handleCalibrate = async () => {
    if (!activeDrawingId) return;
    await apiFetch(`/api/drawings/${activeDrawingId}/calibrate`, {
      method: "POST",
      body: JSON.stringify({
        pixel_distance: parseFloat(calibPx),
        known_meters: parseFloat(calibMeters),
      }),
    });
    await Promise.all([refetchDetails(), refetchDrawings()]);
    pushToast({ title: "Scale Calibrated", variant: "success" });
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <PageHeader
          title="Building Plan Upload & CAD Intelligence"
          subtitle="Upload DXF, PDF, Raster, SVG, or IFC drawings and configure CAD layer semantics"
          badge={
            activeProject && (
              <Badge variant="info">{activeProject.name}</Badge>
            )
          }
        />

        <ProjectRequiredGate loading={projectsLoading} project={activeProject}>
          {() => (
            <div className="space-y-6">
              <div className="grid gap-6 lg:grid-cols-12">
                {/* Upload Zone & History */}
                <Card className="lg:col-span-5 space-y-4">
                  <h2 className="text-sm font-semibold">Drag &amp; Drop Plan</h2>
                  <label
                    onDragOver={(e) => e.preventDefault()}
                    onDrop={(e) => {
                      e.preventDefault();
                      const f = e.dataTransfer.files?.[0];
                      if (f) handleUpload(f);
                    }}
                    className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-[var(--border-strong)] bg-[var(--bg-panel)] p-8 text-center transition hover:border-[var(--accent-primary)]"
                  >
                    <UploadCloud className="mb-3 h-10 w-10 text-[var(--accent-primary)]" />
                    <span className="text-sm font-semibold">
                      {uploading
                        ? "Uploading & Parsing Drawing..."
                        : "Drop drawing file or click to browse"}
                    </span>
                    <div className="mt-3 flex flex-wrap justify-center gap-1.5">
                      {["DXF", "PDF", "PNG", "JPG", "IFC", "SVG", "TIFF"].map(
                        (fmt) => (
                          <Badge key={fmt} variant="neutral">
                            {fmt}
                          </Badge>
                        )
                      )}
                    </div>
                    <input
                      type="file"
                      accept=".dxf,.pdf,.png,.jpg,.jpeg,.ifc,.svg,.tiff,.tif,.dwg"
                      className="hidden"
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        if (f) handleUpload(f);
                      }}
                    />
                  </label>

                  {uploadProgress > 0 && (
                    <div className="space-y-1">
                      <div className="flex justify-between text-[11px] text-[var(--text-secondary)]">
                        <span>Processing Pipeline</span>
                        <span>{uploadProgress}%</span>
                      </div>
                      <div className="h-2 overflow-hidden rounded-full bg-[var(--bg-panel)]">
                        <div
                          className="h-full bg-[var(--accent-primary)] transition-all duration-300"
                          style={{ width: `${uploadProgress}%` }}
                        />
                      </div>
                    </div>
                  )}

                  <div className="space-y-2">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                      Upload History ({uploads?.length ?? 0})
                    </h3>
                    {!uploads?.length ? (
                      <p className="text-xs text-[var(--text-secondary)]">
                        No files uploaded to this project yet.
                      </p>
                    ) : (
                      <div className="max-h-72 space-y-2 overflow-y-auto">
                        {uploads.map((u) => (
                          <div key={u.id} className="surface-panel p-3 text-xs">
                            <div className="flex items-center justify-between gap-2">
                              <span className="truncate font-semibold">
                                {u.original_filename}
                              </span>
                              <Badge
                                variant={
                                  u.processing_status === "COMPLETED"
                                    ? "pass"
                                    : u.processing_status === "FAILED"
                                      ? "fail"
                                      : "review"
                                }
                              >
                                {u.processing_status}
                              </Badge>
                            </div>
                            <div className="mt-1 text-[11px] text-[var(--text-secondary)]">
                              {(u.file_size_bytes / 1024).toFixed(1)} KB •
                              Extraction: {u.extraction_status}
                            </div>
                            {u.error_message && (
                              <div className="mt-1 text-[11px] text-[var(--status-fail)]">
                                {u.error_message}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </Card>

                {/* Layer Mapping & Extraction Details */}
                <Card className="lg:col-span-7 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Layers className="h-4 w-4 text-[var(--accent-primary)]" />
                      <h2 className="text-sm font-semibold">
                        CAD Layer Mapping &amp; Calibration
                      </h2>
                    </div>
                    {drawings && drawings.length > 0 && (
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
                    )}
                  </div>

                  {!details ? (
                    <EmptyState
                      icon={<FileCode2 className="h-5 w-5" />}
                      title="No Parsed Drawings"
                      description="Upload a DXF, PDF, or raster floor plan on the left to inspect extracted layers and objects."
                    />
                  ) : (
                    <>
                      <div className="flex flex-wrap gap-2">
                        <Badge variant="info">
                          Units: {details.drawing.units}
                        </Badge>
                        <Badge
                          variant={
                            details.drawing.is_calibrated ? "pass" : "review"
                          }
                        >
                          {details.drawing.is_calibrated
                            ? "Calibrated"
                            : "Uncalibrated"}
                        </Badge>
                        <Badge variant="neutral">
                          Objects: {details.detected_objects.length}
                        </Badge>
                        <Badge variant="neutral">
                          Rooms: {details.rooms.length}
                        </Badge>
                      </div>

                      {!details.drawing.is_calibrated && (
                        <div className="surface-panel flex flex-wrap items-center gap-2 p-3 text-xs">
                          <span className="font-semibold text-[var(--status-review)]">
                            Scale Calibration:
                          </span>
                          <Input
                            className="w-24"
                            value={calibPx}
                            onChange={(e) => setCalibPx(e.target.value)}
                          />
                          <span>px =</span>
                          <Input
                            className="w-20"
                            value={calibMeters}
                            onChange={(e) => setCalibMeters(e.target.value)}
                          />
                          <span>m</span>
                          <Button size="sm" onClick={handleCalibrate}>
                            Apply Scale
                          </Button>
                        </div>
                      )}

                      <div className="max-h-64 overflow-y-auto">
                        <table className="w-full text-left text-xs">
                          <thead>
                            <tr className="border-b border-[var(--border-subtle)] text-[var(--text-muted)]">
                              <th className="py-2">Layer</th>
                              <th className="py-2">Entities</th>
                              <th className="py-2">Semantic Category</th>
                            </tr>
                          </thead>
                          <tbody>
                            {details.layers.map((l) => (
                              <tr
                                key={l.id}
                                className="border-b border-[var(--border-subtle)]/40"
                              >
                                <td className="py-2 font-mono">
                                  {l.layer_name}
                                </td>
                                <td className="py-2">{l.entity_count}</td>
                                <td className="py-2">
                                  <Select
                                    value={l.mapped_category || ""}
                                    onChange={(e) =>
                                      handleLayerChange(l.id, e.target.value)
                                    }
                                    className="py-1 text-xs"
                                  >
                                    <option value="">Unmapped</option>
                                    <option value="wall">wall</option>
                                    <option value="door">door</option>
                                    <option value="window">window</option>
                                    <option value="boundary">boundary</option>
                                    <option value="parking">parking</option>
                                    <option value="staircase">staircase</option>
                                    <option value="column">column</option>
                                  </Select>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>

                      {(details.drawing.has_original_image ||
                        details.drawing.has_annotated_image) && (
                        <div className="grid gap-4 sm:grid-cols-2">
                          <div>
                            <div className="mb-1 text-xs font-medium">
                              Original Plan
                            </div>
                            <ProtectedImage
                              path={`/api/drawings/${activeDrawingId}/image/original`}
                              alt="Original Plan"
                              className="max-h-56 w-full rounded border border-[var(--border-subtle)] object-contain"
                            />
                          </div>
                          <div>
                            <div className="mb-1 text-xs font-medium">
                              CV Annotated Plan
                            </div>
                            <ProtectedImage
                              path={`/api/drawings/${activeDrawingId}/image/annotated`}
                              alt="Annotated Plan"
                              className="max-h-56 w-full rounded border border-[var(--border-subtle)] object-contain"
                            />
                          </div>
                        </div>
                      )}
                    </>
                  )}
                </Card>
              </div>

              {details && details.detected_objects.length > 0 && (
                <Card>
                  <h3 className="mb-3 text-sm font-semibold">
                    Detected Architectural Elements &amp; Verification
                  </h3>
                  <div className="max-h-72 overflow-y-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-[var(--border-subtle)] text-[var(--text-muted)]">
                          <th className="py-2">Type</th>
                          <th className="py-2">Label</th>
                          <th className="py-2">Pipeline</th>
                          <th className="py-2">Confidence</th>
                          <th className="py-2">Status</th>
                          <th className="py-2">Verify</th>
                        </tr>
                      </thead>
                      <tbody>
                        {details.detected_objects.slice(0, 50).map((o) => (
                          <tr
                            key={o.id}
                            className="border-b border-[var(--border-subtle)]/40"
                          >
                            <td className="py-2 font-medium">{o.object_type}</td>
                            <td className="py-2">{o.label || "-"}</td>
                            <td className="py-2">{o.pipeline_source}</td>
                            <td className="py-2">
                              {(o.confidence * 100).toFixed(0)}%
                            </td>
                            <td className="py-2">
                              <Badge
                                variant={
                                  o.recognition_status === "VERIFIED"
                                    ? "pass"
                                    : "review"
                                }
                              >
                                {o.recognition_status}
                              </Badge>
                            </td>
                            <td className="py-2">
                              {!o.manually_verified && (
                                <Button
                                  size="sm"
                                  variant="ghost"
                                  onClick={() => handleVerifyObject(o.id)}
                                >
                                  <CheckCircle2 className="h-3.5 w-3.5 text-[var(--status-pass)]" />
                                  Verify
                                </Button>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </Card>
              )}
            </div>
          )}
        </ProjectRequiredGate>
      </div>
    </AppShell>
  );
}
