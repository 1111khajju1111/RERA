"use client";

import React, { useEffect, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  UploadCloud,
  Layers,
  Box,
  ShieldCheck,
  Wrench,
  MapPin,
  FileDown,
  Compass,
  Play,
  CheckCircle2,
  Eye,
  Clock,
  Sparkles,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EngineControlsPanel } from "@/components/EngineControlsPanel";
import { ProtectedImage } from "@/components/ProtectedImage";
import { Badge, StatusBadge, CoverageBadge, Button, Card, Input, Skeleton } from "@/components/ui/primitives";
import { Plan2DViewer } from "@/features/viewer2d/Plan2DViewer";
import {
  Building3DViewer,
  type Scene3DData,
} from "@/features/viewer3d/Building3DViewer";
import { GisMapViewer } from "@/features/gis/GisMapViewer";
import { ChatAndCorrectionsTab } from "@/features/workspace/ChatAndCorrectionsTab";
import { API_BASE_URL, apiFetch, downloadProtectedFile } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import { WorkflowStepper, type WorkflowStep } from "@/components/WorkflowStepper";
import { DecisionTrace, type TraceEntry } from "@/components/DecisionTrace";
import { ExpertReviewPanel, ThresholdConfirm, type ReviewedParameter } from "@/components/ExpertReviewPanel";
import type {
  ComplianceFinding,
  DetectedObject,
  Drawing,
  DrawingLayer,
  Project,
  ProjectSettings,
  UploadedFileRecord,
} from "@/types";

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

type TabId =
  | "cad"
  | "viewer"
  | "compliance"
  | "corrections"
  | "gis"
  | "reports";

