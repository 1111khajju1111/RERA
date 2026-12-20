"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileDown, FileText } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ProjectRequiredGate } from "@/components/ProjectRequiredGate";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  PageHeader,
  SectionTitle,
  cn,
} from "@/components/ui/primitives";
import { formatDateTime } from "@/lib/format";
import { useActiveProject } from "@/hooks/useActiveProject";
import { apiFetch, downloadProtectedFile } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";

export default function ReportsPage() {
  const { activeProject, projectId, projectsLoading } = useActiveProject();
  const pushToast = useAppStore((s) => s.pushToast);
  const [generating, setGenerating] = useState<string | null>(null);
  const queryClient = useQueryClient();

  const { data: reports, refetch } = useQuery({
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
    enabled: Boolean(projectId),
  });

  const handleGenerate = async (fmt: "pdf" | "docx" | "xlsx") => {
    if (!projectId) return;
    setGenerating(fmt);
    try {
      const res = await apiFetch<{ file_name: string; download_url: string }>(
        `/api/reports/project/${projectId}/generate`,
        {
          method: "POST",
          body: JSON.stringify({ report_format: fmt }),
        }
      );
      await refetch();
      void queryClient.invalidateQueries({ queryKey: ["activity", projectId] });
      await downloadProtectedFile(res.download_url, res.file_name);
      pushToast({
        title: `${fmt.toUpperCase()} Report Generated`,
        description: res.file_name,
        variant: "success",
      });
    } catch (err) {
      pushToast({
        title: "Report generation failed",
        description: err instanceof Error ? err.message : "Error",
        variant: "error",
      });
    } finally {
      setGenerating(null);
    }
  };

  const FORMATS: Array<{ fmt: "pdf" | "docx" | "xlsx"; title: string; text: string; label: string; ext: string }> = [
    { fmt: "pdf", title: "PDF report", text: "Summary, every finding with its source clause, corrections, site context and disclaimer. Best for sharing.", label: "Export PDF", ext: "PDF" },
    { fmt: "docx", title: "Word document", text: "The same report as an editable Word file, for adding your own notes before submission.", label: "Export DOCX", ext: "DOCX" },
    { fmt: "xlsx", title: "Excel workbook", text: "Findings, measurements and evidence as sortable sheets for your own analysis.", label: "Export XLSX", ext: "XLSX" },
  ];

  return (
    <AppShell>
      <div className="flex flex-col gap-8">
        <PageHeader
          title="Reports"
          icon={<FileDown />}
          subtitle="Export the stored audit as a PDF, Word or Excel file. Reports are preliminary decision support, not official approval."
          badge={activeProject && <Badge variant="neutral">{activeProject.name}</Badge>}
        />

        <ProjectRequiredGate loading={projectsLoading} project={activeProject}>
          {() => (
            <div className="flex flex-col gap-8">
              <div className="grid gap-5 @2xl:grid-cols-3">
                {FORMATS.map((f) => (
                  <article key={f.fmt} className="surface-card flex flex-col p-6">
                    <span
                      className={cn(
                        "flex h-12 w-12 items-center justify-center rounded-[14px] text-[11px] font-bold tracking-wide text-white",
                        f.fmt === "pdf" && "bg-[#e5484d]",
                        f.fmt === "docx" && "bg-[#2b6fd6]",
                        f.fmt === "xlsx" && "bg-[#1f8f4e]"
                      )}
                      aria-hidden
                    >
                      {f.ext}
                    </span>
                    <h2 className="mt-5 text-[17px] font-semibold tracking-[-0.02em]">{f.title}</h2>
                    <p className="mt-1.5 flex-1 text-[13.5px] leading-6 text-[var(--text-secondary)]">{f.text}</p>
                    <Button
                      className="mt-6 self-start"
                      variant={f.fmt === "pdf" ? "primary" : "secondary"}
                      disabled={Boolean(generating) && generating !== f.fmt}
                      loading={generating === f.fmt}
                      onClick={() => handleGenerate(f.fmt)}
                    >
                      {generating !== f.fmt && <FileDown className="h-4 w-4" />}
                      {generating === f.fmt ? "Generating..." : f.label}
                    </Button>
                  </article>
                ))}
              </div>

              <section className="flex flex-col gap-4">
                <SectionTitle title="History" description={`${reports?.length ?? 0} report${reports?.length === 1 ? "" : "s"} generated for this project`} />
                {!reports?.length ? (
                  <EmptyState
                    icon={<FileText />}
                    title="No reports exported"
                    description="Choose a format above to generate your first audit report."
                  />
                ) : (
                  <Card padding="none" className="overflow-hidden">
                    <div className="overflow-x-auto">
                      <table className="data-table">
                        <thead>
                          <tr>
                            <th>File</th>
                            <th>Format</th>
                            <th>Created</th>
                            <th className="text-right">Download</th>
                          </tr>
                        </thead>
                        <tbody>
                          {reports.map((r) => (
                            <tr key={r.id}>
                              <td className="max-w-[360px] truncate font-medium">{r.file_name}</td>
                              <td><Badge variant="neutral">{r.report_format.toUpperCase()}</Badge></td>
                              <td className="whitespace-nowrap text-[var(--text-secondary)]" title={formatDateTime(r.created_at)}>
                                {formatDateTime(r.created_at)}
                              </td>
                              <td className="text-right">
                                <Button size="sm" variant="secondary" onClick={() => downloadProtectedFile(r.download_url, r.file_name)}>
                                  <Download className="h-3.5 w-3.5" />
                                  Download
                                </Button>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </Card>
                )}
              </section>
            </div>
          )}
        </ProjectRequiredGate>
      </div>
    </AppShell>
  );
}
