"use client";

import React, { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { Database, Download, FlaskConical, Play, Upload } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch, downloadProtectedFile } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import { Badge, Button, Card, EmptyState, Input, Modal, PageHeader, Select, Skeleton, cn } from "@/components/ui/primitives";
import { BarsChart, CompareBars, ConfusionMatrix, CurveChart, ScatterTruthChart, fmt } from "@/features/evaluation/EvalCharts";

/* ----------------------------------------------------------------- types */

interface Version {
  id: string;
  version_number: number;
  record_count: number;
  split_counts: Record<string, number>;
  ground_truth_source?: string | null;
  quality_report: { issues: string[]; ok: boolean; has_embedded_predictions?: boolean; label_distribution?: Record<string, number> };
  checksum_sha256: string;
  created_at: string;
  sample_records?: Record<string, unknown>[];
  label_verification_status?: string;
  label_verified_by?: string | null;
}
interface Dataset {
  id: string;
  name: string;
  description?: string | null;
  task_type: string;
  is_synthetic: boolean;
  licence?: string | null;
  data_source?: string | null;
  version_count: number;
  run_count: number;
  latest_version: Version | null;
  live_evaluators: string[];
  provenance?: { complete: boolean; missing: string[]; kind: string; label_verification_status: string | null };
}
type Metrics = Record<string, unknown>;
interface Result {
  task: string;
  sample_count: number;
  config: Record<string, unknown>;
  metrics: Metrics;
  per_class?: Record<string, Record<string, unknown>>;
  confusion_matrix?: { labels: string[]; matrix: number[][]; axes?: string };
  curves?: Record<string, Array<{ x: number; y: number }> | Array<{ bin: string; count: number }>>;
  sections?: Record<string, Result | null>;
  warnings: string[];
}
interface Run {
  id: string;
  task_type: string;
  system_name: string;
  system_version: string;
  prediction_source: string;
  split?: string | null;
  jurisdiction?: string | null;
  is_held_out_test?: boolean;
  sample_count: number;
  duration_ms: number;
  created_at: string;
  dataset: { id: string; name: string; is_synthetic: boolean } | null;
  dataset_version: { id: string; version_number: number; checksum_sha256: string; ground_truth_source?: string | null } | null;
  headline: Record<string, number | null>;
  result?: Result;
}
interface TaskCatalog {
  tasks: Record<string, { title: string; plain: string; required: string[]; prediction_fields: string[]; example: Record<string, unknown> }>;
  metric_definitions: Record<string, string>;
  live_evaluators: Record<string, string>;
  notice: string;
}

const EVALUATOR_LABEL: Record<string, string> = {
  cad_extraction: "Run the drawing reader",
  compliance_engine: "Run the rule engine",
  rag_retrieval: "Run regulation search",
};

const HEADLINE_LABEL: Record<string, string> = {
  accuracy: "Accuracy", macro_f1: "Macro F1", f1: "F1", roc_auc: "ROC-AUC", mae: "MAE", rmse: "RMSE", r2: "R²",
  mean_iou: "Mean IoU", map_50: "mAP@0.5", recall_at_5: "Recall@5", mrr: "MRR", map: "MAP",
  overall_agreement: "Agreement", false_pass: "False passes", parameter_extraction_rate: "Parameters found",
  room_mean_iou: "Room IoU", room_type_macro_f1: "Room type F1",
};

/* ----------------------------------------------------------------- page */