export default function ProjectWorkspacePage() {
  const params = useParams<{ id: string }>();
  const projectId = params.id;
  const router = useRouter();
  const queryClient = useQueryClient();
  const {
    _hasHydrated,
    token,
    setActiveProjectId,
    highlightedObjectId,
    setHighlight,
    pushToast,
  } = useAppStore();

  const [activeTab, setActiveTab] = useState<TabId>("cad");
  const [selectedDrawingId, setSelectedDrawingId] = useState<string | null>(
    null
  );
  const [uploading, setUploading] = useState(false);
  const [wallHeightInput, setWallHeightInput] = useState("");
  const [slabThickInput, setSlabThickInput] = useState("");
  const [paramKey, setParamKey] = useState("building_height_m");
  const [paramVal, setParamVal] = useState("12.0");
  const [paramUnit, setParamUnit] = useState("m");
  const [calibPx, setCalibPx] = useState("100");
  const [calibMeters, setCalibMeters] = useState("5");
  const [northAngle, setNorthAngle] = useState(0);
  const [vastuRes, setVastuRes] = useState<{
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
  } | null>(null);
  const [runningCompliance, setRunningCompliance] = useState(false);
  const [disabledBanner, setDisabledBanner] = useState<string | null>(null);

  useEffect(() => {
    if (!_hasHydrated) return;
    if (!token) {
      router.push("/login");
      return;
    }
    setActiveProjectId(projectId);
  }, [_hasHydrated, token, projectId, router, setActiveProjectId]);

  const {
    data: project,
    isLoading: projLoading,
    refetch: refetchProject,
  } = useQuery({
    queryKey: ["project", projectId],
    queryFn: () => apiFetch<Project>(`/api/projects/${projectId}`),
    enabled: Boolean(token && projectId),
  });

  const { data: uploads, refetch: refetchUploads } = useQuery({
    queryKey: ["uploads", projectId],
    queryFn: () =>
      apiFetch<UploadedFileRecord[]>(`/api/uploads/project/${projectId}`),
    enabled: Boolean(token && projectId),
  });

  const { data: drawings, refetch: refetchDrawings } = useQuery({
    queryKey: ["drawings", projectId],
    queryFn: () => apiFetch<Drawing[]>(`/api/drawings/project/${projectId}`),
    enabled: Boolean(token && projectId),
  });

  const activeDrawingId = selectedDrawingId || drawings?.[0]?.id || null;

  const { data: drawingDetails, refetch: refetchDetails } = useQuery({
    queryKey: ["drawing-details", activeDrawingId],
    queryFn: () =>
      apiFetch<{
        drawing: Drawing & {
          has_original_image: boolean;
          has_annotated_image: boolean;
        };
        layers: DrawingLayer[];
        geometries: Array<{
          id: string;
          entity_type: string;
          layer_name?: string | null;
          coordinates: Record<string, unknown>;
        }>;
        detected_objects: DetectedObject[];
        rooms: Array<{
          id: string;
          name: string;
          room_type: string;
          area_sqm?: number | null;
          width_m?: number | null;
          length_m?: number | null;
          confidence: number;
          is_verified: boolean;
        }>;
      }>(`/api/drawings/${activeDrawingId}/details`),
    enabled: Boolean(token && activeDrawingId),
  });

  const { data: scene3d, refetch: refetchScene } = useQuery({
    queryKey: ["scene3d", activeDrawingId, wallHeightInput, slabThickInput],
    queryFn: () =>
      apiFetch<Scene3DData>(`/api/drawings/${activeDrawingId}/3d-scene`, {
        method: "POST",
        body: JSON.stringify({
          wall_height_m: wallHeightInput ? parseFloat(wallHeightInput) : null,
          slab_thickness_m: slabThickInput ? parseFloat(slabThickInput) : null,
        }),
      }),
    enabled: Boolean(token && activeDrawingId),
  });

  const { data: runs, refetch: refetchRuns } = useQuery({
    queryKey: ["compliance-runs", projectId],
    queryFn: () =>
      apiFetch<
        Array<{
          id: string;
          jurisdiction: string;
          rule_engine_enabled: boolean;
          rag_enabled: boolean;
          total_rules: number;
          passed_count: number;
          failed_count: number;
          not_detected_count: number;
          needs_review_count: number;
          executed_at: string;
          findings: ComplianceFinding[];
        }>
      >(`/api/compliance/project/${projectId}/runs`),
    enabled: Boolean(token && projectId),
  });

  const { data: correctionsList } = useQuery({
    queryKey: ["corrections", projectId],
    queryFn: () => apiFetch<Array<{ id: string; status: string }>>(`/api/corrections/project/${projectId}`),
    enabled: Boolean(token && projectId),
  });

  const { data: reports, refetch: refetchReports } = useQuery({
    queryKey: ["reports", projectId],
    queryFn: () =>
      apiFetch<
        Array<{
          id: string;
          report_format: string;
          file_name: string;
          download_url: string;
          created_at: string;
        }>
      >(`/api/reports/project/${projectId}`),
    enabled: Boolean(token && projectId),
  });

  const { data: activity, refetch: refetchActivity } = useQuery({
    queryKey: ["activity", projectId],
    queryFn: () =>
      apiFetch<
        Array<{
          id: string;
          action_type: string;
          description: string;
          created_at: string;
        }>
      >(`/api/activity/project/${projectId}`),
    enabled: Boolean(token && projectId),
  });

  const handleFileUpload = async (file: File) => {
    setUploading(true);
    const fd = new FormData();
    fd.append("file", file);
    fd.append("drawing_category", "floor_plan");
    fd.append("floor_label", "Ground Floor");
    fd.append("process_sync", "true");
    try {
      await apiFetch(`/api/uploads/project/${projectId}`, {
        method: "POST",
        body: fd,
      });
      pushToast({
        title: "Drawing Uploaded & Parsed",
        description: file.name,
        variant: "success",
      });
      await Promise.all([
        refetchUploads(),
        refetchDrawings(),
        refetchProject(),
        refetchActivity(),
      ]);
    } catch (err) {
      pushToast({
        title: "Upload Failed",
        description: err instanceof Error ? err.message : "Invalid file",
        variant: "error",
      });
    } finally {
      setUploading(false);
    }
  };

  const handleLoadSample = async (variant: "compliant" | "noncompliant") => {
    try {
      await apiFetch(
        `/api/projects/${projectId}/load-sample-demo?variant=${variant}`,
        { method: "POST" }
      );
      pushToast({
        title: `Loaded ${variant} sample DXF`,
        variant: "success",
      });
      await Promise.all([
        refetchUploads(),
        refetchDrawings(),
        refetchProject(),
        refetchActivity(),
      ]);
    } catch (err) {
      pushToast({
        title: "Sample load failed",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    }
  };

  const handleRunCompliance = async () => {
    setRunningCompliance(true);
    setDisabledBanner(null);
    try {
      const res = await apiFetch<{ status: string; message: string }>(
        `/api/compliance/project/${projectId}/run`,
        { method: "POST" }
      );
      if (res.status === "DISABLED") {
        setDisabledBanner(res.message);
        pushToast({
          title: "Rule Engine Disabled",
          description: res.message,
          variant: "info",
        });
      } else {
        pushToast({
          title: "Compliance Evaluation Complete",
          variant: "success",
        });
      }
      await Promise.all([refetchRuns(), refetchProject(), refetchActivity()]);
    } catch (err) {
      pushToast({
        title: "Compliance run failed",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setRunningCompliance(false);
    }
  };

  const handleLayerCategoryChange = async (
    layerId: string,
    mapped_category: string
  ) => {
    if (!activeDrawingId) return;
    await apiFetch(`/api/cad/${activeDrawingId}/layers`, {
      method: "PUT",
      body: JSON.stringify({ mappings: [{ layer_id: layerId, mapped_category }] }),
    });
    await Promise.all([refetchDetails(), refetchDrawings(), refetchScene()]);
    pushToast({
      title: "CAD Layer Remapped",
      description: "Re-extracted geometry with updated layer semantics.",
      variant: "success",
    });
  };

  const handleLayerVisibilityToggle = async (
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

  const handleVerifyObject = async (objId: string) => {
    await apiFetch(`/api/objects/${objId}`, {
      method: "PATCH",
      body: JSON.stringify({ manually_verified: true }),
    });
    await refetchDetails();
    pushToast({ title: "Object manually verified", variant: "success" });
  };

  const handleUpsertParameter = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiFetch(`/api/extraction/project/${projectId}/parameters`, {
      method: "POST",
      body: JSON.stringify({
        parameter_key: paramKey,
        value_numeric: parseFloat(paramVal),
        unit: paramUnit,
        is_verified: true,
      }),
    });
    pushToast({
      title: "Parameter Saved",
      description: `${paramKey} = ${paramVal} ${paramUnit}`,
      variant: "success",
    });
    await refetchActivity();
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

  const handleReviewDecision = async (
    findingId: string,
    decision: "APPROVED" | "FLAGGED" | "DISMISSED"
  ) => {
    await apiFetch(`/api/compliance/project/${projectId}/review`, {
      method: "POST",
      body: JSON.stringify({ finding_id: findingId, decision }),
    });
    await Promise.all([refetchRuns(), refetchActivity()]);
    pushToast({ title: `Finding ${decision}`, variant: "info" });
  };

  const handleRunVastu = async () => {
    const res = await apiFetch<typeof vastuRes>(
      `/api/vastu/project/${projectId}/analyze`,
      {
        method: "POST",
        body: JSON.stringify({
          drawing_id: activeDrawingId,
          north_angle_deg: northAngle,
        }),
      }
    );
    setVastuRes(res);
  };

  const handleGenerateReport = async (format: "pdf" | "docx" | "xlsx") => {
    const res = await apiFetch<{
      file_name: string;
      download_url: string;
    }>(`/api/reports/project/${projectId}/generate`, {
      method: "POST",
      body: JSON.stringify({ report_format: format }),
    });
    await Promise.all([refetchReports(), refetchActivity()]);
    await downloadProtectedFile(res.download_url, res.file_name);
    pushToast({
      title: `${format.toUpperCase()} Report Downloaded`,
      description: res.file_name,
      variant: "success",
    });
  };

  const handleSettingsUpdated = (next: ProjectSettings) => {
    queryClient.setQueryData<Project>(["project", projectId], (old) =>
      old ? { ...old, settings: next } : old
    );
    setDisabledBanner(null);
  };

  if (!token) return null;

  const latestRun = runs?.[0];

  const workflowSteps: WorkflowStep[] = project
    ? [
        { key: "project", title: "Create project", hint: "Give the project a name and say where the building is.", done: true },
        { key: "upload", title: "Upload drawing", target: "cad", done: (project.drawings_count || 0) > 0,
          hint: "Upload your building drawing (DXF works best; PDF, PNG, JPG, SVG and IFC are also read). We will read its measurements and find the building elements." },
        { key: "extract", title: "Check measurements", target: "viewer", done: (drawings?.length || 0) > 0 && (drawings || []).some((d) => d.objects_count > 0),
          hint: "Look at what we found in the drawing: rooms, walls, setbacks and sizes. Correct anything that looks wrong before running the check." },
        { key: "rules", title: "Confirm location rules", target: "compliance", done: Boolean(project.state_code),
          hint: "Make sure the State, city and local authority are right. This decides which building rules apply." },
        { key: "audit", title: "Run compliance check", target: "compliance", done: (runs?.length || 0) > 0,
          hint: "Run the rule check. Every rule gets its own result: pass, fail, not detected, needs review or not applicable." },
        { key: "findings", title: "Understand findings", target: "compliance",
          done: Boolean(latestRun && latestRun.findings.some((f) => f.review_status !== "PENDING_REVIEW")),
          hint: "Read each result. For anything that failed or needs review, see what was measured, what the rule asks for, and mark it reviewed." },
        { key: "corrections", title: "Review corrections", target: "corrections",
          done: (correctionsList || []).some((c) => c.status !== "PROPOSED"),
          hint: "We suggest changes that would fix failed rules. Accept or reject each one. Your original drawing is never changed." },
        { key: "report", title: "Download report", target: "reports", done: (reports?.length || 0) > 0,
          hint: "Create a PDF, Word or Excel report. It is preliminary decision support, not official approval." },
      ]
    : [];

  const tabs: Array<{ id: TabId; label: string; icon: React.ElementType }> = [
    { id: "cad", label: "Upload & CAD", icon: UploadCloud },
    { id: "viewer", label: "2D / 3D & Walk", icon: Box },
    { id: "compliance", label: "Compliance Audit", icon: ShieldCheck },
    { id: "corrections", label: "Corrections & AI", icon: Wrench },
    { id: "gis", label: "GIS & Vastu", icon: MapPin },
    { id: "reports", label: "Reports & Timeline", icon: FileDown },
  ];

  return (
    <AppShell>
      {projLoading || !project ? (
        <div className="space-y-4">
          <Skeleton className="h-20" />
          <Skeleton className="h-64" />
        </div>
      ) : (
        <div className="space-y-5">
          {/* Header */}
          <div className="flex flex-col justify-between gap-3 lg:flex-row lg:items-center">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-xl font-bold tracking-tight">
                  {project.name}
                </h1>
                <CoverageBadge status={project.coverage_status} />
                <Badge variant="neutral">{project.building_category}</Badge>
              </div>
              <p className="mt-1 text-sm text-[var(--text-secondary)]">
                {[project.local_authority, project.city, project.state_name].filter(Boolean).join(", ") || "Location not set"} · rule set {project.jurisdiction}
              </p>
              {project.description && (
                <p className="mt-1 text-xs text-[var(--text-secondary)]">
                  {project.description}
                </p>
              )}
            </div>

            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                variant="outline"
                onClick={() => handleLoadSample("compliant")}
              >
                <Sparkles className="h-3.5 w-3.5 text-[var(--status-pass)]" />
                Load Compliant Sample
              </Button>
              <Button
                size="sm"
                variant="outline"
                onClick={() => handleLoadSample("noncompliant")}
              >
                <Sparkles className="h-3.5 w-3.5 text-[var(--status-fail)]" />
                Load Violation Sample
              </Button>
            </div>
          </div>

          <WorkflowStepper
            steps={workflowSteps}
            current={activeTab}
            onOpen={(st) => st.target && setActiveTab(st.target as TabId)}
          />

          {/* Persistent Rule Engine & RAG ON/OFF Control Panel */}
          {project.settings && (
            <EngineControlsPanel
              projectId={project.id}
              settings={project.settings}
              onUpdated={handleSettingsUpdated}
              compact
            />
          )}

          {/* Workspace Navigation Tabs */}
          <div className="flex gap-1.5 overflow-x-auto pb-1">
            {tabs.map((tab) => {
              const Icon = tab.icon;
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  onClick={() => setActiveTab(tab.id)}
                  className={`inline-flex shrink-0 items-center gap-2 rounded-[4px] border px-3.5 py-2 text-sm font-semibold transition-colors cursor-pointer ${
                    active
                      ? "border-[var(--text-primary)] bg-[var(--text-primary)] text-[var(--bg-canvas)]"
                      : "border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {tab.label}
                </button>
              );
            })}
          </div>

          {/* TAB 1: UPLOAD & CAD INTELLIGENCE */}
          {activeTab === "cad" && (
            <div className="space-y-5">
              <div className="grid gap-5 lg:grid-cols-12">
                {/* Drag and Drop Upload Center */}
                <Card className="lg:col-span-5">
                  <h2 className="mb-3 text-sm font-semibold">
                    Building Plan Upload Center
                  </h2>
                  <label
                    onDragOver={(e) => e.preventDefault()}
                    onDrop={(e) => {
                      e.preventDefault();
                      const f = e.dataTransfer.files?.[0];
                      if (f) handleFileUpload(f);
                    }}
                    className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-[var(--border-subtle)] bg-[var(--bg-panel)] p-6 text-center transition hover:border-[var(--accent-primary)]"
                  >
                    <UploadCloud className="mb-2 h-8 w-8 text-[var(--accent-primary)]" />
                    <span className="text-xs font-semibold">
                      {uploading
                        ? "Parsing drawing..."
                        : "Drop DXF, PDF, PNG, JPG, IFC, or SVG here"}
                    </span>
                    <span className="mt-1 text-[11px] text-[var(--text-secondary)]">
                      Priority 1: DXF, PDF, PNG, JPG • Additional: IFC, SVG,
                      TIFF, DWG
                    </span>
                    <input
                      type="file"
                      accept=".dxf,.pdf,.png,.jpg,.jpeg,.ifc,.svg,.tiff,.tif,.dwg"
                      className="hidden"
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        if (f) handleFileUpload(f);
                      }}
                    />
                  </label>

                  <div className="mt-4 space-y-2 text-xs">
                    {uploads?.map((u) => (
                      <div key={u.id} className="surface-panel p-2.5">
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
                          {u.file_extension.toUpperCase()} •{" "}
                          {(u.file_size_bytes / 1024).toFixed(1)} KB •
                          Extraction: {u.extraction_status}
                        </div>
                        {u.error_message && (
                          <div className="mt-1 text-[11px] text-[var(--status-fail)]">
                            {u.error_message}
                          </div>
                        )}
                        {u.warnings?.length > 0 && (
                          <div className="mt-1 text-[11px] text-[var(--status-review)]">
                            ⚠ {u.warnings.join(" ")}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </Card>

                {/* Drawing Selector, Layer Mapping & Manual Parameter Supply */}
                <Card className="lg:col-span-7 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Layers className="h-4 w-4 text-[var(--accent-primary)]" />
                      <h2 className="text-sm font-semibold">
                        CAD Layer Mapping &amp; Extraction Summary
                      </h2>
                    </div>
                    {drawings && drawings.length > 0 && (
                      <select
                        value={activeDrawingId || ""}
                        onChange={(e) => setSelectedDrawingId(e.target.value)}
                        className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2.5 py-1 text-xs"
                      >
                        {drawings.map((d) => (
                          <option key={d.id} value={d.id}>
                            {d.title} ({d.source_format.toUpperCase()})
                          </option>
                        ))}
                      </select>
                    )}
                  </div>

                  {drawingDetails ? (
                    <>
                      <div className="flex flex-wrap gap-2 text-xs">
                        <Badge variant="info">
                          Units: {drawingDetails.drawing.units}
                        </Badge>
                        <Badge
                          variant={
                            drawingDetails.drawing.is_calibrated
                              ? "pass"
                              : "review"
                          }
                        >
                          {drawingDetails.drawing.is_calibrated
                            ? "Calibrated"
                            : "Uncalibrated"}
                        </Badge>
                        <Badge variant="neutral">
                          Objects: {drawingDetails.detected_objects.length}
                        </Badge>
                        <Badge variant="neutral">
                          Rooms: {drawingDetails.rooms.length}
                        </Badge>
                      </div>

                      {!drawingDetails.drawing.is_calibrated && (
                        <div className="surface-panel flex flex-wrap items-center gap-2 p-2.5 text-xs">
                          <span className="font-medium text-[var(--status-review)]">
                            Calibrate Scale:
                          </span>
                          <Input
                            className="w-24"
                            value={calibPx}
                            onChange={(e) => setCalibPx(e.target.value)}
                            placeholder="px"
                          />
                          <span>px =</span>
                          <Input
                            className="w-20"
                            value={calibMeters}
                            onChange={(e) => setCalibMeters(e.target.value)}
                            placeholder="m"
                          />
                          <span>m</span>
                          <Button size="sm" onClick={handleCalibrate}>
                            Apply Scale
                          </Button>
                        </div>
                      )}

                      <div className="max-h-52 overflow-y-auto">
                        <table className="w-full text-left text-xs">
                          <thead>
                            <tr className="border-b border-[var(--border-subtle)] text-[var(--text-secondary)]">
                              <th className="py-1.5">Layer</th>
                              <th className="py-1.5">Entities</th>
                              <th className="py-1.5">Semantic Mapping</th>
                              <th className="py-1.5">Visible</th>
                            </tr>
                          </thead>
                          <tbody>
                            {drawingDetails.layers.map((l) => (
                              <tr
                                key={l.id}
                                className="border-b border-[var(--border-subtle)]/40"
                              >
                                <td className="py-1.5 font-mono">
                                  {l.layer_name}
                                </td>
                                <td className="py-1.5">{l.entity_count}</td>
                                <td className="py-1.5">
                                  <select
                                    value={l.mapped_category || ""}
                                    onChange={(e) =>
                                      handleLayerCategoryChange(
                                        l.id,
                                        e.target.value
                                      )
                                    }
                                    className="rounded border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2 py-1 text-xs"
                                  >
                                    <option value="">Unmapped</option>
                                    <option value="wall">wall</option>
                                    <option value="door">door</option>
                                    <option value="window">window</option>
                                    <option value="boundary">boundary</option>
                                    <option value="parking">parking</option>
                                    <option value="staircase">staircase</option>
                                    <option value="column">column</option>
                                  </select>
                                </td>
                                <td className="py-1.5">
                                  <input
                                    type="checkbox"
                                    checked={l.is_visible}
                                    onChange={(e) =>
                                      handleLayerVisibilityToggle(
                                        l.id,
                                        e.target.checked
                                      )
                                    }
                                  />
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </>
                  ) : (
                    <p className="text-xs text-[var(--text-secondary)]">
                      Upload a drawing or load a sample DXF to inspect layers
                      and recognized architectural objects.
                    </p>
                  )}

                  {/* Manual Parameter Supply */}
                  <form
                    onSubmit={handleUpsertParameter}
                    className="surface-panel grid gap-2 p-3 sm:grid-cols-4"
                  >
                    <select
                      value={paramKey}
                      aria-label="Which value to supply"
                      onChange={(e) => {
                        setParamKey(e.target.value);
                        const u = MANUAL_PARAMS.find((m) => m.key === e.target.value)?.unit;
                        if (u !== undefined) setParamUnit(u);
                      }}
                      className="rounded-[4px] border border-[var(--border-subtle)] bg-[var(--bg-canvas)] px-2 py-1.5 text-xs"
                    >
                      {MANUAL_PARAMS.map((m) => (
                        <option key={m.key} value={m.key}>{m.label}</option>
                      ))}
                    </select>
                    <Input
                      type="number"
                      step="0.01"
                      aria-label="Value to supply"
                      value={paramVal}
                      onChange={(e) => setParamVal(e.target.value)}
                    />
                    <Input
                      value={paramUnit}
                      onChange={(e) => setParamUnit(e.target.value)}
                      aria-label="Unit of the value"
                      placeholder="unit"
                    />
                    <Button type="submit" size="sm">
                      Save Parameter
                    </Button>
                  </form>
                </Card>
              </div>

              {drawingDetails && (
                <ExpertReviewPanel
                  projectId={projectId}
                  parameters={((drawingDetails as unknown as { extracted_parameters?: ReviewedParameter[] }).extracted_parameters || [])}
                  onChanged={() => { void refetchDetails(); void refetchRuns(); void refetchActivity(); }}
                />
              )}

              {/* CV Original vs Annotated Preview (for Raster/PDF) + Recognized Objects */}
              {drawingDetails && (
                <Card>
                  <h3 className="mb-3 text-sm font-semibold">
                    Recognized Architectural Elements &amp; Rooms (Manual
                    Verification Supported)
                  </h3>

                  {(drawingDetails.drawing.has_original_image ||
                    drawingDetails.drawing.has_annotated_image) && (
                    <div className="mb-4 grid gap-4 md:grid-cols-2">
                      <div>
                        <div className="mb-1 text-xs font-medium">
                          Original Plan Image
                        </div>
                        <ProtectedImage
                          path={`/api/drawings/${activeDrawingId}/image/original`}
                          alt="Original Plan"
                          className="max-h-64 w-full rounded border border-[var(--border-subtle)] object-contain"
                        />
                      </div>
                      <div>
                        <div className="mb-1 text-xs font-medium">
                          CV Detected Walls &amp; OCR Regions
                        </div>
                        <ProtectedImage
                          path={`/api/drawings/${activeDrawingId}/image/annotated`}
                          alt="Annotated Plan"
                          className="max-h-64 w-full rounded border border-[var(--border-subtle)] object-contain"
                        />
                      </div>
                    </div>
                  )}

                  <div className="max-h-64 overflow-y-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-[var(--border-subtle)] text-[var(--text-secondary)]">
                          <th className="py-1.5">Type</th>
                          <th className="py-1.5">Label</th>
                          <th className="py-1.5">Pipeline</th>
                          <th className="py-1.5">Confidence</th>
                          <th className="py-1.5">Status</th>
                          <th className="py-1.5">Action</th>
                        </tr>
                      </thead>
                      <tbody>
                        {drawingDetails.detected_objects
                          .slice(0, 40)
                          .map((o) => (
                            <tr
                              key={o.id}
                              className="border-b border-[var(--border-subtle)]/40"
                            >
                              <td className="py-1.5 font-medium">
                                {o.object_type}
                              </td>
                              <td className="py-1.5">{o.label || "-"}</td>
                              <td className="py-1.5">{o.pipeline_source}</td>
                              <td className="py-1.5">
                                {(o.confidence * 100).toFixed(0)}%
                              </td>
                              <td className="py-1.5">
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
                              <td className="py-1.5">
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

          {/* TAB 2: 2D / 3D & FIRST-PERSON VIEWER */}
          {activeTab === "viewer" && (
            <div className="space-y-5">
              {!drawingDetails ? (
                <Card className="text-xs text-[var(--text-secondary)]">
                  Upload or load a sample DXF drawing first to inspect 2D
                  geometry and generate the 3D architectural model.
                </Card>
              ) : (
                <>
                  <Card className="flex flex-wrap items-end gap-3 p-4 text-xs">
                    <div>
                      <label className="mb-1 block text-[var(--text-secondary)]">
                        Wall Height (m) — blank = labeled estimate
                      </label>
                      <Input
                        type="number"
                        step="0.1"
                        placeholder="3.0 (estimated)"
                        value={wallHeightInput}
                        onChange={(e) => setWallHeightInput(e.target.value)}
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
                        value={slabThickInput}
                        onChange={(e) => setSlabThickInput(e.target.value)}
                      />
                    </div>
                    <Button size="sm" onClick={() => refetchScene()}>
                      Rebuild 3D Model
                    </Button>
                  </Card>

                  <div className="grid gap-5 xl:grid-cols-2">
                    <Plan2DViewer
                      bounds={drawingDetails.drawing.bounds_json}
                      geometries={
                        drawingDetails.geometries as Parameters<
                          typeof Plan2DViewer
                        >[0]["geometries"]
                      }
                      layers={drawingDetails.layers}
                      objects={drawingDetails.detected_objects}
                      highlightedObjectId={highlightedObjectId}
                      onSelectObject={(o) =>
                        setHighlight(o.id, o.object_type)
                      }
                    />
                    {scene3d && (
                      <Building3DViewer
                        scene={scene3d}
                        highlightedObjectId={highlightedObjectId}
                      />
                    )}
                  </div>
                </>
              )}
            </div>
          )}

          {/* TAB 3: COMPLIANCE AUDIT */}
          {activeTab === "compliance" && (
            <div className="space-y-4">
              <Card className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-sm font-semibold">
                    Check the drawing against the rules
                  </h2>
                  <p className="text-xs text-[var(--text-secondary)]">
                    Applies the rules for this project's location, one by one. Information we cannot find is marked
                    not detected and never counts as a pass. AI explanations never change a result.
                  </p>
                </div>
                <Button
                  onClick={handleRunCompliance}
                  disabled={runningCompliance}
                  data-testid="run-compliance-btn"
                >
                  <Play className="h-4 w-4" />
                  {runningCompliance
                    ? "Evaluating Rules..."
                    : "Run Compliance Audit"}
                </Button>
              </Card>

              {disabledBanner && (
                <Card className="border-[var(--status-review)]/40 bg-[var(--status-review)]/10 text-xs text-[var(--status-review)]">
                  {disabledBanner} Previously recorded compliance runs are
                  preserved below.
                </Card>
              )}

              {!latestRun ? (
                <Card className="text-xs text-[var(--text-secondary)]">
                  No compliance run executed yet. Click{" "}
                  <strong>Run Compliance Audit</strong> above.
                </Card>
              ) : (
                <Card>
                  <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap gap-2">
                      <Badge variant="pass">PASS: {latestRun.passed_count}</Badge>
                      <Badge variant="fail">FAIL: {latestRun.failed_count}</Badge>
                      <Badge variant="unknown">
                        NOT DETECTED: {latestRun.not_detected_count}
                      </Badge>
                      <Badge variant="review">
                        NEEDS REVIEW: {latestRun.needs_review_count}
                      </Badge>
                    </div>
                    <span className="text-[11px] text-[var(--text-secondary)]">
                      Executed:{" "}
                      {new Date(latestRun.executed_at).toLocaleString()} • RAG:{" "}
                      {latestRun.rag_enabled ? "ON" : "OFF"}
                    </span>
                  </div>

                  <div className="space-y-5">
                    {[
                      {
                        title:
                          "Physical Building-Code & Development-Control Checks",
                        items: latestRun.findings.filter(
                          (f) => !f.is_statutory_rera
                        ),
                      },
                      {
                        title: "RERA Act, 2016 Statutory Obligations",
                        items: latestRun.findings.filter(
                          (f) => f.is_statutory_rera
                        ),
                      },
                    ].map(
                      (group) =>
                        group.items.length > 0 && (
                          <div key={group.title} className="space-y-2.5">
                            <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--accent-primary)]">
                              {group.title} ({group.items.length})
                            </h3>
                            {group.items.map((f) => (
                              <div
                                key={f.id}
                                className="surface-panel p-3.5 text-xs"
                              >
                                <div className="flex flex-wrap items-start justify-between gap-2">
                                  <div>
                                    <div className="flex flex-wrap items-center gap-2">
                                      <span className="font-bold">
                                        {f.rule_code}
                                      </span>
                                      <span className="text-[10px] text-[var(--text-secondary)]">
                                        v{f.rule_version || "1.0"}
                                      </span>
                                      <span className="font-semibold">
                                        {f.rule_name}
                                      </span>
                                      <StatusBadge status={f.status} />
                                      <Badge
                                        variant={
                                          f.severity === "Critical"
                                            ? "critical"
                                            : "neutral"
                                        }
                                      >
                                        {f.severity}
                                      </Badge>
                                    </div>
                                    <p className="mt-1.5 text-sm text-[var(--text-primary)]">{f.plain_explanation || f.description}</p>
                                  {f.plain_explanation && (<p className="mt-1 text-[var(--text-muted)]">{f.description}</p>)}
                                  <p className="mt-1 text-[var(--text-muted)]">
                                    Source: {f.source_document || "rule metadata"} {f.clause_ref || ""} · rule {f.rule_verification_status === "VERIFIED" ? "verified against official source" : "not yet verified against the official source"}
                                  </p>
                                  <DecisionTrace trace={(f.decision_trace || []) as unknown as TraceEntry[]} />
                                  {f.status === "NEEDS REVIEW" &&
                                    ((f.decision_trace || []) as unknown as TraceEntry[]).some((t) => t.id === "A-ctx" && t.result === null) && (
                                      <div className="mt-2">
                                        <ThresholdConfirm projectId={projectId} ruleCode={f.rule_code}
                                          onDone={() => { void refetchRuns(); void refetchActivity(); }} />
                                      </div>
                                    )}
                                  </div>

                                  <div className="flex flex-wrap gap-1.5">
                                    {f.affected_object_id && (
                                      <Button
                                        size="sm"
                                        variant="outline"
                                        onClick={() => {
                                          setHighlight(
                                            f.affected_object_id || null,
                                            f.category
                                          );
                                          setActiveTab("viewer");
                                        }}
                                      >
                                        <Eye className="h-3.5 w-3.5" />
                                        Inspect 2D/3D
                                      </Button>
                                    )}
                                    <Button
                                      size="sm"
                                      variant="ghost"
                                      onClick={() =>
                                        handleReviewDecision(f.id, "APPROVED")
                                      }
                                    >
                                      Approve ({f.review_status})
                                    </Button>
                                    <Button
                                      size="sm"
                                      variant="ghost"
                                      onClick={() =>
                                        handleReviewDecision(f.id, "FLAGGED")
                                      }
                                    >
                                      Flag
                                    </Button>
                                  </div>
                                </div>

                                {f.rag_explanation && (
                                  <div className="mt-2 rounded bg-[var(--bg-surface)] p-2.5 text-[11px]">
                                    <strong>AI Grounded Explanation: </strong>
                                    {f.rag_explanation}
                                  </div>
                                )}

                                {f.evidence_items?.length > 0 && (
                                  <div className="mt-2 flex flex-wrap gap-2 text-[11px] text-[var(--accent-primary)]">
                                    {f.evidence_items.map((ev) => (
                                      <span key={ev.id}>
                                        • {ev.source_document} (
                                        {ev.clause_ref || "-"}{" "}
                                        {ev.page_number
                                          ? `p.${ev.page_number}`
                                          : ""}
                                        )
                                      </span>
                                    ))}
                                  </div>
                                )}
                              </div>
                            ))}
                          </div>
                        )
                    )}
                  </div>
                </Card>
              )}
            </div>
          )}

          {/* TAB 4: CORRECTIONS & AI CHAT */}
          {activeTab === "corrections" && (
            <ChatAndCorrectionsTab
              projectId={project.id}
              ragEnabled={project.settings?.rag_enabled ?? true}
              onRechecked={() => {
                refetchRuns();
                refetchActivity();
              }}
            />
          )}

          {/* TAB 5: GIS, DISASTERS & VASTU */}
          {activeTab === "gis" && (
            <div className="space-y-5">
              <GisMapViewer
                projectId={project.id}
                primaryDrawingId={activeDrawingId || undefined}
              />

              {/* Independent Vastu Advisory */}
              <Card>
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Compass className="h-4 w-4 text-[var(--accent-primary)]" />
                    <h3 className="text-sm font-semibold">
                      Traditional Vastu Advisory (Non-Statutory Optional Module)
                    </h3>
                  </div>
                  <div className="flex items-center gap-2">
                    <Input
                      type="number"
                      className="w-24"
                      value={northAngle}
                      onChange={(e) => setNorthAngle(Number(e.target.value))}
                      placeholder="North °"
                    />
                    <Button size="sm" onClick={handleRunVastu}>
                      Analyze Orientation
                    </Button>
                  </div>
                </div>

                <p className="mb-3 rounded bg-[#777777]/10 p-2 text-[11px] text-[var(--text-secondary)]">
                  Traditional Vastu Shastra advisory is strictly informational
                  and is never included in statutory RERA or building-code
                  compliance scores.
                </p>

                {vastuRes && (
                  <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                    {vastuRes.observations.map((obs, idx) => (
                      <div key={idx} className="surface-panel p-3 text-xs">
                        <div className="flex items-center justify-between font-semibold">
                          <span>{obs.room_name}</span>
                          <Badge variant="info">{obs.detected_sector}</Badge>
                        </div>
                        <p className="mt-1 text-[11px] text-[var(--text-secondary)]">
                          {obs.interpretation}
                        </p>
                        {obs.optional_suggestion && (
                          <p className="mt-1 text-[11px] text-[var(--status-review)]">
                            Suggestion: {obs.optional_suggestion}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </Card>
            </div>
          )}

          {/* TAB 6: REPORTS & TIMELINE */}
          {activeTab === "reports" && (
            <div className="grid gap-6 lg:grid-cols-12">
              <Card className="lg:col-span-5 space-y-4">
                <h3 className="text-sm font-semibold">
                  Export Audit Reports
                </h3>
                <p className="text-xs text-[var(--text-secondary)]">
                  Reports reflect the exact compliance runs, evidence clauses,
                  corrections, and GIS context stored in PostgreSQL.
                </p>
                <div className="flex flex-wrap gap-2">
                  <Button onClick={() => handleGenerateReport("pdf")}>
                    <FileDown className="h-4 w-4" />
                    Export PDF
                  </Button>
                  <Button
                    variant="secondary"
                    onClick={() => handleGenerateReport("docx")}
                  >
                    Export DOCX
                  </Button>
                  <Button
                    variant="outline"
                    onClick={() => handleGenerateReport("xlsx")}
                  >
                    Export XLSX
                  </Button>
                </div>

                <div className="space-y-2 pt-2 text-xs">
                  <div className="font-semibold">Report History</div>
                  {reports?.map((r) => (
                    <div
                      key={r.id}
                      className="surface-panel flex items-center justify-between p-2.5"
                    >
                      <div>
                        <div className="font-medium">{r.file_name}</div>
                        <div className="text-[11px] text-[var(--text-secondary)]">
                          {new Date(r.created_at).toLocaleString()}
                        </div>
                      </div>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() =>
                          downloadProtectedFile(r.download_url, r.file_name)
                        }
                      >
                        Download
                      </Button>
                    </div>
                  ))}
                </div>
              </Card>

              <Card className="lg:col-span-7">
                <h3 className="mb-3 text-sm font-semibold">
                  Project Audit Activity Timeline (Local Timezone)
                </h3>
                <div className="max-h-96 space-y-2.5 overflow-y-auto pr-1">
                  {activity?.map((a) => (
                    <div
                      key={a.id}
                      className="surface-panel flex items-start gap-2.5 p-2.5 text-xs"
                    >
                      <Clock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--accent-primary)]" />
                      <div>
                        <div className="font-medium">{a.description}</div>
                        <div className="text-[11px] text-[var(--text-secondary)]">
                          {a.action_type} •{" "}
                          {new Date(a.created_at).toLocaleString()}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </Card>
            </div>
          )}
        </div>
      )}
    </AppShell>
  );
}
