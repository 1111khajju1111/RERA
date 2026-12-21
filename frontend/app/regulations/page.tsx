"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Search, FileText, Upload, BookOpen } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Badge, Button, Card, CardHeader, Field, Input, PageHeader, SegmentedControl, cn } from "@/components/ui/primitives";
import { humanize } from "@/lib/format";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import { CoverageTable } from "@/components/CoverageTable";

interface RegulationItem {
  id: string;
  title: string;
  authority: string;
  jurisdiction: string;
  document_type: string;
  version: string;
  effective_date?: string | null;
  verification_status: string;
  chunk_count: number;
  created_at: string;
}

interface RagResult {
  rag_enabled: boolean;
  evidence_found: boolean;
  message: string;
  pgvector_active?: boolean;
  embedding_model?: string;
  results: Array<{
    chunk_id: string;
    regulation_title: string;
    authority: string;
    jurisdiction: string;
    clause_ref?: string | null;
    page_number?: number | null;
    content: string;
    similarity_score: number;
  }>;
}

export default function RegulationsPage() {
  const router = useRouter();
  const { _hasHydrated, token, user, pushToast } = useAppStore();
  const [tab, setTab] = useState<"search" | "library" | "coverage" | "ingest">("search");
  const [query, setQuery] = useState("");
  const [searchRes, setSearchRes] = useState<RagResult | null>(null);
  const [searching, setSearching] = useState(false);
  const [selectedRegId, setSelectedRegId] = useState<string | null>(null);
  const [regTitle, setRegTitle] = useState("");
  const [regAuth, setRegAuth] = useState("");
  const [regJurisdiction, setRegJurisdiction] = useState("Maharashtra-UDCPR");
  const [regFile, setRegFile] = useState<File | null>(null);

  useEffect(() => {
    if (_hasHydrated && !token) router.push("/login");
  }, [_hasHydrated, token, router]);

  const { data: regs, refetch } = useQuery({
    queryKey: ["regulations"],
    queryFn: () => apiFetch<RegulationItem[]>("/api/regulations"),
    enabled: Boolean(token),
  });

  const { data: chunksData } = useQuery({
    queryKey: ["regulation-chunks", selectedRegId],
    queryFn: () =>
      apiFetch<{
        regulation: RegulationItem;
        chunks: Array<{
          id: string;
          chunk_index: number;
          clause_ref?: string | null;
          page_number?: number | null;
          content: string;
        }>;
      }>(`/api/regulations/${selectedRegId}/chunks`),
    enabled: Boolean(selectedRegId && token),
  });

  const handleSemanticSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    setSearching(true);
    try {
      const res = await apiFetch<RagResult>("/api/rag/search", {
        method: "POST",
        body: JSON.stringify({ query: query.trim(), top_k: 5 }),
      });
      setSearchRes(res);
    } catch (err) {
      pushToast({
        title: "Search failed",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setSearching(false);
    }
  };

  const handleAdminUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!regFile || !regTitle || !regAuth) return;
    const fd = new FormData();
    fd.append("file", regFile);
    fd.append("title", regTitle);
    fd.append("authority", regAuth);
    fd.append("jurisdiction", regJurisdiction);
    try {
      await apiFetch("/api/regulations/upload", { method: "POST", body: fd });
      pushToast({
        title: "Regulation ingested",
        description: "Document chunked and indexed in vector store.",
        variant: "success",
      });
      setRegTitle("");
      setRegAuth("");
      setRegFile(null);
      refetch();
    } catch (err) {
      pushToast({
        title: "Upload blocked",
        description: err instanceof Error ? err.message : "Admin privileges required",
        variant: "error",
      });
    }
  };

  if (!token) return null;

  return (
    <AppShell>
      <div className="flex flex-col gap-8">
        <PageHeader
          title="Regulations & RAG"
          icon={<BookOpen />}
          subtitle="Search the regulation library, read the exact clause behind each rule, and see which places have verified rules."
          actions={
            <SegmentedControl
              ariaLabel="Regulations sections"
              value={tab}
              onChange={setTab}
              options={[
                { value: "search", label: "Search", testId: "tab-search" },
                { value: "library", label: "Library", testId: "tab-library" },
                { value: "coverage", label: "Coverage", testId: "tab-coverage" },
                { value: "ingest", label: "Add document", testId: "tab-ingest" },
              ]}
            />
          }
        />

        {tab === "search" && (
          <div className="flex flex-col gap-6">
            <form onSubmit={handleSemanticSearch} className="surface-card flex flex-col gap-3 p-3 @xl:flex-row @xl:items-center sm:p-3.5">
              <div className="relative min-w-0 flex-1">
                <Search className="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-[var(--text-muted)]" />
                <input
                  aria-label="Search regulations"
                  placeholder="Ask the regulations, e.g. front setback for a 9 m road"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  className="h-12 w-full rounded-full bg-[var(--bg-panel)] pl-12 pr-4 text-[15px] text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:outline-none focus:ring-[3px] focus:ring-[var(--accent-ring)]"
                />
              </div>
              <Button type="submit" size="lg" loading={searching} disabled={!query.trim()}>
                {searching ? "Searching..." : "Retrieve Clauses"}
              </Button>
            </form>

            {!searchRes ? (
              <div className="flex flex-wrap gap-2">
                {["Section 14 sanctioned plan", "minimum corridor width residential", "parking requirement per dwelling", "staircase width"].map((s) => (
                  <button
                    key={s}
                    type="button"
                    onClick={() => setQuery(s)}
                    className="cursor-pointer rounded-full bg-[var(--fill-secondary)] px-3.5 py-1.5 text-[13px] text-[var(--text-secondary)] hover:bg-[var(--fill-secondary-hover)] hover:text-[var(--text-primary)]"
                  >
                    {s}
                  </button>
                ))}
              </div>
            ) : (
              <section className="flex flex-col gap-4">
                <div className="flex flex-wrap items-center gap-3">
                  <Badge variant={searchRes.evidence_found ? "pass" : "unknown"}>{searchRes.message}</Badge>
                  {searchRes.embedding_model && (
                    <span className="text-xs text-[var(--text-muted)]">
                      {searchRes.embedding_model} · {searchRes.pgvector_active ? "pgvector" : "JSONB fallback"}
                    </span>
                  )}
                </div>
                {searchRes.results.map((r) => (
                  <article key={r.chunk_id} className="surface-card p-5 sm:p-6">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <h3 className="text-[15px] font-semibold tracking-[-0.015em]">{r.regulation_title}</h3>
                        <p className="mt-0.5 text-xs text-[var(--text-muted)]">
                          {r.authority} · {r.jurisdiction}
                          {r.clause_ref ? ` · ${r.clause_ref}` : ""}
                          {r.page_number ? ` · page ${r.page_number}` : ""}
                        </p>
                      </div>
                      <span className="rounded-full bg-[var(--accent-soft)] px-2.5 py-0.5 text-xs font-medium tabular-nums text-[var(--accent-primary)]">
                        {(r.similarity_score * 100).toFixed(0)}% match
                      </span>
                    </div>
                    <p className="mt-3 whitespace-pre-wrap border-l-2 border-[var(--border-strong)] pl-4 text-[14px] leading-6 text-[var(--text-primary)]">
                      {r.content}
                    </p>
                  </article>
                ))}
              </section>
            )}
          </div>
        )}

        {tab === "library" && (
          <div className="grid items-start gap-6 @4xl:grid-cols-12">
            <Card padding="none" className="overflow-hidden @4xl:col-span-5">
              <div className="px-6 pt-6">
                <CardHeader title="Documents" description={`${regs?.length ?? 0} indexed`} className="mb-3" />
              </div>
              <ul className="max-h-[560px] divide-y divide-[var(--border-subtle)] overflow-y-auto border-t border-[var(--border-subtle)]">
                {regs?.map((reg) => (
                  <li key={reg.id}>
                    <button
                      type="button"
                      onClick={() => setSelectedRegId(reg.id)}
                      aria-pressed={selectedRegId === reg.id}
                      className={cn(
                        "flex w-full cursor-pointer items-start gap-3 px-6 py-4 text-left transition-colors hover:bg-[var(--bg-hover)]",
                        selectedRegId === reg.id && "bg-[var(--accent-soft)] hover:bg-[var(--accent-soft)]"
                      )}
                    >
                      <FileText className="mt-0.5 h-4 w-4 shrink-0 text-[var(--accent-primary)]" />
                      <span className="min-w-0 flex-1">
                        <span className="block text-[13.5px] font-medium leading-5">{reg.title}</span>
                        <span className="mt-0.5 block text-xs text-[var(--text-muted)]">
                          {reg.authority} · {reg.jurisdiction} · {reg.chunk_count} clauses
                        </span>
                      </span>
                      <Badge variant={reg.verification_status === "VERIFIED" ? "pass" : "review"}>{humanize(reg.verification_status)}</Badge>
                    </button>
                  </li>
                ))}
              </ul>
            </Card>

            <Card className="@4xl:col-span-7">
              <CardHeader
                title={chunksData?.regulation.title ?? "Clauses"}
                description={chunksData ? `${chunksData.chunks.length} clauses with page references` : "Select a document to read its clauses."}
              />
              {!chunksData ? (
                <div className="rounded-[12px] bg-[var(--bg-panel)] px-5 py-12 text-center text-[13px] text-[var(--text-secondary)]">
                  Choose a document on the left.
                </div>
              ) : (
                <ol className="max-h-[520px] space-y-3 overflow-y-auto pr-1">
                  {chunksData.chunks.map((c) => (
                    <li key={c.id} className="rounded-[12px] bg-[var(--bg-panel)] p-4">
                      <p className="text-xs font-medium text-[var(--text-muted)]">
                        Clause {c.chunk_index + 1}
                        {c.clause_ref ? ` · ${c.clause_ref}` : ""}
                        {c.page_number ? ` · page ${c.page_number}` : ""}
                      </p>
                      <p className="mt-1.5 whitespace-pre-wrap text-[13.5px] leading-6">{c.content}</p>
                    </li>
                  ))}
                </ol>
              )}
            </Card>
          </div>
        )}

        {tab === "coverage" && <CoverageTable />}

        {tab === "ingest" && (
          <Card className="max-w-3xl">
            <CardHeader
              icon={<Upload />}
              title="Add a regulation document"
              description="The document is split into clauses and indexed for retrieval. Only administrators can add documents."
              actions={<Badge variant={user?.is_admin ? "pass" : "neutral"}>{user?.is_admin ? "Admin Authorized" : "Read-Only (Non-Admin)"}</Badge>}
            />
            <form onSubmit={handleAdminUpload} className="grid gap-5 @xl:grid-cols-2">
              <Field label="Document title" htmlFor="rg-title" required>
                <Input id="rg-title" placeholder="Document Title" value={regTitle} onChange={(e) => setRegTitle(e.target.value)} />
              </Field>
              <Field label="Issuing authority" htmlFor="rg-auth" required>
                <Input id="rg-auth" placeholder="Issuing Authority" value={regAuth} onChange={(e) => setRegAuth(e.target.value)} />
              </Field>
              <Field label="Jurisdiction" htmlFor="rg-jur">
                <Input id="rg-jur" placeholder="Jurisdiction" value={regJurisdiction} onChange={(e) => setRegJurisdiction(e.target.value)} />
              </Field>
              <Field label="File" htmlFor="rg-file" description="PDF, DOCX, TXT or Markdown" required>
                <input id="rg-file" type="file" accept=".pdf,.docx,.txt,.md" onChange={(e) => setRegFile(e.target.files?.[0] || null)} className="text-[13px]" />
              </Field>
              <div className="@xl:col-span-2">
                <Button type="submit" disabled={!user?.is_admin || !regFile || !regTitle || !regAuth}>
                  <Upload className="h-4 w-4" />
                  Ingest Document
                </Button>
              </div>
            </form>
          </Card>
        )}
      </div>
    </AppShell>
  );
}