export default function EvaluationPage() {
  const router = useRouter();
  const qc = useQueryClient();
  const { _hasHydrated, token, pushToast } = useAppStore();
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null);
  const [runFor, setRunFor] = useState<Dataset | null>(null);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [taskFilter, setTaskFilter] = useState("");
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [installing, setInstalling] = useState(false);

  useEffect(() => {
    if (_hasHydrated && !token) router.push("/login");
  }, [_hasHydrated, token, router]);

  const catalog = useQuery({ queryKey: ["eval-tasks"], queryFn: () => apiFetch<TaskCatalog>("/api/evaluation/tasks"), enabled: Boolean(token) });
  const datasets = useQuery({ queryKey: ["eval-datasets"], queryFn: () => apiFetch<Dataset[]>("/api/evaluation/datasets"), enabled: Boolean(token) });
  const runs = useQuery({
    queryKey: ["eval-runs", taskFilter],
    queryFn: () => apiFetch<Run[]>(`/api/evaluation/runs${taskFilter ? `?task_type=${taskFilter}` : ""}`),
    enabled: Boolean(token),
  });
  const runDetail = useQuery({
    queryKey: ["eval-run", selectedRunId],
    queryFn: () => apiFetch<Run>(`/api/evaluation/runs/${selectedRunId}`),
    enabled: Boolean(token && selectedRunId),
  });
  const comparison = useQuery({
    queryKey: ["eval-compare", compareIds.join(",")],
    queryFn: () => apiFetch<{ runs: Run[]; rows: Array<{ metric: string; definition?: string; values: Record<string, number | null> }>; notes: string[] }>(
      `/api/evaluation/compare?run_ids=${compareIds.join(",")}`),
    enabled: Boolean(token && compareIds.length >= 2),
  });

  useEffect(() => {
    if (!selectedRunId && runs.data?.length) setSelectedRunId(runs.data[0].id);
  }, [runs.data, selectedRunId]);

  const refresh = async () => {
    await qc.invalidateQueries({ queryKey: ["eval-datasets"] });
    await qc.invalidateQueries({ queryKey: ["eval-runs"] });
  };

  const installSamples = async () => {
    setInstalling(true);
    try {
      const r = await apiFetch<{ created: string[]; skipped: string[] }>("/api/evaluation/samples/install", { method: "POST" });
      pushToast({ title: r.created.length ? `Added ${r.created.length} synthetic datasets` : "Sample datasets are already added", variant: "success" });
      await refresh();
    } catch (e) {
      pushToast({ title: "Could not add sample datasets", description: e instanceof Error ? e.message : "", variant: "error" });
    } finally {
      setInstalling(false);
    }
  };

  if (!token) return null;
  const defs = catalog.data?.metric_definitions || {};

  return (
    <AppShell>
      <div className="space-y-8">
        <PageHeader
          title="Evaluation"
          subtitle="Measure how well the drawing reader, the rule engine and regulation search perform, using labelled data. Every number here is calculated from real labels and real predictions."
          actions={
            <>
              <Button variant="outline" onClick={installSamples} disabled={installing} data-testid="install-samples">
                <FlaskConical className="h-4 w-4" />
                {installing ? "Adding…" : "Add sample datasets"}
              </Button>
              <Button onClick={() => setUploadOpen(true)} data-testid="upload-dataset">
                <Upload className="h-4 w-4" />
                Upload dataset
              </Button>
            </>
          }
        />

        {catalog.data && (
          <p className="max-w-[80ch] border-l-2 border-[var(--text-primary)] pl-3 text-sm text-[var(--text-secondary)]">{catalog.data.notice}</p>
        )}

        {/* ------------------------------------------------ datasets */}
        <section aria-labelledby="ds-h" className="space-y-3">
          <h2 id="ds-h" className="text-base font-semibold">Datasets</h2>
          {datasets.isLoading ? (
            <Skeleton className="h-32" />
          ) : !datasets.data?.length ? (
            <EmptyState
              icon={<Database className="h-5 w-5" />}
              title="No datasets yet"
              description="Add the bundled synthetic datasets to try the evaluators, or upload your own labelled CSV or JSON file."
              action={<Button size="sm" onClick={installSamples}>Add sample datasets</Button>}
            />
          ) : (
            <div className="overflow-x-auto rounded-[6px] border border-[var(--border-subtle)]">
              <table className="w-full min-w-[720px] text-left text-sm">
                <thead className="bg-[var(--bg-panel)] text-xs text-[var(--text-muted)]">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">Dataset</th>
                    <th className="px-4 py-2.5 font-medium">Task</th>
                    <th className="px-4 py-2.5 font-medium">Records</th>
                    <th className="px-4 py-2.5 font-medium">Data quality</th>
                    <th className="px-4 py-2.5 font-medium">Runs</th>
                    <th className="px-4 py-2.5 text-right font-medium">Action</th>
                  </tr>
                </thead>
                <tbody>
                  {datasets.data.map((d) => (
                    <tr key={d.id} className="border-t border-[var(--border-subtle)]">
                      <td className="px-4 py-3">
                        <div className="font-semibold">{d.name}</div>
                        <div className="text-xs text-[var(--text-muted)]">
                          v{d.latest_version?.version_number} · {d.latest_version?.ground_truth_source || "ground truth source not stated"}
                        </div>
                      </td>
                      <td className="px-4 py-3">{catalog.data?.tasks[d.task_type]?.title || d.task_type}</td>
                      <td className="px-4 py-3 tabular-nums">{d.latest_version?.record_count}</td>
                      <td className="px-4 py-3">
                        <div className="flex flex-wrap gap-1.5">
                          {d.is_synthetic && <Badge variant="info">Synthetic</Badge>}
                          <Badge variant={d.latest_version?.label_verification_status === "EXPERT_VERIFIED" ? "pass" : "unknown"}>
                            {d.latest_version?.label_verification_status === "EXPERT_VERIFIED" ? "Labels expert-verified"
                              : d.latest_version?.label_verification_status === "PARTIALLY_VERIFIED" ? "Labels partly verified" : "Labels not verified"}
                          </Badge>
                          {d.latest_version && <LabelCheck dataset={d} onDone={() => void datasets.refetch()} />}
                          {d.provenance && !d.provenance.complete && (
                            <Badge variant="review" className="max-w-[260px] truncate">Missing: {d.provenance.missing.join(", ")}</Badge>
                          )}
                          {d.latest_version?.quality_report.ok ? (
                            <Badge variant="pass">No issues found</Badge>
                          ) : (
                            <Badge variant="review" className="max-w-[260px] truncate">{d.latest_version?.quality_report.issues[0]}</Badge>
                          )}
                        </div>
                      </td>
                      <td className="px-4 py-3 tabular-nums">{d.run_count}</td>
                      <td className="px-4 py-3 text-right">
                        <Button size="sm" onClick={() => setRunFor(d)} data-testid={`evaluate-${d.task_type}`}>
                          <Play className="h-3.5 w-3.5" />
                          Evaluate
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        {/* ------------------------------------------------ selected run */}
        <section aria-labelledby="res-h" className="space-y-4">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <h2 id="res-h" className="text-base font-semibold">Result</h2>
            {runDetail.data && (
              <div className="flex flex-wrap gap-2">
                {(["pdf", "csv", "json"] as const).map((f) => (
                  <Button
                    key={f}
                    size="sm"
                    variant="outline"
                    onClick={() => downloadProtectedFile(`/api/evaluation/runs/${runDetail.data!.id}/export?format=${f}`, `evaluation_${runDetail.data!.id.slice(0, 8)}.${f}`)}
                  >
                    <Download className="h-3.5 w-3.5" />
                    {f.toUpperCase()}
                  </Button>
                ))}
              </div>
            )}
          </div>
          {!selectedRunId ? (
            <EmptyState icon={<Play className="h-5 w-5" />} title="No evaluation has been run yet" description="Choose a dataset above and select Evaluate. The result will appear here." />
          ) : runDetail.isLoading || !runDetail.data ? (
            <Skeleton className="h-72" />
          ) : (
            <RunResult run={runDetail.data} defs={defs} />
          )}
        </section>

        {/* ------------------------------------------------ history & comparison */}
        <section aria-labelledby="hist-h" className="space-y-3">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 id="hist-h" className="text-base font-semibold">History</h2>
              <p className="text-xs text-[var(--text-muted)]">Tick two to six runs to compare them.</p>
            </div>
            <Select value={taskFilter} onChange={(e) => setTaskFilter(e.target.value)} aria-label="Filter by task">
              <option value="">All tasks</option>
              {Object.entries(catalog.data?.tasks || {}).map(([k, t]) => (
                <option key={k} value={k}>{t.title}</option>
              ))}
            </Select>
          </div>
          {runs.data?.length ? (
            <div className="overflow-x-auto rounded-[6px] border border-[var(--border-subtle)]">
              <table className="w-full min-w-[760px] text-left text-sm" data-testid="eval-history">
                <thead className="bg-[var(--bg-panel)] text-xs text-[var(--text-muted)]">
                  <tr>
                    <th className="w-10 px-3 py-2.5" />
                    <th className="px-3 py-2.5 font-medium">When</th>
                    <th className="px-3 py-2.5 font-medium">System</th>
                    <th className="px-3 py-2.5 font-medium">Dataset</th>
                    <th className="px-3 py-2.5 font-medium">Samples</th>
                    <th className="px-3 py-2.5 font-medium">Headline</th>
                  </tr>
                </thead>
                <tbody>
                  {runs.data.map((r) => (
                    <tr
                      key={r.id}
                      onClick={() => setSelectedRunId(r.id)}
                      className={cn("cursor-pointer border-t border-[var(--border-subtle)] hover:bg-[var(--bg-panel)]", selectedRunId === r.id && "bg-[var(--bg-panel)]")}
                    >
                      <td className="px-3 py-2.5" onClick={(e) => e.stopPropagation()}>
                        <input
                          type="checkbox"
                          aria-label="Compare this run"
                          className="h-4 w-4 accent-current"
                          checked={compareIds.includes(r.id)}
                          onChange={(e) =>
                            setCompareIds((ids) => (e.target.checked ? [...ids, r.id].slice(-6) : ids.filter((x) => x !== r.id)))
                          }
                        />
                      </td>
                      <td className="px-3 py-2.5 whitespace-nowrap text-[var(--text-secondary)]">{new Date(r.created_at).toLocaleString()}</td>
                      <td className="px-3 py-2.5">
                        <div className="font-medium">{r.system_name}</div>
                        <div className="text-xs text-[var(--text-muted)]" data-held-out={r.is_held_out_test ? "yes" : "no"}>
                          {r.is_held_out_test ? "Held-out test result" : "Not a held-out test result"}
                        </div>
                        <div className="text-xs text-[var(--text-muted)]">{r.system_version} · {r.prediction_source.startsWith("live") ? "predicted now" : "uploaded predictions"}</div>
                      </td>
                      <td className="px-3 py-2.5">{r.dataset?.name} <span className="text-[var(--text-muted)]">v{r.dataset_version?.version_number}</span></td>
                      <td className="px-3 py-2.5 tabular-nums">{r.sample_count}</td>
                      <td className="px-3 py-2.5 text-xs">
                        {Object.entries(r.headline).slice(0, 3).map(([k, v]) => (
                          <span key={k} className="mr-3 whitespace-nowrap"><span className="text-[var(--text-muted)]">{HEADLINE_LABEL[k] || k}</span> <b className="tabular-nums">{fmtMetric(k, v)}</b></span>
                        ))}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="text-sm text-[var(--text-muted)]">Runs you start will be listed here.</p>
          )}

          {compareIds.length >= 2 && comparison.data && (
            <div className="space-y-3" data-testid="eval-compare">
              {comparison.data.notes.map((n) => (
                <p key={n} className="status-review rounded-[4px] px-3 py-2 text-sm">{n}</p>
              ))}
              <CompareBars
                runs={comparison.data.runs.map((r) => ({ id: r.id, label: `${r.system_name} · ${new Date(r.created_at).toLocaleTimeString()}` }))}
                rows={comparison.data.rows.filter((r) => Object.values(r.values).every((v) => v === null || (v >= 0 && v <= 1))).slice(0, 10)}
              />
              <div className="overflow-x-auto rounded-[6px] border border-[var(--border-subtle)]">
                <table className="w-full text-left text-sm">
                  <thead className="bg-[var(--bg-panel)] text-xs text-[var(--text-muted)]">
                    <tr>
                      <th className="px-3 py-2 font-medium">Metric</th>
                      {comparison.data.runs.map((r) => (
                        <th key={r.id} className="px-3 py-2 font-medium">{r.system_name}<br /><span className="font-normal">{new Date(r.created_at).toLocaleString()}</span></th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {comparison.data.rows.map((row) => (
                      <tr key={row.metric} className="border-t border-[var(--border-subtle)]">
                        <td className="px-3 py-2" title={row.definition}>{row.metric}</td>
                        {comparison.data!.runs.map((r) => (
                          <td key={r.id} className="px-3 py-2 tabular-nums">{fmt(row.values[r.id])}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </section>
      </div>

      <RunModal dataset={runFor} catalog={catalog.data} onClose={() => setRunFor(null)} onDone={async (id) => { setRunFor(null); await refresh(); setSelectedRunId(id); }} />
      <UploadModal open={uploadOpen} catalog={catalog.data} onClose={() => setUploadOpen(false)} onDone={async () => { setUploadOpen(false); await refresh(); }} />
    </AppShell>
  );
}

/* ----------------------------------------------------------------- result view */

const COUNT_KEYS = /^(tp|tn|fp|fn|false_pass|false_fail|unsafe_pass|correct_pass|correct_fail|applicability_errors|parse_failures|drawings_parsed|ground_truth_objects|predicted_objects|regions_above_threshold|claims_reviewed|citations_reviewed)$/;
const UNIT_KEYS = /(mae|mse|rmse|max_error|mean_bias|latency)/;

function fmtMetric(key: string, v: unknown): string {
  if (typeof v !== "number" || !Number.isFinite(v)) return fmt(v);
  if (COUNT_KEYS.test(key)) return Math.round(v).toLocaleString();
  if (UNIT_KEYS.test(key)) return v.toFixed(Math.abs(v) < 0.01 && v !== 0 ? 4 : 3);
  return v.toFixed(3);
}

const LABELS: Record<string, string> = {
  room_map_50: "Room mAP@0.5", room_mean_iou: "Room outline IoU", room_mean_dice: "Room outline Dice",
  room_type_macro_f1: "Room type macro F1", parameter_mae: "Measurement MAE", parameter_rmse: "Measurement RMSE",
  parameter_extraction_rate: "Measurements found", parse_failures: "Drawings that failed", drawings_parsed: "Drawings read",
  map_50: "mAP@0.5", map_50_95: "mAP@0.5:0.95", mean_iou: "Mean IoU", mean_dice: "Mean Dice", mrr: "MRR", map: "MAP",
  r2: "R²", mae: "MAE", mse: "MSE", rmse: "RMSE", mape: "MAPE (%)", roc_auc: "ROC-AUC", pr_auc: "PR-AUC",
  tp: "True positives", tn: "True negatives", fp: "False positives", fn: "False negatives",
};

function metricLabel(k: string): string {
  const [base, ...rest] = k.split(" ");
  const nice = LABELS[base] || base.replace(/_at_(\d+)/, "@$1").replace(/_/g, " ").replace(/^./, (c) => c.toUpperCase());
  return [nice, ...rest].join(" ");
}

function MetricGrid({ metrics, defs }: { metrics: Metrics; defs: Record<string, string> }) {
  const PRIORITY = ["accuracy", "balanced_accuracy", "precision", "recall", "f1", "specificity", "roc_auc", "pr_auc",
    "macro_f1", "micro_f1", "weighted_f1", "mae", "rmse", "r2", "mean_iou", "map_50", "mrr", "map",
    "overall_agreement", "false_pass", "false_fail", "parameter_extraction_rate"];
  const rank = (k: string) => { const i = PRIORITY.indexOf(k.split(" ")[0]); return i < 0 ? 999 : i; };
  const flat: Array<[string, unknown]> = [];
  Object.entries(metrics).forEach(([k, v]) => {
    if (v && typeof v === "object" && !Array.isArray(v)) {
      Object.entries(v as Record<string, unknown>).forEach(([k2, v2]) => {
        if (v2 && typeof v2 === "object") {
          const o = v2 as Record<string, unknown>;
          flat.push([`${k2} (human, n=${o.n ?? "?"})`, o.mean]);
        } else flat.push([`${k2}${k === "automated" ? " (automated)" : ""}`, v2]);
      });
    } else flat.push([k, v]);
  });
  flat.sort((a, b) => rank(a[0]) - rank(b[0]));
  return (
    <dl className="grid grid-cols-2 overflow-hidden rounded-[6px] border-l border-t border-[var(--border-subtle)] sm:grid-cols-3 lg:grid-cols-4">
      {flat.map(([k, v]) => {
        const base = k.split(" ")[0];
        const def = defs[base] || defs[base.replace(/_at_\d+$/, "_at_k")];
        const missing = v === null || v === undefined;
        return (
          <div key={k} className="border-b border-r border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3" title={def}>
            <dt className="truncate text-xs text-[var(--text-muted)]">{metricLabel(k)}</dt>
            <dd className={cn("mt-1 tabular-nums", missing ? "text-sm text-[var(--text-muted)]" : "text-xl font-bold")}>{fmtMetric(base, v)}</dd>
          </div>
        );
      })}
    </dl>
  );
}

function ResultBody({ result, defs, unit }: { result: Result; defs: Record<string, string>; unit?: string }) {
  const c = result.curves || {};
  const perClass = result.per_class || {};
  const nested = "by_rule" in perClass;
  return (
    <div className="space-y-4">
      <MetricGrid metrics={result.metrics} defs={defs} />
      <div className="grid gap-4 lg:grid-cols-2">
        {result.confusion_matrix?.labels?.length ? <ConfusionMatrix {...result.confusion_matrix} /> : null}
        {Array.isArray(c.roc) && c.roc.length > 0 && <CurveChart kind="roc" data={c.roc as Array<{ x: number; y: number }>} />}
        {Array.isArray(c.pr) && c.pr.length > 0 && <CurveChart kind="pr" data={c.pr as Array<{ x: number; y: number }>} />}
        {Array.isArray(c.scatter) && c.scatter.length > 0 && <ScatterTruthChart data={c.scatter as Array<{ x: number; y: number }>} unit={unit} />}
        {Array.isArray(c.residuals) && c.residuals.length > 0 && (
          <BarsChart title="Error for each item" caption="Predicted minus actual. Bars above zero are over-estimates." valueName="Error"
            data={(c.residuals as Array<{ x: number; y: number }>).slice(0, 60).map((d, i) => ({ x: i + 1, y: d.y }))} xLabel="Item" />
        )}
        {Array.isArray(c.recall_at_k) && <BarsChart title="Recall at K" caption="Share of correct passages found in the top K results." domain={[0, 1]} xLabel="K" valueName="Recall"
          data={(c.recall_at_k as Array<{ x: number; y: number | null }>)} />}
        {Array.isArray(c.iou_histogram) && c.iou_histogram.length > 0 && (
          <BarsChart title="Overlap (IoU) distribution" caption="How many regions fall in each overlap band. Right is better." valueName="Regions"
            data={(c.iou_histogram as Array<{ bin: string; count: number }>).map((d) => ({ x: d.bin, y: d.count }))} />
        )}
      </div>
      {Object.keys(perClass).length > 0 && (
        nested ? (
          <div className="grid gap-4 lg:grid-cols-2">
            {Object.entries(perClass).map(([group, rows]) => <PerClassTable key={group} title={group === "by_rule" ? "Agreement by rule" : "Agreement by jurisdiction"} rows={rows as Record<string, Record<string, unknown>>} />)}
          </div>
        ) : (
          <PerClassTable title="Per class / per parameter" rows={perClass} />
        )
      )}
      {result.warnings.length > 0 && (
        <div className="rounded-[6px] border border-dashed border-[var(--border-strong)] p-4">
          <h4 className="mb-2 text-sm font-semibold">Limitations of this result</h4>
          <ul className="list-disc space-y-1 pl-5 text-sm text-[var(--text-secondary)]">
            {result.warnings.map((w) => <li key={w}>{w}</li>)}
          </ul>
        </div>
      )}
    </div>
  );
}

function PerClassTable({ title, rows }: { title: string; rows: Record<string, Record<string, unknown>> }) {
  const cols = Array.from(new Set(Object.values(rows).flatMap((r) => Object.keys(r))));
  return (
    <div className="overflow-x-auto rounded-[6px] border border-[var(--border-subtle)]">
      <table className="w-full text-left text-xs">
        <caption className="px-3 py-2 text-left text-sm font-semibold">{title}</caption>
        <thead className="bg-[var(--bg-panel)] text-[var(--text-muted)]">
          <tr>
            <th className="px-3 py-2 font-medium">Name</th>
            {cols.map((c) => <th key={c} className="px-3 py-2 font-medium">{c.replace(/_/g, " ")}</th>)}
          </tr>
        </thead>
        <tbody>
          {Object.entries(rows).map(([k, r]) => (
            <tr key={k} className="border-t border-[var(--border-subtle)]">
              <td className="px-3 py-2 font-medium">{k}</td>
              {cols.map((c) => <td key={c} className="px-3 py-2 tabular-nums">{fmt(r[c])}</td>)}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const SECTION_TITLE: Record<string, string> = {
  parameters: "Measurements read from the drawing",
  room_segmentation: "Room outlines (segmentation)",
  room_detection: "Rooms found (detection)",
  room_type_classification: "Room type recognition (classification)",
};

function RunResult({ run, defs }: { run: Run; defs: Record<string, string> }) {
  const r = run.result!;
  const [tab, setTab] = useState<string>("summary");
  const sections = Object.entries(r.sections || {}).filter(([, v]) => v);
  useEffect(() => setTab("summary"), [run.id]);
  return (
    <motion.div key={run.id} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.2 }} className="space-y-4" data-testid="eval-result">
      <Card className="p-0">
        <dl className="grid gap-px bg-[var(--border-subtle)] text-sm sm:grid-cols-2 lg:grid-cols-5">
          {[
            ["System", `${run.system_name}`, run.system_version],
            ["Dataset", `${run.dataset?.name ?? "—"} v${run.dataset_version?.version_number ?? "?"}`, run.dataset?.is_synthetic ? "Synthetic data" : "User data"],
            ["Samples evaluated", String(run.sample_count), `${run.prediction_source.startsWith("live") ? "Predictions made now by this app" : "Predictions uploaded"} · ${run.duration_ms.toFixed(0)} ms`],
            ["Ground truth", run.dataset_version?.ground_truth_source || "Not stated", `Checksum ${run.dataset_version?.checksum_sha256.slice(0, 12)}…`],
            ["Result type", run.is_held_out_test ? "Held-out test result" : "Not a held-out test result",
             run.is_held_out_test ? "Every scored record is in the test split" : `Split: ${run.split || "all records"}. Do not report this as a final test score.`],
          ].map(([k, v, sub]) => (
            <div key={k} className="bg-[var(--bg-surface)] p-4">
              <dt className="text-xs text-[var(--text-muted)]">{k}</dt>
              <dd className="mt-0.5 font-semibold">{v}</dd>
              <dd className="text-xs text-[var(--text-muted)]">{sub}</dd>
            </div>
          ))}
        </dl>
      </Card>
      {sections.length > 0 && (
        <div className="flex gap-1.5 overflow-x-auto" role="tablist">
          {[["summary", "Summary"], ...sections.map(([k]) => [k, SECTION_TITLE[k] || k])].map(([k, label]) => (
            <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
              className={cn("shrink-0 rounded-[4px] border px-3 py-1.5 text-sm font-medium", tab === k ? "border-[var(--text-primary)] bg-[var(--text-primary)] text-[var(--bg-canvas)]" : "border-[var(--border-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]")}>
              {label}
            </button>
          ))}
        </div>
      )}
      {tab === "summary" ? <ResultBody result={r} defs={defs} /> : <ResultBody result={r.sections![tab]!} defs={defs} />}
    </motion.div>
  );
}

/* ----------------------------------------------------------------- modals */

function RunModal({ dataset, catalog, onClose, onDone }: { dataset: Dataset | null; catalog?: TaskCatalog; onClose: () => void; onDone: (runId: string) => void }) {
  const pushToast = useAppStore((s) => s.pushToast);
  const [mode, setMode] = useState<string>("");
  const [systemName, setSystemName] = useState("");
  const [systemVersion, setSystemVersion] = useState("1.0");
  const [positive, setPositive] = useState("");
  const [split, setSplit] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (dataset) {
      setMode(dataset.live_evaluators[0] || "uploaded");
      setSystemName("My model");
      setFile(null);
      setSplit("");
      const labels = Object.keys(dataset.latest_version?.quality_report.label_distribution || {});
      setPositive(labels.find((l) => /non|fail|yes|1|true/i.test(l)) || labels[0] || "");
    }
  }, [dataset]);

  const labels = useMemo(() => Object.keys(dataset?.latest_version?.quality_report.label_distribution || {}), [dataset]);
  if (!dataset) return null;
  const embedded = dataset.latest_version?.quality_report.has_embedded_predictions;
  const splits = Object.keys(dataset.latest_version?.split_counts || {}).filter((s) => s !== "unassigned");
  const task = catalog?.tasks[dataset.task_type];

  const go = async () => {
    setBusy(true);
    try {
      let run: Run;
      if (mode !== "uploaded") {
        run = await apiFetch<Run>("/api/evaluation/runs/live", {
          method: "POST",
          body: JSON.stringify({ dataset_version_id: dataset.latest_version!.id, evaluator: mode, split: split || null }),
        });
      } else {
        if (!embedded && !file) throw new Error("This dataset has no predictions in it. Choose a predictions file.");
        if (!systemName.trim()) throw new Error("Name the model or system you are evaluating.");
        const fd = new FormData();
        fd.append("dataset_version_id", dataset.latest_version!.id);
        fd.append("system_name", systemName.trim());
        fd.append("system_version", systemVersion.trim() || "1.0");
        if (split) fd.append("split", split);
        if (dataset.task_type === "classification" && positive) fd.append("config_json", JSON.stringify({ positive_label: positive }));
        if (file) fd.append("predictions", file);
        run = await apiFetch<Run>("/api/evaluation/runs", { method: "POST", body: fd });
      }
      pushToast({ title: "Evaluation finished", description: `${run.sample_count} samples scored`, variant: "success" });
      onDone(run.id);
    } catch (e) {
      pushToast({ title: "Evaluation did not run", description: e instanceof Error ? e.message : "", variant: "error" });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open onClose={onClose} title={`Evaluate: ${dataset.name}`}>
      <div className="space-y-4 text-sm">
        <p className="text-[var(--text-secondary)]">{task?.plain}</p>
        <fieldset className="space-y-2">
          <legend className="mb-1 font-medium">Where the predictions come from</legend>
          {dataset.live_evaluators.map((ev) => (
            <label key={ev} className={cn("flex cursor-pointer gap-3 rounded-[4px] border p-3", mode === ev ? "border-[var(--text-primary)]" : "border-[var(--border-subtle)]")}>
              <input type="radio" name="mode" checked={mode === ev} onChange={() => setMode(ev)} className="mt-0.5 accent-current" />
              <span><b>{EVALUATOR_LABEL[ev]}</b><span className="block text-xs text-[var(--text-muted)]">{catalog?.live_evaluators[ev]}</span></span>
            </label>
          ))}
          {dataset.task_type !== "cad_extraction" && (
            <label className={cn("flex cursor-pointer gap-3 rounded-[4px] border p-3", mode === "uploaded" ? "border-[var(--text-primary)]" : "border-[var(--border-subtle)]")}>
              <input type="radio" name="mode" checked={mode === "uploaded"} onChange={() => setMode("uploaded")} className="mt-0.5 accent-current" />
              <span><b>Use predictions from a file</b><span className="block text-xs text-[var(--text-muted)]">{embedded ? "This dataset already contains predictions, or you can upload a separate file matched by id." : "Upload a CSV or JSON file with an id column and the predicted values."}</span></span>
            </label>
          )}
        </fieldset>
        {mode === "uploaded" && (
          <div className="grid gap-3 sm:grid-cols-2">
            <Input placeholder="Model or system name" value={systemName} onChange={(e) => setSystemName(e.target.value)} />
            <Input placeholder="Version" value={systemVersion} onChange={(e) => setSystemVersion(e.target.value)} />
            {dataset.task_type === "classification" && labels.length === 2 && (
              <label className="sm:col-span-2">
                <span className="mb-1 block font-medium">Which label counts as “positive”?</span>
                <Select className="w-full" value={positive} onChange={(e) => setPositive(e.target.value)}>
                  {labels.map((l) => <option key={l} value={l}>{l}</option>)}
                </Select>
              </label>
            )}
            <label className="sm:col-span-2">
              <span className="mb-1 block font-medium">Predictions file {embedded ? "(optional)" : ""}</span>
              <input type="file" accept=".csv,.json" onChange={(e) => setFile(e.target.files?.[0] || null)} className="block w-full text-sm" />
            </label>
          </div>
        )}
        {splits.length > 0 && (
          <label className="block">
            <span className="mb-1 block font-medium">Which part of the data</span>
            <Select className="w-full" value={split} onChange={(e) => setSplit(e.target.value)}>
              <option value="">All records</option>
              {splits.map((s) => <option key={s} value={s}>{s} ({dataset.latest_version?.split_counts[s]})</option>)}
            </Select>
          </label>
        )}
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button onClick={go} disabled={busy} data-testid="run-evaluation">{busy ? "Evaluating…" : "Run evaluation"}</Button>
        </div>
      </div>
    </Modal>
  );
}

function UploadModal({ open, catalog, onClose, onDone }: { open: boolean; catalog?: TaskCatalog; onClose: () => void; onDone: () => void }) {
  const pushToast = useAppStore((s) => s.pushToast);
  const [name, setName] = useState("");
  const [task, setTask] = useState("classification");
  const [gt, setGt] = useState("");
  const [synthetic, setSynthetic] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const spec = catalog?.tasks[task];

  const go = async () => {
    if (!file || !name.trim()) {
      pushToast({ title: "Add a name and choose a file", variant: "error" });
      return;
    }
    setBusy(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("name", name.trim());
      fd.append("task_type", task);
      fd.append("is_synthetic", String(synthetic));
      if (gt) fd.append("ground_truth_source", gt);
      await apiFetch("/api/evaluation/datasets", { method: "POST", body: fd });
      pushToast({ title: "Dataset uploaded", description: name, variant: "success" });
      onDone();
    } catch (e) {
      pushToast({ title: "Upload failed", description: e instanceof Error ? e.message : "", variant: "error" });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal open={open} onClose={onClose} title="Upload an evaluation dataset">
      <div className="space-y-3 text-sm">
        <Input placeholder="Dataset name" value={name} onChange={(e) => setName(e.target.value)} />
        <Select className="w-full" value={task} onChange={(e) => setTask(e.target.value)}>
          {Object.entries(catalog?.tasks || {}).filter(([k]) => k !== "cad_extraction").map(([k, t]) => <option key={k} value={k}>{t.title}</option>)}
        </Select>
        {spec && (
          <div className="rounded-[4px] bg-[var(--bg-panel)] p-3 text-xs">
            <p className="text-[var(--text-secondary)]">{spec.plain}</p>
            <p className="mt-2"><b>Required fields:</b> {spec.required.join(", ")}{spec.prediction_fields.length ? ` · predictions: ${spec.prediction_fields.join(", ")}` : ""}</p>
            <pre className="mt-2 overflow-x-auto whitespace-pre-wrap text-[11px] text-[var(--text-muted)]">{JSON.stringify(spec.example)}</pre>
          </div>
        )}
        <Input placeholder="Where the correct labels come from (e.g. reviewed by Ar. Mehta, Jan 2026)" value={gt} onChange={(e) => setGt(e.target.value)} />
        <label className="flex items-center gap-2"><input type="checkbox" checked={synthetic} onChange={(e) => setSynthetic(e.target.checked)} className="accent-current" /> This is synthetic (generated) data</label>
        <input type="file" accept=".csv,.json" onChange={(e) => setFile(e.target.files?.[0] || null)} className="block w-full" />
        <div className="flex justify-end gap-2">
          <Button variant="ghost" onClick={onClose}>Cancel</Button>
          <Button onClick={go} disabled={busy}>{busy ? "Uploading…" : "Upload dataset"}</Button>
        </div>
      </div>
    </Modal>
  );
}


/** Record who checked a dataset version's ground-truth labels (the records themselves are not changed). */
function LabelCheck({ dataset, onDone }: { dataset: Dataset; onDone: () => void }) {
  const pushToast = useAppStore((st) => st.pushToast);
  const [open, setOpen] = useState(false);
  const [who, setWho] = useState("");
  const [how, setHow] = useState("");
  const [status, setStatus] = useState("EXPERT_VERIFIED");
  if (!open) return <button className="text-xs underline underline-offset-2" onClick={() => setOpen(true)}>Record label check</button>;
  const save = async () => {
    try {
      await apiFetch(`/api/evaluation/datasets/${dataset.id}/versions/${dataset.latest_version!.id}/label-verification`, {
        method: "POST", body: JSON.stringify({ status, verified_by: who, method: how || null }),
      });
      pushToast({ title: "Label check recorded", variant: "success" });
      setOpen(false);
      onDone();
    } catch (e) {
      pushToast({ title: "Could not record the check", description: e instanceof Error ? e.message : "", variant: "error" });
    }
  };
  return (
    <div className="flex w-full flex-wrap items-center gap-1.5">
      <Select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Label status">
        <option value="EXPERT_VERIFIED">Expert-verified</option>
        <option value="PARTIALLY_VERIFIED">Partly verified</option>
        <option value="UNVERIFIED">Not verified</option>
      </Select>
      <Input className="w-40" placeholder="Checked by (name, role)" value={who} onChange={(e) => setWho(e.target.value)} aria-label="Checked by" />
      <Input className="w-48" placeholder="How (e.g. 2 annotators, adjudicated)" value={how} onChange={(e) => setHow(e.target.value)} aria-label="How labels were checked" />
      <Button size="sm" disabled={who.trim().length < 2} onClick={save}>Save</Button>
    </div>
  );
}
