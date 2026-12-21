"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Wrench,
  Check,
  X,
  Undo2,
  RefreshCw,
  Bot,
  Send,
  Trash2,
} from "lucide-react";
import { Badge, Button, Card, Input } from "@/components/ui/primitives";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import type { ChatMessage, CorrectionProposal } from "@/types";

const SAFETY_TEXT: Record<string, string> = {
  prompt_injection_attempt: "your message asked the assistant to override its rules",
  approval_language: "the answer used approval wording",
  contradicts_rule_engine: "the answer contradicted the rule engine, so a correction was added",
  unsupported_references: "the answer cited clauses not found in the sources",
};

export function ChatAndCorrectionsTab({
  projectId,
  ragEnabled,
  onRechecked,
}: {
  projectId: string;
  ragEnabled: boolean;
  onRechecked: () => void;
}) {
  const queryClient = useQueryClient();
  const pushToast = useAppStore((s) => s.pushToast);
  const [question, setQuestion] = useState("");
  const [sending, setSending] = useState(false);
  const [mode, setMode] = useState<"simple" | "technical">("simple");

  const { data: proposals, refetch: refetchProposals } = useQuery({
    queryKey: ["corrections", projectId],
    queryFn: () =>
      apiFetch<CorrectionProposal[]>(`/api/corrections/project/${projectId}`),
  });

  const { data: messages, refetch: refetchChat } = useQuery({
    queryKey: ["chat-history", projectId],
    queryFn: () =>
      apiFetch<ChatMessage[]>(`/api/chat/project/${projectId}/history`),
  });

  const handleGenerateProposals = async () => {
    try {
      await apiFetch(`/api/corrections/project/${projectId}/generate`, {
        method: "POST",
      });
      await refetchProposals();
      pushToast({ title: "Correction proposals generated", variant: "success" });
    } catch (err) {
      pushToast({
        title: "Failed generating corrections",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    }
  };

  const handleDecide = async (
    proposalId: string,
    decision: "ACCEPTED" | "REJECTED"
  ) => {
    try {
      await apiFetch(`/api/corrections/${proposalId}/decide`, {
        method: "POST",
        body: JSON.stringify({ decision }),
      });
      await refetchProposals();
      pushToast({ title: `Proposal ${decision}`, variant: "info" });
    } catch (err) {
      pushToast({
        title: "Decision failed",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    }
  };

  const handleUndo = async () => {
    try {
      await apiFetch(`/api/corrections/project/${projectId}/undo`, {
        method: "POST",
      });
      await refetchProposals();
      pushToast({ title: "Reverted last correction decision", variant: "info" });
    } catch (err) {
      pushToast({
        title: "Nothing to undo",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    }
  };

  const handleRecheck = async () => {
    try {
      const res = await apiFetch<{ status: string; note?: string }>(
        `/api/corrections/project/${projectId}/recheck`,
        { method: "POST" }
      );
      onRechecked();
      pushToast({
        title: "Proposed Compliance Rechecked",
        description: res.note || res.status,
        variant: "success",
      });
    } catch (err) {
      pushToast({
        title: "Recheck failed",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    }
  };

  const handleSendChat = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim()) return;
    setSending(true);
    try {
      await apiFetch(`/api/chat/project/${projectId}`, {
        method: "POST",
        body: JSON.stringify({ message: question.trim(), mode }),
      });
      setQuestion("");
      await refetchChat();
    } catch (err) {
      pushToast({
        title: "Chat failed",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setSending(false);
    }
  };

  const handleClearChat = async () => {
    await apiFetch(`/api/chat/project/${projectId}/history`, {
      method: "DELETE",
    });
    await queryClient.invalidateQueries({
      queryKey: ["chat-history", projectId],
    });
    pushToast({ title: "Chat history cleared", variant: "info" });
  };

  const quickPrompts = [
    "Why did my building fail checks?",
    "What is the measured front setback?",
    "How can I fix the corridor & setback violations?",
    "Summarize my compliance report.",
  ];

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      {/* Automated Fault Correction */}
      <Card className="lg:col-span-6">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Wrench className="h-4 w-4 text-[var(--accent-primary)]" />
            <h3 className="text-sm font-semibold">
              Automated Non-Destructive Corrections
            </h3>
          </div>
          <div className="flex gap-1.5">
            <Button size="sm" onClick={handleGenerateProposals}>
              Generate Proposals
            </Button>
            <Button size="sm" variant="outline" onClick={handleUndo}>
              <Undo2 className="h-3.5 w-3.5" />
              Undo
            </Button>
            <Button size="sm" variant="secondary" onClick={handleRecheck}>
              <RefreshCw className="h-3.5 w-3.5" />
              Recheck
            </Button>
          </div>
        </div>

        <p className="mb-3 text-[11px] text-[var(--text-secondary)]">
          Proposals operate on a separate revision layer — original DXF files
          are never overwritten. Professional engineer sign-off required.
        </p>

        {!proposals?.length ? (
          <div className="surface-panel p-5 text-center text-xs text-[var(--text-secondary)]">
            No correction proposals yet. Run compliance checks and click{" "}
            <strong>Generate Proposals</strong>.
          </div>
        ) : (
          <div className="max-h-[460px] space-y-3 overflow-y-auto pr-1">
            {proposals.map((p) => (
              <div key={p.id} className="surface-panel p-3.5 text-xs">
                <div className="flex items-start justify-between gap-2">
                  <span className="font-semibold">{p.title}</span>
                  <Badge
                    variant={
                      p.status === "ACCEPTED"
                        ? "pass"
                        : p.status === "REJECTED"
                          ? "fail"
                          : "review"
                    }
                  >
                    {p.status}
                  </Badge>
                </div>
                <p className="mt-1 text-[var(--text-secondary)]">
                  {p.rationale}
                </p>

                <div className="mt-2 grid grid-cols-2 gap-2 rounded bg-[var(--bg-surface)] p-2 text-[11px]">
                  <div>
                    <span className="text-[var(--text-secondary)]">
                      Original:{" "}
                    </span>
                    <strong className="text-[var(--status-fail)]">
                      {String(p.original_parameters.value ?? "-")}{" "}
                      {String(p.original_parameters.unit ?? "")}
                    </strong>
                  </div>
                  <div>
                    <span className="text-[var(--text-secondary)]">
                      Proposed:{" "}
                    </span>
                    <strong className="text-[var(--status-pass)]">
                      {String(p.proposed_parameters.value ?? "-")}{" "}
                      {String(p.proposed_parameters.unit ?? "")}
                    </strong>
                  </div>
                </div>

                <div className="mt-2.5 flex gap-2">
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => handleDecide(p.id, "ACCEPTED")}
                  >
                    <Check className="h-3.5 w-3.5 text-[var(--status-pass)]" />
                    Accept
                  </Button>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => handleDecide(p.id, "REJECTED")}
                  >
                    <X className="h-3.5 w-3.5 text-[var(--status-fail)]" />
                    Reject
                  </Button>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* RERA AUDITOR AI ASSISTANT */}
      <Card className="flex flex-col lg:col-span-6">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Bot className="h-4 w-4 text-[var(--accent-primary)]" />
            <h3 className="text-sm font-semibold">RERA AUDITOR AI ASSISTANT</h3>
          </div>
          <div className="flex items-center gap-2">
            <Badge variant={ragEnabled ? "pass" : "unknown"}>
              RAG: {ragEnabled ? "ON" : "OFF"}
            </Badge>
            <Button size="sm" variant="ghost" onClick={handleClearChat}>
              <Trash2 className="h-3.5 w-3.5" />
            </Button>
          </div>
        </div>

        <div className="mb-2 flex flex-wrap gap-1.5">
          {quickPrompts.map((qp) => (
            <button
              key={qp}
              onClick={() => setQuestion(qp)}
              className="rounded-full border border-[var(--border-subtle)] bg-[var(--bg-panel)] px-2.5 py-1 text-[11px] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            >
              {qp}
            </button>
          ))}
        </div>

        <div className="surface-panel mb-3 flex-1 space-y-2.5 overflow-y-auto p-3 max-h-80 min-h-64">
          {!messages?.length ? (
            <p className="text-xs text-[var(--text-secondary)]">
              Ask about extracted measurements, failed compliance rules,
              applicable regulations, or correction suggestions.
            </p>
          ) : (
            messages.map((m) => (
              <div
                key={m.id}
                className={`rounded-lg p-2.5 text-xs ${
                  m.role === "user"
                    ? "ml-8 bg-[var(--accent-soft)] text-[var(--text-primary)]"
                    : "mr-4 bg-[var(--bg-surface)] border border-[var(--border-subtle)]"
                }`}
              >
                <div className="mb-1 flex items-center justify-between text-[10px] text-[var(--text-secondary)]">
                  <span className="font-semibold uppercase">
                    {m.role === "user" ? "Engineer" : "RERA AUDITOR AI"}
                  </span>
                  {m.role === "assistant" && (
                    <span>
                      {m.rag_used ? "RAG Grounded" : "No RAG"} •{" "}
                      {m.model_used || "Groq"}
                    </span>
                  )}
                </div>
                <p className="whitespace-pre-wrap">{m.content}</p>
                {m.role === "assistant" && (m.safety_flags?.length ?? 0) > 0 && (
                  <p className="mt-2 rounded-[4px] border border-dashed border-[var(--border-strong)] px-2 py-1 text-[11px]" data-testid="safety-flags">
                    Checked by the app: {m.safety_flags!.map((f) => SAFETY_TEXT[f] || f).join(" · ")}. The rule engine&apos;s results are unchanged.
                  </p>
                )}
                {m.citations_json?.length > 0 && (
                  <div className="mt-2 space-y-1.5 border-t border-[var(--border-subtle)] pt-2 text-[11px]">
                    <div className="font-semibold text-[var(--accent-primary)]">
                      Retrieved Regulatory Citations:
                    </div>
                    {m.citations_json.map((c) => (
                      <div
                        key={c.index}
                        className="rounded bg-[var(--bg-panel)] p-2 text-[10px]"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-1 font-semibold text-[var(--text-primary)]">
                          <span>
                            [{c.index}] {c.title}
                          </span>
                          <span className="text-[var(--accent-primary)]">
                            {c.clause || "General"} • Page {c.page || "N/A"}
                            {c.jurisdiction ? ` • ${c.jurisdiction}` : ""}
                            {c.effective_date ? ` • effective ${c.effective_date}` : ""}
                            {` • ${c.verification_status === "VERIFIED" ? "verified source" : "not yet verified"}`}
                            {c.similarity !== undefined
                              ? ` • ${(c.similarity * 100).toFixed(0)}%`
                              : ""}
                          </span>
                        </div>
                        {c.authority && (
                          <div className="text-[var(--text-secondary)]">
                            Authority: {c.authority}
                            {c.source_url ? (
                              <>
                                {" "}
                                •{" "}
                                <a
                                  href={c.source_url}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="text-[var(--accent-primary)] underline"
                                >
                                  Source
                                </a>
                              </>
                            ) : null}
                          </div>
                        )}
                        {c.excerpt && (
                          <p className="mt-1 line-clamp-2 text-[var(--text-secondary)]">
                            {c.excerpt}
                          </p>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))
          )}
        </div>

        <div className="mb-2 flex items-center gap-2 text-xs" role="radiogroup" aria-label="Explanation style">
          <span className="text-[var(--text-muted)]">Explain it</span>
          {(["simple", "technical"] as const).map((m) => (
            <button
              key={m}
              type="button"
              role="radio"
              aria-checked={mode === m}
              onClick={() => setMode(m)}
              className={`rounded-[4px] border px-2.5 py-1 font-semibold ${mode === m ? "border-[var(--text-primary)] bg-[var(--text-primary)] text-[var(--bg-canvas)]" : "border-[var(--border-subtle)] text-[var(--text-secondary)]"}`}
            >
              {m === "simple" ? "Simply" : "Technically"}
            </button>
          ))}
        </div>
        <form onSubmit={handleSendChat} className="flex gap-2">
          <Input
            placeholder="Ask in plain English, e.g. why did my front setback fail?"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
          <Button type="submit" disabled={sending}>
            <Send className="h-4 w-4" />
          </Button>
        </form>
      </Card>
    </div>
  );
}
