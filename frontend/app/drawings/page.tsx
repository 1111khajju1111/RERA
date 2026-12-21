"use client";

import React, { useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  UploadCloud,
  Layers,
  CheckCircle2,
  FileCode2,
  Ruler,
  AlertTriangle,
  SlidersHorizontal,
  ScanLine,
  FileText,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ProjectRequiredGate } from "@/components/ProjectRequiredGate";
import { ProtectedImage } from "@/components/ProtectedImage";
import { ExpertReviewPanel, type ReviewedParameter } from "@/components/ExpertReviewPanel";
import {
  Badge,
  Button,
  Card,
  CardHeader,
  Callout,
  EmptyState,
  Field,
  Input,
  PageHeader,
  Select,
  cn,
} from "@/components/ui/primitives";
import { useActiveProject } from "@/hooks/useActiveProject";
import { apiFetch } from "@/lib/api";
import { formatBytes, humanize, timeAgo } from "@/lib/format";
import { useAppStore } from "@/stores/useAppStore";
import type { DetectedObject, Drawing, DrawingLayer, UploadedFileRecord } from "@/types";

/** Values a plan drawing usually cannot show; the user supplies them (marked verified). */
const MANUAL_PARAMS: Array<{ key: string; label: string; unit: string }> = [
  { key: "building_height_m", label: "Building height (m)", unit: "m" },
  { key: "road_width_m", label: "Road width in front (m)", unit: "m" },
  { key: "dwelling_unit_area_sqm", label: "Dwelling unit area (sqm)", unit: "sqm" },
  { key: "plot_area_sqm", label: "Plot area (sqm)", unit: "sqm" },
  { key: "total_built_up_area_sqm", label: "Total built-up area (sqm)", unit: "sqm" },
  { key: "front_setback_m", label: "Front setback (m)", unit: "m" },
  { key: "staircase_width_m", label: "Staircase width (m)", unit: "m" },
  { key: "stair_tread_cm", label: "Stair tread depth (cm)", unit: "cm" },
  { key: "stair_riser_cm", label: "Stair riser height (cm)", unit: "cm" },
  { key: "corridor_width_m", label: "Corridor width (m)", unit: "m" },
  { key: "parking_spaces", label: "Parking spaces", unit: "spaces" },
  { key: "rain_water_harvesting_provided", label: "Rain water harvesting provided (1 = yes, 0 = no)", unit: "bool" },
  { key: "rera_carpet_area_disclosure_provided", label: "RERA carpet-area disclosure provided (1 = yes, 0 = no)", unit: "bool" },
];

const LAYER_CATEGORIES = ["wall", "door", "window", "boundary", "parking", "staircase", "column"];
const FORMATS = ["DXF", "PDF", "PNG", "JPG", "IFC", "SVG", "TIFF"];

type DrawingDetails = {
  drawing: Drawing & { has_original_image: boolean; has_annotated_image: boolean };
  layers: DrawingLayer[];
  detected_objects: DetectedObject[];
  rooms: Array<{ id: string; name: string; room_type?: string; area_sqm?: number | null }>;
  extracted_parameters?: ReviewedParameter[];
};

