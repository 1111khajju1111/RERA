"use client";

import React, { useState } from "react";
import { ShieldCheck, BookOpenCheck, AlertCircle } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import type { ProjectSettings } from "@/types";
import { AnimatedSwitch, Badge, Callout, Card, cn } from "@/components/ui/primitives";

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

  const rows = [
    {
      key: "rule",
      checked: settings.rule_engine_enabled,
      onChange: handleToggleRuleEngine,
      disabled: busyRule,
      label: "Building Compliance Rule Engine",
      description: settings.rule_engine_enabled
        ? "Checks each measurement against the rules. Results: pass, fail, not detected, needs review or not applicable."
        : "Compliance Rule Engine is disabled. Existing findings preserved.",
      testId: "toggle-rule-engine",
    },
    {
      key: "rag",
      checked: settings.rag_enabled,
      onChange: handleToggleRag,
      disabled: busyRag,
      label: "RAG (Regulatory Retrieval)",
      description: settings.rag_enabled
        ? "Finds the regulation text behind each result and lets the assistant cite it."
        : "Regulatory retrieval disabled. No vector passages injected into AI.",
      testId: "toggle-rag",
    },
    {
      key: "unverified",
      checked: settings.include_unverified_rules ?? true,
      onChange: handleToggleUnverified,
      disabled: busyUnverified,
      label: "Include unverified rules",
      description: (settings.include_unverified_rules ?? true)
        ? "Rules not yet checked against official documents are used, and every result says so."
        : "Only rules verified against official documents are used.",
      testId: "toggle-unverified",
    },
  ];

  return (
    <Card padding="none" className="overflow-hidden">
      <div className={cn("flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-subtle)]", compact ? "px-5 py-4" : "px-6 py-5")}>
        <div className="flex items-center gap-3">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--accent-soft)] text-[var(--accent-primary)]">
            <ShieldCheck className="h-4 w-4" />
          </span>
          <div>
            <h3 className="text-[15px] font-semibold text-[var(--text-primary)]">
              Engine Execution Controls
            </h3>
            <p className="text-[13px] text-[var(--text-secondary)]">Choose which engines run when this project is audited.</p>
          </div>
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

      <div className="grid divide-y divide-[var(--border-subtle)] @2xl:grid-cols-3 md:divide-x md:divide-y-0">
        {rows.map((r) => (
          <div key={r.key} className={compact ? "px-5 py-4" : "px-6 py-5"}>
            <AnimatedSwitch
              checked={r.checked}
              onChange={r.onChange}
              disabled={r.disabled}
              label={r.label}
              description={r.description}
              testId={r.testId}
            />
          </div>
        ))}
      </div>

      {(!settings.rule_engine_enabled || !settings.rag_enabled) && (
        <div className={cn("space-y-2 border-t border-[var(--border-subtle)]", compact ? "px-5 py-4" : "px-6 py-4")}>
          {!settings.rule_engine_enabled && (
            <Callout tone="warning" icon={<AlertCircle />}>
              <strong className="text-[var(--status-review)]">Compliance Rule Engine is disabled.</strong> New rule checks
              will not run until re-enabled; previously stored findings remain
              intact.
            </Callout>
          )}
          {!settings.rag_enabled && (
            <Callout tone="neutral" icon={<BookOpenCheck />}>
              Regulatory retrieval (RAG) is disabled. Deterministic rules still
              evaluate independently when enabled.
            </Callout>
          )}
        </div>
      )}
    </Card>
  );
}
