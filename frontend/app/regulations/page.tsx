"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Search, FileText, Upload } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EngineControlsPanel } from "@/components/EngineControlsPanel";
import { Badge, Button, Card, Input, PageHeader } from "@/components/ui/primitives";
import { useActiveProject } from "@/hooks/useActiveProject";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import { useQueryClient } from "@tanstack/react-query";
import { CoverageTable } from "@/components/CoverageTable";
import type { Project, ProjectSettings } from "@/types";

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
  const queryClient = useQueryClient();
  const { _hasHydrated, token, user, pushToast } = useAppStore();
  const { activeProject } = useActiveProject();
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
      <div className="space-y-6">
        <PageHeader
          title="Regulations & RAG Knowledge Base"
          subtitle="Regulation documents and rules, with their source, clause, page and verification status"
        />

        <CoverageTable />

        {activeProject?.settings && (
          <EngineControlsPanel
            projectId={activeProject.id}
            settings={activeProject.settings}
            onUpdated={(next: ProjectSettings) =>
              queryClient.setQueryData<Project[]>(["projects-all"], (old) =>
                old
                  ? old.map((p) =>
                      p.id === next.project_id ? { ...p, settings: next } : p
                    )
                  : old
              )
            }
            compact
          />
        )}

        {/* Semantic Clause Search */}
        <Card>
          <form onSubmit={handleSemanticSearch} className="flex gap-2">
            <Input
              placeholder="Semantic regulatory search (e.g. 'front setback 9m road' or 'Section 14 sanctioned plan')"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <Button type="submit" disabled={searching}>
              <Search className="h-4 w-4" />
              {searching ? "Searching..." : "Retrieve Clauses"}
            </Button>
          </form>

          {searchRes && (
            <div className="mt-4 space-y-2.5">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <Badge variant={searchRes.evidence_found ? "pass" : "unknown"}>
                  {searchRes.message}
                </Badge>
                {searchRes.embedding_model && (
                  <span className="text-[var(--text-secondary)]">
                    Model: {searchRes.embedding_model} • pgvector:{" "}
                    {searchRes.pgvector_active ? "active" : "JSONB fallback"}
                  </span>
                )}
              </div>

              {searchRes.results.map((r) => (
                <div key={r.chunk_id} className="surface-panel p-3.5 text-xs">
                  <div className="mb-1 flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-[var(--accent-primary)]">
                      {r.regulation_title}
                    </span>
                    <div className="flex gap-2">
                      {r.clause_ref && <Badge variant="info">{r.clause_ref}</Badge>}
                      {r.page_number && (
                        <Badge variant="neutral">Page {r.page_number}</Badge>
                      )}
                      <Badge variant="pass">
                        Score {(r.similarity_score * 100).toFixed(0)}%
                      </Badge>
                    </div>
                  </div>
                  <p className="whitespace-pre-wrap text-[var(--text-primary)]">
                    {r.content}
                  </p>
                </div>
              ))}
            </div>
          )}
        </Card>

        {/* Document Library + Chunk Preview */}
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-5">
            <h2 className="mb-3 text-sm font-semibold">
              Indexed Regulatory Documents ({regs?.length ?? 0})
            </h2>
            <div className="space-y-2">
              {regs?.map((reg) => (
                <button
                  key={reg.id}
                  onClick={() => setSelectedRegId(reg.id)}
                  className="surface-panel w-full p-3 text-left transition hover:border-[var(--accent-primary)]"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2 font-medium text-xs">
                      <FileText className="h-4 w-4 shrink-0 text-[var(--accent-primary)]" />
                      {reg.title}
                    </div>
                    <Badge variant="pass">{reg.verification_status}</Badge>
                  </div>
                  <div className="mt-1 text-[11px] text-[var(--text-secondary)]">
                    {reg.authority} • {reg.jurisdiction} • {reg.chunk_count}{" "}
                    chunks
                  </div>
                </button>
              ))}
            </div>
          </Card>

          <Card className="lg:col-span-7">
            <h2 className="mb-3 text-sm font-semibold">
              Document Clauses &amp; Provenance Preview
            </h2>
            {!chunksData ? (
              <p className="text-xs text-[var(--text-secondary)]">
                Select a regulatory document on the left to inspect its chunked
                clauses and page metadata.
              </p>
            ) : (
              <div className="max-h-96 space-y-2.5 overflow-y-auto pr-1">
                {chunksData.chunks.map((c) => (
                  <div key={c.id} className="surface-panel p-3 text-xs">
                    <div className="mb-1 flex items-center gap-2 text-[11px] text-[var(--accent-primary)]">
                      <span>Chunk #{c.chunk_index + 1}</span>
                      {c.clause_ref && <span>• {c.clause_ref}</span>}
                      {c.page_number && <span>• Page {c.page_number}</span>}
                    </div>
                    <p className="whitespace-pre-wrap text-[var(--text-primary)]">
                      {c.content}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>

        {/* Admin Document Upload */}
        <Card>
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold">
              Ingest New Regulatory Document (Admin Only)
            </h2>
            <Badge variant={user?.is_admin ? "pass" : "neutral"}>
              {user?.is_admin ? "Admin Authorized" : "Read-Only (Non-Admin)"}
            </Badge>
          </div>
          <form
            onSubmit={handleAdminUpload}
            className="grid gap-3 md:grid-cols-4"
          >
            <Input
              placeholder="Document Title"
              value={regTitle}
              onChange={(e) => setRegTitle(e.target.value)}
            />
            <Input
              placeholder="Issuing Authority"
              value={regAuth}
              onChange={(e) => setRegAuth(e.target.value)}
            />
            <Input
              placeholder="Jurisdiction"
              value={regJurisdiction}
              onChange={(e) => setRegJurisdiction(e.target.value)}
            />
            <input
              type="file"
              accept=".pdf,.docx,.txt,.md"
              onChange={(e) => setRegFile(e.target.files?.[0] || null)}
              className="text-xs"
            />
            <Button type="submit" disabled={!user?.is_admin}>
              <Upload className="h-4 w-4" />
              Ingest Document
            </Button>
          </form>
        </Card>
      </div>
    </AppShell>
  );
}