export default function DrawingsPage() {
  const { activeProject, projectId, projectsLoading } = useActiveProject();
  const pushToast = useAppStore((s) => s.pushToast);
  const queryClient = useQueryClient();
  const inputRef = useRef<HTMLInputElement>(null);

  const [selectedDrawingId, setSelectedDrawingId] = useState<string | null>(null);
  const [uploadProgress, setUploadProgress] = useState<number>(0);
  const [uploading, setUploading] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [calibPx, setCalibPx] = useState("100");
  const [calibMeters, setCalibMeters] = useState("5");
  const [paramKey, setParamKey] = useState("building_height_m");
  const [paramVal, setParamVal] = useState("12.0");
  const [paramUnit, setParamUnit] = useState("m");
  const [savingParam, setSavingParam] = useState(false);

  const { data: uploads, refetch: refetchUploads } = useQuery({
    queryKey: ["uploads", projectId],
    queryFn: () => apiFetch<UploadedFileRecord[]>(`/api/uploads/project/${projectId}`),
    enabled: Boolean(projectId),
  });

  const { data: drawings, refetch: refetchDrawings } = useQuery({
    queryKey: ["drawings", projectId],
    queryFn: () => apiFetch<Drawing[]>(`/api/drawings/project/${projectId}`),
    enabled: Boolean(projectId),
  });

  const activeDrawingId =
    (selectedDrawingId && drawings?.some((d) => d.id === selectedDrawingId) ? selectedDrawingId : null) ||
    drawings?.[0]?.id ||
    null;

  const { data: details, refetch: refetchDetails } = useQuery({
    queryKey: ["drawing-details", activeDrawingId],
    queryFn: () => apiFetch<DrawingDetails>(`/api/drawings/${activeDrawingId}/details`),
    enabled: Boolean(activeDrawingId),
  });

  const refreshProjectData = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: ["project", projectId] }),
      queryClient.invalidateQueries({ queryKey: ["projects-all"] }),
      queryClient.invalidateQueries({ queryKey: ["activity", projectId] }),
      queryClient.invalidateQueries({ queryKey: ["compliance-runs", projectId] }),
    ]);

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
      await apiFetch(`/api/uploads/project/${projectId}`, { method: "POST", body: fd });
      setUploadProgress(100);
      pushToast({ title: "Drawing Uploaded & Parsed", description: file.name, variant: "success" });
      await Promise.all([refetchUploads(), refetchDrawings(), refreshProjectData()]);
    } catch (err) {
      pushToast({
        title: "Upload Validation Error",
        description: err instanceof Error ? err.message : "Invalid file",
        variant: "error",
      });
    } finally {
      setUploading(false);
      setTimeout(() => setUploadProgress(0), 800);
      if (inputRef.current) inputRef.current.value = "";
    }
  };

  const updateLayer = async (layerId: string, patch: { mapped_category?: string; is_visible?: boolean }) => {
    if (!activeDrawingId) return;
    await apiFetch(`/api/cad/${activeDrawingId}/layers`, {
      method: "PUT",
      body: JSON.stringify({ mappings: [{ layer_id: layerId, ...patch }] }),
    });
    await Promise.all([
      refetchDetails(),
      refetchDrawings(),
      queryClient.invalidateQueries({ queryKey: ["scene3d", activeDrawingId] }),
    ]);
    if (patch.mapped_category !== undefined) {
      pushToast({ title: "CAD Layer Remapped", description: "Re-extracted geometry with updated layer semantics.", variant: "success" });
    }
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
      body: JSON.stringify({ pixel_distance: parseFloat(calibPx), known_meters: parseFloat(calibMeters) }),
    });
    await Promise.all([refetchDetails(), refetchDrawings()]);
    pushToast({ title: "Scale Calibrated", variant: "success" });
  };

  const handleUpsertParameter = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!projectId) return;
    setSavingParam(true);
    try {
      await apiFetch(`/api/extraction/project/${projectId}/parameters`, {
        method: "POST",
        body: JSON.stringify({
          parameter_key: paramKey,
          value_numeric: parseFloat(paramVal),
          unit: paramUnit,
          is_verified: true,
        }),
      });
      pushToast({ title: "Parameter Saved", description: `${paramKey} = ${paramVal} ${paramUnit}`, variant: "success" });
      await Promise.all([refetchDetails(), refreshProjectData()]);
    } catch (err) {
      pushToast({ title: "Could not save the value", description: err instanceof Error ? err.message : "", variant: "error" });
    } finally {
      setSavingParam(false);
    }
  };

  return (
    <AppShell>
      <div className="flex flex-col gap-8">
        <PageHeader
          title="Drawings"
          icon={<FileCode2 />}
          subtitle="Upload building plans, map CAD layers, calibrate scale and check every measurement read from the drawing."
          badge={activeProject && <Badge variant="neutral">{activeProject.name}</Badge>}
        />

        <ProjectRequiredGate loading={projectsLoading} project={activeProject}>
          {() => (
            <div className="flex flex-col gap-6">
              {/* Upload + history */}
              <div className="grid items-start gap-6 @5xl:grid-cols-12">
                <Card className="@5xl:col-span-7">
                  <CardHeader title="Upload a plan" description="One file at a time. DXF gives the most accurate measurements." />
                  <label
                    onDragOver={(e) => {
                      e.preventDefault();
                      setDragging(true);
                    }}
                    onDragLeave={() => setDragging(false)}
                    onDrop={(e) => {
                      e.preventDefault();
                      setDragging(false);
                      const f = e.dataTransfer.files?.[0];
                      if (f) handleUpload(f);
                    }}
                    className={cn(
                      "flex cursor-pointer flex-col items-center justify-center rounded-[16px] border-2 border-dashed px-6 py-12 text-center transition-colors",
                      dragging
                        ? "border-[var(--accent-primary)] bg-[var(--accent-soft)]"
                        : "border-[var(--border-strong)] bg-[var(--bg-panel)] hover:border-[var(--accent-primary)]/60"
                    )}
                  >
                    <span className="flex h-14 w-14 items-center justify-center rounded-full bg-[var(--bg-surface)] text-[var(--accent-primary)] shadow-[var(--shadow-card)]">
                      <UploadCloud className="h-6 w-6" />
                    </span>
                    <span className="mt-4 text-[15px] font-semibold tracking-[-0.015em]">
                      {uploading ? "Uploading & Parsing Drawing..." : "Drop a drawing here, or click to browse"}
                    </span>
                    <span className="mt-1 text-[13px] text-[var(--text-secondary)]">Files up to your server’s upload limit · DWG is read with limits</span>
                    <div className="mt-5 flex flex-wrap justify-center gap-1.5">
                      {FORMATS.map((fmt) => (
                        <span key={fmt} className="rounded-full bg-[var(--bg-surface)] px-2.5 py-0.5 text-[11px] font-medium text-[var(--text-secondary)] shadow-[var(--shadow-card)]">
                          {fmt}
                        </span>
                      ))}
                    </div>
                    <input
                      ref={inputRef}
                      type="file"
                      accept=".dxf,.pdf,.png,.jpg,.jpeg,.ifc,.svg,.tiff,.tif,.dwg"
                      className="hidden"
                      data-testid="drawing-file-input"
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        if (f) handleUpload(f);
                      }}
                    />
                  </label>

                  {uploadProgress > 0 && (
                    <div className="mt-5" aria-live="polite">
                      <div className="mb-1.5 flex justify-between text-xs text-[var(--text-secondary)]">
                        <span>{uploadProgress < 100 ? "Reading drawing" : "Done"}</span>
                        <span className="tabular-nums">{uploadProgress}%</span>
                      </div>
                      <div className="h-1.5 overflow-hidden rounded-full bg-[var(--fill-secondary)]">
                        <div
                          className="h-full rounded-full bg-[var(--accent-primary)] transition-all duration-500"
                          style={{ width: `${uploadProgress}%` }}
                        />
                      </div>
                    </div>
                  )}
                </Card>

                <Card className="@5xl:col-span-5" padding="none">
                  <div className="px-6 pt-6 sm:px-7 sm:pt-7">
                    <CardHeader title="Upload history" description={`${uploads?.length ?? 0} file${uploads?.length === 1 ? "" : "s"} in this project`} className="mb-3" />
                  </div>
                  {!uploads?.length ? (
                    <p className="px-6 pb-7 text-[13px] text-[var(--text-secondary)] sm:px-7">No files uploaded to this project yet.</p>
                  ) : (
                    <ul className="max-h-[340px] divide-y divide-[var(--border-subtle)] overflow-y-auto border-t border-[var(--border-subtle)]">
                      {uploads.map((u) => (
                        <li key={u.id} className="px-6 py-3.5 sm:px-7">
                          <div className="flex items-center gap-3">
                            <FileText className="h-4 w-4 shrink-0 text-[var(--text-muted)]" />
                            <span className="min-w-0 flex-1 truncate text-[13.5px] font-medium">{u.original_filename}</span>
                            <Badge variant={u.processing_status === "COMPLETED" ? "pass" : u.processing_status === "FAILED" ? "fail" : "review"}>
                              {humanize(u.processing_status)}
                            </Badge>
                          </div>
                          <p className="mt-1 pl-7 text-xs text-[var(--text-muted)]">
                            {u.file_extension.toUpperCase()} · {formatBytes(u.file_size_bytes)} · extraction {humanize(u.extraction_status).toLowerCase()} · {timeAgo(u.created_at)}
                          </p>
                          {u.error_message && <p className="mt-1 pl-7 text-xs text-[var(--status-fail)]">{u.error_message}</p>}
                          {u.warnings?.length > 0 && (
                            <p className="mt-1 flex gap-1.5 pl-7 text-xs text-[var(--status-review)]">
                              <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0" />
                              {u.warnings.join(" ")}
                            </p>
                          )}
                        </li>
                      ))}
                    </ul>
                  )}
                </Card>
              </div>

              {/* Drawing detail */}
              {!drawings?.length ? (
                <EmptyState
                  icon={<FileCode2 />}
                  title="No parsed drawings"
                  description="Upload a DXF, PDF, image or IFC plan above to inspect its layers, measurements and recognised elements."
                />
              ) : (
                <>
                  <div className="flex flex-col gap-3 @xl:flex-row @xl:items-end @xl:justify-between">
                    <div>
                      <h2 className="text-[21px] font-semibold tracking-[-0.025em]">{details?.drawing.title ?? "Drawing"}</h2>
                      {details && (
                        <div className="mt-2 flex flex-wrap gap-2">
                          <Badge variant="neutral">Units: {details.drawing.units}</Badge>
                          <Badge variant={details.drawing.is_calibrated ? "pass" : "review"}>
                            {details.drawing.is_calibrated ? "Calibrated" : "Uncalibrated"}
                          </Badge>
                          <Badge variant="neutral">{details.detected_objects.length} objects</Badge>
                          <Badge variant="neutral">{details.rooms.length} rooms</Badge>
                          <Badge variant="neutral">{details.layers.length} layers</Badge>
                        </div>
                      )}
                    </div>
                    {drawings.length > 1 && (
                      <Select aria-label="Choose drawing" value={activeDrawingId || ""} onChange={(e) => setSelectedDrawingId(e.target.value)} className="w-full @xl:w-72">
                        {drawings.map((d) => (
                          <option key={d.id} value={d.id}>
                            {d.title} ({d.source_format.toUpperCase()})
                          </option>
                        ))}
                      </Select>
                    )}
                  </div>

                  {details && !details.drawing.is_calibrated && (
                    <Card>
                      <CardHeader icon={<Ruler />} title="Calibrate the scale" description="Tell us how many pixels equal a known length so every measurement is in metres." />
                      <div className="flex flex-wrap items-end gap-3">
                        <Field label="Pixels" htmlFor="cal-px" className="w-32">
                          <Input id="cal-px" value={calibPx} onChange={(e) => setCalibPx(e.target.value)} inputMode="decimal" />
                        </Field>
                        <span className="pb-2.5 text-[var(--text-muted)]">=</span>
                        <Field label="Metres" htmlFor="cal-m" className="w-32">
                          <Input id="cal-m" value={calibMeters} onChange={(e) => setCalibMeters(e.target.value)} inputMode="decimal" />
                        </Field>
                        <Button onClick={handleCalibrate}>Apply Scale</Button>
                      </div>
                    </Card>
                  )}

                  <div className="grid items-start gap-6 @5xl:grid-cols-12">
                    {/* Layers */}
                    <Card className="@5xl:col-span-7" padding="none">
                      <div className="px-6 pt-6 sm:px-7 sm:pt-7">
                        <CardHeader icon={<Layers />} title="CAD layer mapping" description="Tell the extractor what each layer contains. Changes re-extract the geometry." className="mb-4" />
                      </div>
                      <div className="max-h-[420px] overflow-auto border-t border-[var(--border-subtle)]">
                        <table className="data-table">
                          <thead>
                            <tr>
                              <th>Layer</th>
                              <th className="text-right">Entities</th>
                              <th>Category</th>
                              <th className="text-center">Visible</th>
                            </tr>
                          </thead>
                          <tbody>
                            {details?.layers.map((l) => (
                              <tr key={l.id}>
                                <td className="font-mono text-[12.5px]">{l.layer_name}</td>
                                <td className="text-right tabular-nums">{l.entity_count}</td>
                                <td>
                                  <Select
                                    aria-label={`Category for layer ${l.layer_name}`}
                                    value={l.mapped_category || ""}
                                    onChange={(e) => updateLayer(l.id, { mapped_category: e.target.value })}
                                    className="h-8 text-[13px]"
                                  >
                                    <option value="">Unmapped</option>
                                    {LAYER_CATEGORIES.map((c) => (
                                      <option key={c} value={c}>{c}</option>
                                    ))}
                                  </Select>
                                </td>
                                <td className="text-center">
                                  <input
                                    type="checkbox"
                                    aria-label={`Show layer ${l.layer_name}`}
                                    checked={l.is_visible}
                                    onChange={(e) => updateLayer(l.id, { is_visible: e.target.checked })}
                                    className="h-4 w-4 cursor-pointer"
                                  />
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </Card>

                    {/* Manual values */}
                    <Card className="@5xl:col-span-5">
                      <CardHeader
                        icon={<SlidersHorizontal />}
                        title="Add a known value"
                        description="Some values never appear on a plan. Values you enter here are marked as verified."
                      />
                      <form onSubmit={handleUpsertParameter} className="flex flex-col gap-4">
                        <Field label="Measurement" htmlFor="param-key">
                          <Select
                            id="param-key"
                            value={paramKey}
                            aria-label="Which value to supply"
                            onChange={(e) => {
                              setParamKey(e.target.value);
                              const u = MANUAL_PARAMS.find((m) => m.key === e.target.value)?.unit;
                              if (u !== undefined) setParamUnit(u);
                            }}
                            className="w-full"
                          >
                            {MANUAL_PARAMS.map((m) => (
                              <option key={m.key} value={m.key}>{m.label}</option>
                            ))}
                          </Select>
                        </Field>
                        <div className="grid grid-cols-2 gap-4">
                          <Field label="Value" htmlFor="param-val">
                            <Input id="param-val" type="number" step="0.01" aria-label="Value to supply" value={paramVal} onChange={(e) => setParamVal(e.target.value)} />
                          </Field>
                          <Field label="Unit" htmlFor="param-unit">
                            <Input id="param-unit" value={paramUnit} onChange={(e) => setParamUnit(e.target.value)} aria-label="Unit of the value" placeholder="unit" />
                          </Field>
                        </div>
                        <Button type="submit" loading={savingParam} className="self-start">
                          Save Parameter
                        </Button>
                      </form>
                    </Card>
                  </div>

                  {details && projectId && (
                    <ExpertReviewPanel
                      projectId={projectId}
                      parameters={details.extracted_parameters || []}
                      onChanged={() => {
                        void refetchDetails();
                        void refreshProjectData();
                      }}
                    />
                  )}

                  {details && (details.drawing.has_original_image || details.drawing.has_annotated_image) && (
                    <Card>
                      <CardHeader icon={<ScanLine />} title="Image recognition" description="The original plan beside what computer vision detected." />
                      <div className="grid gap-5 @2xl:grid-cols-2">
                        <figure>
                          <ProtectedImage
                            path={`/api/drawings/${activeDrawingId}/image/original`}
                            alt="Original Plan"
                            className="max-h-80 w-full rounded-[12px] bg-[var(--bg-panel)] object-contain"
                          />
                          <figcaption className="mt-2 text-xs text-[var(--text-muted)]">Original plan</figcaption>
                        </figure>
                        <figure>
                          <ProtectedImage
                            path={`/api/drawings/${activeDrawingId}/image/annotated`}
                            alt="Annotated Plan"
                            className="max-h-80 w-full rounded-[12px] bg-[var(--bg-panel)] object-contain"
                          />
                          <figcaption className="mt-2 text-xs text-[var(--text-muted)]">Detected walls and text regions</figcaption>
                        </figure>
                      </div>
                    </Card>
                  )}

                  {details && details.detected_objects.length > 0 && (
                    <Card padding="none" className="overflow-hidden">
                      <div className="px-6 pt-6 sm:px-7 sm:pt-7">
                        <CardHeader
                          title="Recognised elements"
                          description={`${details.detected_objects.length} elements found. Verify the ones you have checked on the drawing.`}
                          className="mb-4"
                        />
                      </div>
                      <div className="max-h-[480px] overflow-auto border-t border-[var(--border-subtle)]">
                        <table className="data-table">
                          <thead>
                            <tr>
                              <th>Type</th>
                              <th>Label</th>
                              <th>Pipeline</th>
                              <th className="text-right">Confidence</th>
                              <th>Status</th>
                              <th className="text-right">Verify</th>
                            </tr>
                          </thead>
                          <tbody>
                            {details.detected_objects.slice(0, 60).map((o) => (
                              <tr key={o.id}>
                                <td className="font-medium capitalize">{o.object_type.replace(/_/g, " ")}</td>
                                <td className="text-[var(--text-secondary)]">{o.label || "—"}</td>
                                <td className="text-[var(--text-secondary)]">{o.pipeline_source}</td>
                                <td className="text-right tabular-nums">{(o.confidence * 100).toFixed(0)}%</td>
                                <td>
                                  <Badge variant={o.recognition_status === "VERIFIED" ? "pass" : "review"}>{humanize(o.recognition_status)}</Badge>
                                </td>
                                <td className="text-right">
                                  {o.manually_verified ? (
                                    <span className="inline-flex items-center gap-1 text-xs text-[var(--status-pass)]">
                                      <CheckCircle2 className="h-3.5 w-3.5" /> Verified
                                    </span>
                                  ) : (
                                    <Button size="sm" variant="secondary" onClick={() => handleVerifyObject(o.id)}>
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

                  {details?.drawing.warnings?.length ? (
                    <Callout tone="warning" title="Extraction notes">
                      {details.drawing.warnings.join(" ")}
                    </Callout>
                  ) : null}
                </>
              )}
            </div>
          )}
        </ProjectRequiredGate>
      </div>
    </AppShell>
  );
}
