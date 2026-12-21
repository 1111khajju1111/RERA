"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpenCheck, Download, GraduationCap, RefreshCw } from "lucide-react";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiFetch, downloadProtectedFile } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import { Badge, Button, Card, StatDisplay } from "@/components/ui/primitives";

export interface RoundMetrics {
  n: number; clause_f1: number | null; structural_similarity: number | null; text_similarity: number | null;
  value_accuracy: number | null; exact_rule_rate: number | null;
  pools?: Record<string, { n: number; exact_rate: number | null }>;
}
export interface LearningStatus {
  current_round: number; threshold: number; approved_examples: number; seed_examples: number; lexicon_size: number;
  lexicon: Array<{ word: string; param: string; unit: string; support: number }>;
  pending_pools: { HIGH: number; LOW: number; UNSCORED: number };
  corrections: { approved: number; compared: number; edited: number; edited_share: number | null; mean_similarity_to_final: number | null };
  rounds: Array<{ round: number; created_at: string; approved_examples: number; lexicon_size: number; redrafted: number;
    pool_counts: Record<string, number>; metrics: Record<string, RoundMetrics>; notes?: string | null }>;
  method: string;
  llm: { available: boolean; model?: string; reason?: string | null };
}

const axis = { stroke: "var(--text-muted)", fontSize: 11, tickLine: false } as const;
const tooltipStyle = {
  contentStyle: { background: "var(--bg-elevated)", border: "1px solid var(--border-strong)", borderRadius: 4, fontSize: 12, color: "var(--text-primary)" },
  labelStyle: { color: "var(--text-secondary)" },
  itemStyle: { color: "var(--text-primary)" },
};
const pct = (v: number | null | undefined) => (v === null || v === undefined ? "—" : `${Math.round(v * 100)}%`);

