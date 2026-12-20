"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowUp, Bot, ExternalLink, ShieldAlert, Sparkles, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ProjectRequiredGate } from "@/components/ProjectRequiredGate";
import { Badge, IconButton, PageHeader, SegmentedControl, cn } from "@/components/ui/primitives";
import { useActiveProject } from "@/hooks/useActiveProject";
import { apiFetch } from "@/lib/api";
import { timeAgo } from "@/lib/format";
import { useAppStore } from "@/stores/useAppStore";
import type { ChatMessage } from "@/types";

const SAFETY_TEXT: Record<string, string> = {
  prompt_injection_attempt: "your message asked the assistant to override its rules",
  approval_language: "the answer used approval wording",
  contradicts_rule_engine: "the answer contradicted the rule engine, so a correction was added",
  unsupported_references: "the answer cited clauses not found in the sources",
};

const QUICK_PROMPTS = [
  "Why did my building fail checks?",
  "What is the measured front setback?",
  "How can I fix the corridor & setback violations?",
  "Summarize my compliance report.",
];

function Citations({ items }: { items: ChatMessage["citations_json"] }) {
  if (!items?.length) return null;
  return (
    <div className="mt-3 flex flex-col gap-2">
      <p className="text-xs font-medium text-[var(--text-secondary)]">Sources</p>
      {items.map((c) => (
        <div key={c.index} className="rounded-[12px] bg-[var(--bg-panel)] px-3.5 py-2.5 text-xs">
          <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-1">
            <span className="font-medium text-[var(--text-primary)]">
              <span className="mr-1.5 inline-flex h-4 min-w-4 items-center justify-center rounded-full bg-[var(--accent-soft)] px-1 text-[10px] font-semibold text-[var(--accent-primary)]">
                {c.index}
              </span>
              {c.title}
            </span>
            <span className="text-[var(--text-muted)]">
              {c.clause || "General"} · p.{c.page || "N/A"}
              {c.similarity !== undefined ? ` · ${(c.similarity * 100).toFixed(0)}% match` : ""}
            </span>
          </div>
          <p className="mt-1 text-[var(--text-muted)]">
            {[c.jurisdiction, c.authority, c.effective_date ? `effective ${c.effective_date}` : null, c.verification_status === "VERIFIED" ? "verified source" : "not yet verified"]
              .filter(Boolean)
              .join(" · ")}
            {c.source_url && (
              <>
                {" · "}
                <a href={c.source_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-0.5 text-[var(--accent-primary)] hover:underline">
                  Source <ExternalLink className="h-3 w-3" />
                </a>
              </>
            )}
          </p>
          {c.excerpt && <p className="mt-1.5 line-clamp-3 leading-5 text-[var(--text-secondary)]">{c.excerpt}</p>}
        </div>
      ))}
    </div>
  );
}

export default function AssistantPage() {
  const queryClient = useQueryClient();
  const { activeProject, projectId, projectsLoading } = useActiveProject();
  const pushToast = useAppStore((s) => s.pushToast);
  const [question, setQuestion] = useState("");
  const [pending, setPending] = useState<string | null>(null);
  const [mode, setMode] = useState<"simple" | "technical">("simple");
  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  const { data: messages, refetch: refetchChat, isLoading } = useQuery({
    queryKey: ["chat-history", projectId],
    queryFn: () => apiFetch<ChatMessage[]>(`/api/chat/project/${projectId}/history`),
    enabled: Boolean(projectId),
  });

  useEffect(() => {
    const el = scrollRef.current;
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
  }, [messages?.length, pending]);

  const send = async (text: string) => {
    if (!projectId || !text.trim() || pending) return;
    const msg = text.trim();
    setPending(msg);
    setQuestion("");
    try {
      await apiFetch(`/api/chat/project/${projectId}`, {
        method: "POST",
        body: JSON.stringify({ message: msg, mode }),
      });
      await refetchChat();
    } catch (err) {
      setQuestion(msg);
      pushToast({ title: "Chat failed", description: err instanceof Error ? err.message : "Error", variant: "error" });
    } finally {
      setPending(null);
      inputRef.current?.focus();
    }
  };

  const handleClearChat = async () => {
    if (!projectId) return;
    await apiFetch(`/api/chat/project/${projectId}/history`, { method: "DELETE" });
    await queryClient.invalidateQueries({ queryKey: ["chat-history", projectId] });
    pushToast({ title: "Chat history cleared", variant: "info" });
  };

  const ragEnabled = activeProject?.settings?.rag_enabled ?? true;
  const empty = !isLoading && !messages?.length && !pending;

  return (
    <AppShell>
      <div className="flex flex-col gap-6">
        <PageHeader
          title="AI Assistant"
          icon={<Bot />}
          subtitle="Ask about this project's measurements, results and the rules behind them. Answers cite their sources and never change a result."
          badge={activeProject && <Badge variant="neutral">{activeProject.name}</Badge>}
        />

        <ProjectRequiredGate loading={projectsLoading} project={activeProject}>
          {() => (
            <section className="surface-card flex h-[calc(100vh-15rem)] min-h-[520px] flex-col overflow-hidden">
              {/* Conversation header */}
              <div className="flex items-center justify-between gap-3 border-b border-[var(--border-subtle)] px-5 py-3">
                <div className="flex items-center gap-2.5">
                  <span className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-[var(--accent-primary)] to-[#5e5ce6] text-white">
                    <Sparkles className="h-4 w-4" />
                  </span>
                  <div>
                    <p className="text-[14px] font-semibold leading-5">RERA Auditor Assistant</p>
                    <p className="text-xs text-[var(--text-muted)]">
                      {ragEnabled ? "Grounded in regulation text" : (
                        <>
                          Retrieval is off ·{" "}
                          <Link href="/compliance" className="text-[var(--accent-primary)] hover:underline">turn it on</Link>
                        </>
                      )}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Badge variant={ragEnabled ? "pass" : "unknown"}>RAG {ragEnabled ? "on" : "off"}</Badge>
                  <IconButton label="Clear conversation" onClick={handleClearChat} disabled={!messages?.length} className="h-8 w-8">
                    <Trash2 className="h-4 w-4" />
                  </IconButton>
                </div>
              </div>

              {/* Messages */}
              <div ref={scrollRef} className="flex-1 overflow-y-auto px-4 py-6 sm:px-8" aria-live="polite">
                {empty ? (
                  <div className="mx-auto flex h-full max-w-xl flex-col items-center justify-center text-center">
                    <span className="flex h-14 w-14 items-center justify-center rounded-full bg-gradient-to-br from-[var(--accent-primary)] to-[#5e5ce6] text-white shadow-[var(--shadow-raised)]">
                      <Sparkles className="h-6 w-6" />
                    </span>
                    <h2 className="mt-5 text-[22px] font-semibold tracking-[-0.025em]">How can I help with this audit?</h2>
                    <p className="mt-2 text-[14px] leading-6 text-[var(--text-secondary)]">
                      Ask about extracted measurements, failed rules, applicable regulations or how to fix a violation.
                    </p>
                    <div className="mt-7 grid w-full gap-2 @xl:grid-cols-2">
                      {QUICK_PROMPTS.map((qp) => (
                        <button
                          key={qp}
                          type="button"
                          onClick={() => send(qp)}
                          className="cursor-pointer rounded-[14px] border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-4 py-3 text-left text-[13.5px] leading-5 transition-colors hover:bg-[var(--bg-hover)]"
                        >
                          {qp}
                        </button>
                      ))}
                    </div>
                  </div>
                ) : (
                  <div className="mx-auto flex max-w-3xl flex-col gap-5">
                    {messages?.map((m) =>
                      m.role === "user" ? (
                        <div key={m.id} className="flex justify-end">
                          <div className="max-w-[80%] rounded-[20px] rounded-br-[6px] bg-[var(--accent-primary)] px-4 py-2.5 text-[14px] leading-6 text-white">
                            <p className="whitespace-pre-wrap">{m.content}</p>
                          </div>
                        </div>
                      ) : (
                        <div key={m.id} className="flex gap-3">
                          <span className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[var(--fill-secondary)] text-[var(--text-secondary)]">
                            <Bot className="h-3.5 w-3.5" />
                          </span>
                          <div className="min-w-0 max-w-[88%]">
                            <div className="rounded-[20px] rounded-tl-[6px] bg-[var(--bg-panel)] px-4 py-3 text-[14px] leading-6">
                              <p className="whitespace-pre-wrap">{m.content}</p>
                            </div>
                            {(m.safety_flags?.length ?? 0) > 0 && (
                              <p
                                className="mt-2 flex items-start gap-2 rounded-[12px] border border-[var(--status-review-border)] bg-[var(--status-review-bg)] px-3 py-2 text-xs leading-5 text-[var(--status-review)]"
                                data-testid="safety-flags"
                              >
                                <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                                <span>
                                  Checked by the app: {m.safety_flags!.map((f) => SAFETY_TEXT[f] || f).join(" · ")}. The rule engine&apos;s results are unchanged.
                                </span>
                              </p>
                            )}
                            <Citations items={m.citations_json} />
                            <p className="mt-1.5 px-1 text-[11.5px] text-[var(--text-muted)]">
                              {m.rag_used ? "Grounded in retrieved sources" : "No sources retrieved"} · {m.model_used || "Groq"} · {timeAgo(m.created_at)}
                            </p>
                          </div>
                        </div>
                      )
                    )}
                    {pending && (
                      <>
                        <div className="flex justify-end">
                          <div className="max-w-[80%] rounded-[20px] rounded-br-[6px] bg-[var(--accent-primary)] px-4 py-2.5 text-[14px] leading-6 text-white opacity-80">
                            {pending}
                          </div>
                        </div>
                        <div className="flex gap-3">
                          <span className="mt-1 flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[var(--fill-secondary)] text-[var(--text-secondary)]">
                            <Bot className="h-3.5 w-3.5" />
                          </span>
                          <div className="flex items-center gap-1 rounded-[20px] rounded-tl-[6px] bg-[var(--bg-panel)] px-4 py-3.5" aria-label="Assistant is writing">
                            {[0, 1, 2].map((i) => (
                              <span key={i} className="h-1.5 w-1.5 animate-bounce rounded-full bg-[var(--text-muted)]" style={{ animationDelay: `${i * 120}ms` }} />
                            ))}
                          </div>
                        </div>
                      </>
                    )}
                  </div>
                )}
              </div>

              {/* Composer */}
              <div className="border-t border-[var(--border-subtle)] bg-[var(--bg-surface)] px-4 py-4 sm:px-8">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void send(question);
                  }}
                  className="mx-auto max-w-3xl"
                >
                  <div className="flex items-end gap-2 rounded-[22px] border border-[var(--border-strong)]/70 bg-[var(--bg-surface)] py-1.5 pl-4 pr-1.5 transition-shadow focus-within:border-[var(--accent-primary)] focus-within:ring-[3px] focus-within:ring-[var(--accent-ring)]">
                    <textarea
                      ref={inputRef}
                      rows={1}
                      value={question}
                      onChange={(e) => setQuestion(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" && !e.shiftKey) {
                          e.preventDefault();
                          void send(question);
                        }
                      }}
                      placeholder="Ask in plain English, e.g. why did my front setback fail?"
                      aria-label="Message"
                      className="max-h-40 min-h-[36px] flex-1 resize-none bg-transparent py-2 text-[14px] leading-5 text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:outline-none"
                    />
                    <button
                      type="submit"
                      disabled={!question.trim() || Boolean(pending)}
                      aria-label="Send message"
                      className={cn(
                        "flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-full transition-colors",
                        question.trim() && !pending
                          ? "bg-[var(--accent-primary)] text-white hover:bg-[var(--accent-hover)]"
                          : "bg-[var(--fill-secondary)] text-[var(--text-muted)]"
                      )}
                    >
                      <ArrowUp className="h-4 w-4" strokeWidth={2.5} />
                    </button>
                  </div>
                  <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2 text-xs text-[var(--text-muted)]">
                      Explain it
                      <SegmentedControl
                        size="sm"
                        ariaLabel="Explanation style"
                        value={mode}
                        onChange={setMode}
                        options={[
                          { value: "simple", label: "Simply" },
                          { value: "technical", label: "Technically" },
                        ]}
                      />
                    </div>
                    <p className="text-[11.5px] text-[var(--text-muted)]">Decision support only — not an official approval.</p>
                  </div>
                </form>
              </div>
            </section>
          )}
        </ProjectRequiredGate>
      </div>
    </AppShell>
  );
}
