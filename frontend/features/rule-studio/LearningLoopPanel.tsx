"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { BookOpenCheck, Download, GraduationCap, RefreshCw } from "lucide-react";
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiFetch, downloadProtectedFile } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import { useChartColors } from "@/hooks/useChartColors";
import { Badge, Button, Callout, Card, CardHeader, StatDisplay, cn } from "@/components/ui/primitives";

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

const axis = { fontSize: 12, tickLine: false, axisLine: false } as const;
const pct = (v: number | null | undefined) => (v === null || v === undefined ? "—" : `${Math.round(v * 100)}%`);

export function LearningLoopPanel({ isAdmin, onRoundDone }: { isAdmin: boolean; onRoundDone?: () => void }) {
  const qc = useQueryClient();
  const cc = useChartColors();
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
      pushToast({
        title: `Round ${r.round} finished`,
        description: `${r.redrafted} low-confidence draft${r.redrafted === 1 ? "" : "s"} re-drafted with ${r.lexicon_size} learned word${r.lexicon_size === 1 ? "" : "s"}.`,
        variant: "success",
      });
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
    <Card className="flex flex-col gap-6" data-testid="learning-loop">
      <CardHeader
        className="mb-0"
        icon={<GraduationCap />}
        title={<span className="flex flex-wrap items-center gap-2">4. Learn from reviews {s && <Badge variant="accent">Round {s.current_round}</Badge>}</span>}
        description={`Every rule you approve teaches the converters. The rule-based converter learns new words for each quantity; the AI converter gets the most similar approved rules as examples. Drafts at or above ${pct(s?.threshold ?? 0.7)} confidence go to the High pool, the rest to the Low pool.`}
        actions={
          <>
            <Button size="sm" variant="secondary" onClick={() => downloadProtectedFile("/api/rule-studio/active-learning/training-pairs.jsonl", "rase_training_pairs.jsonl")}>
              <Download className="h-3.5 w-3.5" /> Training pairs
            </Button>
            <Button size="sm" variant="secondary" onClick={() => downloadProtectedFile("/api/rule-studio/export-document?status=APPROVED", "rase_document.yaml")}>
              <Download className="h-3.5 w-3.5" /> Rules as YAML
            </Button>
            {isAdmin && (
              <Button size="sm" onClick={startRound} loading={busy} data-testid="start-round">
                {!busy && <RefreshCw className="h-3.5 w-3.5" />}
                {busy ? "Learning…" : "Start next round"}
              </Button>
            )}
          </>
        }
      />

      <div className="grid gap-4 @xl:grid-cols-2 @5xl:grid-cols-4">
        <StatDisplay label="Approved examples" value={s?.approved_examples ?? "—"} hint={`plus ${s?.seed_examples ?? 2} built-in examples`} />
        <StatDisplay label="Words learned" value={s?.lexicon_size ?? "—"} hint="new names for quantities" />
        <StatDisplay label="Waiting for review" value={s ? `${s.pending_pools.HIGH} · ${s.pending_pools.LOW}` : "—"} hint="High pool · Low pool" />
        <StatDisplay
          label="Needed a correction"
          value={s?.corrections.compared ? `${s.corrections.edited} of ${s.corrections.compared}` : "—"}
          hint="approved rules the reviewer had to edit"
        />
      </div>

      <div className="grid gap-5 @4xl:grid-cols-[1.4fr_1fr]">
        <figure className="rounded-[16px] bg-[var(--bg-panel)] p-5">
          <figcaption className="mb-3">
            <span className="text-[15px] font-semibold tracking-[-0.015em]">Converter accuracy after each round</span>
            <span className="mt-0.5 block text-[13px] text-[var(--text-secondary)]">
              Clause F1 on reference clauses the converter never learns from. The new-wording set is synthetic and uses words the
              converter was not built for.
            </span>
          </figcaption>
          {chart.length === 0 ? (
            <p className="flex h-[200px] items-center justify-center rounded-[12px] bg-[var(--bg-surface)] text-[13px] text-[var(--text-muted)]">
              No rounds yet. Approve a few rules, then start a round.
            </p>
          ) : (
            <div style={{ height: 210 }}>
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chart} margin={{ top: 6, right: 12, bottom: 0, left: 0 }}>
                  <CartesianGrid stroke={cc.grid} vertical={false} />
                  <XAxis dataKey="round" {...axis} stroke={cc.axis} />
                  <YAxis domain={[0, 1]} {...axis} stroke={cc.axis} width={34} />
                  <Tooltip formatter={(v: number) => (typeof v === "number" ? v.toFixed(3) : v)} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Line type="monotone" dataKey="variants" name="New wording (synthetic)" stroke={cc.c1} strokeWidth={2.25} dot={{ r: 3 }} animationDuration={450} />
                  <Line type="monotone" dataKey="development" name="Development clauses" stroke={cc.c2} strokeDasharray="4 4" strokeWidth={2.25} dot={{ r: 3 }} animationDuration={450} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
          {last && (
            <p className="mt-2 text-xs text-[var(--text-muted)]">
              Round {last.round}: {last.redrafted} drafts re-drafted · new-wording F1 {last.metrics.phrasing_variants_test?.clause_f1?.toFixed(3) ?? "—"} ·
              exact rules {pct(last.metrics.phrasing_variants_test?.exact_rule_rate)}
            </p>
          )}
        </figure>

        <div className="rounded-[16px] bg-[var(--bg-panel)] p-5">
          <h3 className="flex items-center gap-2 text-[15px] font-semibold"><BookOpenCheck className="h-4 w-4 text-[var(--accent-primary)]" /> Words learned from approved rules</h3>
          <p className="mb-3 mt-0.5 text-xs text-[var(--text-muted)]">A word that ever names two different quantities is dropped instead of guessed.</p>
          {!s?.lexicon.length ? (
            <p className="text-[13px] text-[var(--text-muted)]">Nothing learned yet.</p>
          ) : (
            <ul className="flex max-h-[190px] flex-wrap gap-1.5 overflow-y-auto" data-testid="lexicon">
              {s.lexicon.map((w) => (
                <li key={w.word} className="rounded-full bg-[var(--bg-surface)] px-2.5 py-1 text-xs shadow-[var(--shadow-card)]" title={`${w.support} approved rule${w.support === 1 ? "" : "s"}`}>
                  <b className="font-semibold">{w.word}</b> <span className="text-[var(--text-muted)]">→ {w.param}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
      {!isAdmin && <Callout tone="neutral">Only an administrator can start a learning round.</Callout>}
    </Card>
  );
}

export function ConfidenceBadge({ score, pool }: { score?: number | null; pool?: string | null }) {
  if (score === null || score === undefined || !pool) return null;
  return (
    <Badge variant={pool === "HIGH" ? "pass" : "review"} className="tabular-nums">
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
    <div className="rounded-[16px] bg-[var(--bg-panel)] p-5" data-testid="confidence-panel">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-[15px] font-semibold">How sure is the converter?</h3>
        <div className="flex flex-wrap gap-1.5">
          <ConfidenceBadge score={score} pool={pool} />
          {edited && <Badge variant="accent">Edited by reviewer</Badge>}
          <Badge variant="neutral">Round {round ?? 0}</Badge>
          {examplesUsed ? <Badge variant="neutral">{examplesUsed} approved example{examplesUsed === 1 ? "" : "s"} used</Badge> : null}
        </div>
      </div>
      <div className="mt-4 grid gap-3 @2xl:grid-cols-2">
        {entries.map(([k, v]) => (
          <div key={k} className="text-xs">
            <div className="mb-1.5 flex justify-between text-[var(--text-secondary)]"><span>{SIGNAL_LABELS[k] || k}</span><span className="tabular-nums">{Math.round(v * 100)}%</span></div>
            <div className="h-1.5 rounded-full bg-[var(--fill-secondary)]">
              <div className={cn("h-1.5 rounded-full", v >= 0.7 ? "bg-[var(--status-pass)]" : "bg-[var(--status-review)]")} style={{ width: `${Math.round(v * 100)}%` }} />
            </div>
          </div>
        ))}
      </div>
      {reasons.length > 0 && (
        <ul className="mt-3 list-disc space-y-0.5 pl-5 text-xs text-[var(--text-secondary)]">
          {reasons.map((r) => <li key={r}>{r}</li>)}
        </ul>
      )}
      <p className="mt-3 text-[11.5px] text-[var(--text-muted)]">
        An estimate from the draft itself, not a check against the official text. A High score can still be wrong; always review.
      </p>
    </div>
  );
}