export function LearningLoopPanel({ isAdmin, onRoundDone }: { isAdmin: boolean; onRoundDone?: () => void }) {
  const qc = useQueryClient();
  const pushToast = useAppStore((s) => s.pushToast);
  const [busy, setBusy] = useState(false);
  const q = useQuery({ queryKey: ["studio-learning"], queryFn: () => apiFetch<LearningStatus>("/api/rule-studio/active-learning") });
  const s = q.data;

  const startRound = async () => {
    setBusy(true);
    try {
      const r = await apiFetch<{ round: number; redrafted: number; lexicon_size: number }>("/api/rule-studio/active-learning/rounds", {
        method: "POST", body: JSON.stringify({ extractor: "heuristic" }),
      });
      pushToast({ title: `Round ${r.round} finished`, description: `${r.redrafted} low-confidence draft${r.redrafted === 1 ? "" : "s"} re-drafted with ${r.lexicon_size} learned word${r.lexicon_size === 1 ? "" : "s"}.`, variant: "success" });
      await qc.invalidateQueries({ queryKey: ["studio-learning"] });
      onRoundDone?.();
    } catch (e) {
      pushToast({ title: "Could not start the round", description: e instanceof Error ? e.message : "", variant: "error" });
    } finally {
      setBusy(false);
    }
  };

  const chart = (s?.rounds || []).map((r) => ({
    round: `R${r.round}`,
    variants: r.metrics.phrasing_variants_test?.clause_f1 ?? null,
    development: r.metrics.development?.clause_f1 ?? null,
  }));
  const last = s?.rounds[s.rounds.length - 1];

  return (
    <Card className="space-y-5" data-testid="learning-loop">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="max-w-2xl">
          <h2 className="flex items-center gap-2 text-base font-semibold">
            <GraduationCap className="h-4 w-4" /> 4. Learn from reviews
            {s && <Badge variant="neutral">Round {s.current_round}</Badge>}
          </h2>
          <p className="text-sm text-[var(--text-secondary)]">
            Every rule you approve teaches the converters. The rule-based converter learns new words for each quantity; the AI
            converter gets the most similar approved rules as examples. Drafts at or above {pct(s?.threshold ?? 0.7)} confidence go
            to the High pool, the rest to the Low pool.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" onClick={() => downloadProtectedFile("/api/rule-studio/active-learning/training-pairs.jsonl", "rase_training_pairs.jsonl")}>
            <Download className="h-3.5 w-3.5" /> Training pairs
          </Button>
          <Button size="sm" variant="outline" onClick={() => downloadProtectedFile("/api/rule-studio/export-document?status=APPROVED", "rase_document.yaml")}>
            <Download className="h-3.5 w-3.5" /> Rules as YAML
          </Button>
          {isAdmin && (
            <Button size="sm" onClick={startRound} disabled={busy} data-testid="start-round">
              <RefreshCw className={busy ? "h-3.5 w-3.5 animate-spin" : "h-3.5 w-3.5"} />
              {busy ? "Learning…" : "Start next round"}
            </Button>
          )}
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatDisplay label="Approved examples" value={s?.approved_examples ?? "—"} hint={`plus ${s?.seed_examples ?? 2} built-in examples`} />
        <StatDisplay label="Words learned" value={s?.lexicon_size ?? "—"} hint="new names for quantities" />
        <StatDisplay label="Waiting for review" value={s ? `${s.pending_pools.HIGH} · ${s.pending_pools.LOW}` : "—"} hint="High pool · Low pool" />
        <StatDisplay
          label="Needed a correction"
          value={s?.corrections.compared ? `${s.corrections.edited} of ${s.corrections.compared}` : "—"}
          hint="approved rules the reviewer had to edit"
        />
      </div>

      <div className="grid gap-5 lg:grid-cols-[1.4fr_1fr]">
        <figure className="rounded-[6px] border border-[var(--border-subtle)] p-4">
          <figcaption className="mb-2">
            <span className="text-sm font-semibold">Converter accuracy after each round</span>
            <span className="mt-0.5 block text-xs text-[var(--text-muted)]">
              Clause F1 on reference clauses the converter never learns from. The phrasing set is synthetic and uses wording the
              converter was not built for.
            </span>
          </figcaption>
          {chart.length === 0 ? (
            <p className="flex h-[200px] items-center justify-center rounded-[4px] border border-dashed border-[var(--border-subtle)] text-xs text-[var(--text-muted)]">
              No rounds yet. Approve a few rules, then start a round.
            </p>
          ) : (
            <div style={{ height: 200 }}>
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chart} margin={{ top: 6, right: 12, bottom: 0, left: -18 }}>
                  <CartesianGrid stroke="var(--chart-grid)" vertical={false} />
                  <XAxis dataKey="round" {...axis} />
                  <YAxis domain={[0, 1]} {...axis} />
                  <Tooltip {...tooltipStyle} formatter={(v: number) => (typeof v === "number" ? v.toFixed(3) : v)} />
                  <Legend wrapperStyle={{ fontSize: 11 }} />
                  <Line type="monotone" dataKey="variants" name="New wording (synthetic)" stroke="var(--chart-1)" strokeWidth={2} dot={{ r: 3 }} animationDuration={450} />
                  <Line type="monotone" dataKey="development" name="Development clauses" stroke="var(--chart-2)" strokeDasharray="4 4" strokeWidth={2} dot={{ r: 3 }} animationDuration={450} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
          {last && (
            <p className="mt-2 text-xs text-[var(--text-muted)]">
              Round {last.round}: {last.redrafted} drafts re-drafted · new wording F1 {last.metrics.phrasing_variants_test?.clause_f1?.toFixed(3) ?? "—"} ·
              exact rules {pct(last.metrics.phrasing_variants_test?.exact_rule_rate)}
            </p>
          )}
        </figure>

        <div className="rounded-[6px] border border-[var(--border-subtle)] p-4">
          <h3 className="flex items-center gap-2 text-sm font-semibold"><BookOpenCheck className="h-4 w-4" /> Words learned from approved rules</h3>
          <p className="mb-3 text-xs text-[var(--text-muted)]">A word that ever names two different quantities is dropped instead of guessed.</p>
          {!s?.lexicon.length ? (
            <p className="text-xs text-[var(--text-muted)]">Nothing learned yet.</p>
          ) : (
            <ul className="flex max-h-[180px] flex-wrap gap-1.5 overflow-y-auto" data-testid="lexicon">
              {s.lexicon.map((w) => (
                <li key={w.word} className="rounded-[3px] border border-[var(--border-subtle)] px-2 py-0.5 text-xs" title={`${w.support} approved rule${w.support === 1 ? "" : "s"}`}>
                  <b>{w.word}</b> <span className="text-[var(--text-muted)]">→ {w.param}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
      {!isAdmin && <p className="text-xs text-[var(--text-muted)]">Only an administrator can start a learning round.</p>}
    </Card>
  );
}

export function ConfidenceBadge({ score, pool }: { score?: number | null; pool?: string | null }) {
  if (score === null || score === undefined || !pool) return null;
  return (
    <Badge variant={pool === "HIGH" ? "pass" : "unknown"} className="tabular-nums">
      {pool === "HIGH" ? "High" : "Low"} {Math.round(score * 100)}%
    </Badge>
  );
}

const SIGNAL_LABELS: Record<string, string> = {
  grounded: "Numbers found in the text",
  coverage: "Numbers in the text used",
  exceptions: "Exceptions handled",
  agreement: "Converters agree",
};

export function ConfidencePanel({ score, pool, signals, round, examplesUsed, edited }: {
  score?: number | null; pool?: string | null; signals?: Record<string, unknown>; round?: number; examplesUsed?: number; edited?: boolean;
}) {
  if (score === null || score === undefined) return null;
  const reasons = Array.isArray(signals?.reasons) ? (signals?.reasons as string[]) : [];
  const entries = Object.keys(SIGNAL_LABELS)
    .filter((k) => typeof signals?.[k] === "number")
    .map((k) => [k, signals?.[k] as number] as [string, number]);
  return (
    <div className="rounded-[6px] border border-[var(--border-subtle)] p-4" data-testid="confidence-panel">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">How sure is the converter?</h3>
        <div className="flex flex-wrap gap-1.5">
          <ConfidenceBadge score={score} pool={pool} />
          {edited && <Badge variant="info">Edited by reviewer</Badge>}
          <Badge variant="neutral">Round {round ?? 0}</Badge>
          {examplesUsed ? <Badge variant="neutral">{examplesUsed} approved example{examplesUsed === 1 ? "" : "s"} used</Badge> : null}
        </div>
      </div>
      <div className="mt-3 grid gap-2 sm:grid-cols-4">
        {entries.map(([k, v]) => (
          <div key={k} className="text-xs">
            <div className="mb-1 flex justify-between text-[var(--text-secondary)]"><span>{SIGNAL_LABELS[k] || k}</span><span className="tabular-nums">{Math.round(v * 100)}%</span></div>
            <div className="h-1.5 rounded-full bg-[var(--bg-panel)]">
              <div className="h-1.5 rounded-full bg-[var(--text-primary)]" style={{ width: `${Math.round(v * 100)}%` }} />
            </div>
          </div>
        ))}
      </div>
      {reasons.length > 0 && (
        <ul className="mt-3 list-disc space-y-0.5 pl-5 text-xs text-[var(--text-secondary)]">
          {reasons.map((r) => <li key={r}>{r}</li>)}
        </ul>
      )}
      <p className="mt-2 text-[11px] text-[var(--text-muted)]">
        An estimate from the draft itself, not a check against the official text. A High score can still be wrong; always review.
      </p>
    </div>
  );
}
