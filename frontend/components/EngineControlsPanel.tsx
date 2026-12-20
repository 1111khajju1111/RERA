"use client";

import React, { useState } from "react";
import { ShieldCheck, BookOpenCheck, AlertCircle } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import type { ProjectSettings } from "@/types";
import { AnimatedSwitch, Badge, Card } from "@/components/ui/primitives";

export function EngineControlsPanel({
  projectId,
  settings,
  onUpdated,
  compact = false,
}: {
  projectId: string;
  settings: ProjectSettings;
  onUpdated: (next: ProjectSettings) => void;
  compact?: boolean;
}) {
  const pushToast = useAppStore((s) => s.pushToast);
  const [busyRule, setBusyRule] = useState(false);
  const [busyRag, setBusyRag] = useState(false);
  const [busyUnverified, setBusyUnverified] = useState(false);

  const handleToggleUnverified = async (next: boolean) => {
    setBusyUnverified(true);
    try {
      const updated = await apiFetch<ProjectSettings>(`/api/projects/${projectId}/settings`, {
        method: "PATCH",
        body: JSON.stringify({ include_unverified_rules: next }),
      });
      onUpdated(updated);
      pushToast({
        title: next ? "Unverified rules included" : "Only verified rules will be checked",
        description: next
          ? "Results from rules not yet checked against official documents are labelled as such."
          : "Rules that have not been verified against official documents will be skipped.",
        variant: "info",
      });
    } catch (err) {
      pushToast({ title: "Could not change this setting", description: err instanceof Error ? err.message : "Server error", variant: "error" });
    } finally {
      setBusyUnverified(false);
    }
  };

  const handleToggleRuleEngine = async (next: boolean) => {
    setBusyRule(true);
    try {
      const updated = await apiFetch<ProjectSettings>(
        `/api/projects/${projectId}/settings/rule-engine`,
        {
          method: "PUT",
          body: JSON.stringify({ enabled: next }),
        }
      );
      onUpdated(updated);
      pushToast({
        title: `Compliance Rule Engine ${next ? "ON" : "OFF"}`,
        description: next
          ? "Deterministic rules will execute on compliance runs."
          : "Rule evaluation paused. Existing findings are preserved.",
        variant: "info",
      });
    } catch (err) {
      pushToast({
        title: "Failed to update Rule Engine state",
        description: err instanceof Error ? err.message : "Server error",
        variant: "error",
      });
    } finally {
      setBusyRule(false);
    }
  };

  const handleToggleRag = async (next: boolean) => {
    setBusyRag(true);
    try {
      const updated = await apiFetch<ProjectSettings>(
        `/api/projects/${projectId}/settings/rag`,
        {
          method: "PUT",
          body: JSON.stringify({ enabled: next }),
        }
      );
      onUpdated(updated);
      pushToast({
        title: `Regulatory RAG ${next ? "ON" : "OFF"}`,
        description: next
          ? "Vector clause retrieval enabled for findings and AI chat."
          : "Vector retrieval disabled; AI will not cite stored regulatory passages.",
        variant: "info",
      });
    } catch (err) {
      pushToast({
        title: "Failed to update RAG state",
        description: err instanceof Error ? err.message : "Server error",
        variant: "error",
      });
    } finally {
      setBusyRag(false);
    }
  };

  const modeLabel =
    settings.rule_engine_enabled && settings.rag_enabled
      ? "Full Compliance + Regulatory Evidence"
      : settings.rule_engine_enabled && !settings.rag_enabled
        ? "Deterministic Rules Only (RAG Off)"
        : !settings.rule_engine_enabled && settings.rag_enabled
          ? "Regulatory Search & AI Only (Rules Off)"
          : "Standby Mode (Both Engines Off)";

  return (
    <Card className={compact ? "p-4" : "p-5"}>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-[var(--accent-primary)]" />
          <h3 className="text-sm font-semibold text-[var(--text-primary)]">
            Engine Execution Controls
          </h3>
        </div>
        <Badge
          variant={
            settings.rule_engine_enabled && settings.rag_enabled
              ? "pass"
              : !settings.rule_engine_enabled && !settings.rag_enabled
                ? "unknown"
                : "info"
          }
        >
          {modeLabel}
        </Badge>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <div className="surface-panel p-3.5">
          <AnimatedSwitch
            checked={settings.rule_engine_enabled}
            onChange={handleToggleRuleEngine}
            disabled={busyRule}
            label="Building Compliance Rule Engine"
            description={
              settings.rule_engine_enabled
                ? "Checks each measurement against the rules. Results: pass, fail, not detected, needs review or not applicable."
                : "Compliance Rule Engine is disabled. Existing findings preserved."
            }
            testId="toggle-rule-engine"
          />
        </div>

        <div className="surface-panel p-3.5">
          <AnimatedSwitch
            checked={settings.rag_enabled}
            onChange={handleToggleRag}
            disabled={busyRag}
            label="RAG (Regulatory Retrieval)"
            description={
              settings.rag_enabled
                ? "Finds the regulation text behind each result and lets the assistant cite it."
                : "Regulatory retrieval disabled. No vector passages injected into AI."
            }
            testId="toggle-rag"
          />
        </div>

        <div className="surface-panel p-3.5">
          <AnimatedSwitch
            checked={settings.include_unverified_rules ?? true}
            onChange={handleToggleUnverified}
            disabled={busyUnverified}
            label="Include unverified rules"
            description={
              (settings.include_unverified_rules ?? true)
                ? "Rules not yet checked against official documents are used, and every result says so."
                : "Only rules verified against official documents are used."
            }
            testId="toggle-unverified"
          />
        </div>
      </div>

      {!settings.rule_engine_enabled && (
        <div className="mt-3 flex items-center gap-2 status-review rounded-[4px] px-3 py-2 text-xs">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>
            <strong>Compliance Rule Engine is disabled.</strong> New rule checks
            will not run until re-enabled; previously stored findings remain
            intact.
          </span>
        </div>
      )}
      {!settings.rag_enabled && (
        <div className="mt-2 flex items-center gap-2 rounded-[4px] border border-dotted border-[var(--border-strong)] px-3 py-2 text-xs text-[var(--text-secondary)]">
          <BookOpenCheck className="h-4 w-4 shrink-0" />
          <span>
            Regulatory retrieval (RAG) is disabled. Deterministic rules still
            evaluate independently when enabled.
          </span>
        </div>
      )}
    </Card>
  );
}
