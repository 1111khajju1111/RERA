"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { FileDown, FileText } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ProjectRequiredGate } from "@/components/ProjectRequiredGate";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  PageHeader,
} from "@/components/ui/primitives";
import { useActiveProject } from "@/hooks/useActiveProject";
import { apiFetch, downloadProtectedFile } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";

export default function ReportsPage() {
  const { activeProject, projectId, projectsLoading } = useActiveProject();
  const pushToast = useAppStore((s) => s.pushToast);
  const [generating, setGenerating] = useState<string | null>(null);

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

  return (
    <AppShell>
      <div className="space-y-5">
        <PageHeader
          title="Audit Reports"
          subtitle="Generate branded PDF, DOCX, and XLSX compliance audit packages synchronized with stored PostgreSQL findings"
          badge={
            activeProject && <Badge variant="info">{activeProject.name}</Badge>
          }
        />

        <ProjectRequiredGate loading={projectsLoading} project={activeProject}>
          {() => (
            <div className="grid gap-6 lg:grid-cols-12">
              <Card className="lg:col-span-5 space-y-4">
                <h2 className="text-sm font-semibold">Export Audit Report</h2>
                <p className="text-xs text-[var(--text-secondary)]">
                  PDF reports include the RERA AUDITOR AI vector emblem,
                  compliance summary, source clauses, corrections, GIS context,
                  and statutory disclaimer.
                </p>
                <div className="flex flex-wrap gap-2">
                  <Button
                    disabled={Boolean(generating)}
                    onClick={() => handleGenerate("pdf")}
                  >
                    <FileDown className="h-4 w-4" />
                    {generating === "pdf" ? "Generating..." : "Export PDF"}
                  </Button>
                  <Button
                    variant="secondary"
                    disabled={Boolean(generating)}
                    onClick={() => handleGenerate("docx")}
                  >
                    {generating === "docx" ? "Generating..." : "Export DOCX"}
                  </Button>
                  <Button
                    variant="outline"
                    disabled={Boolean(generating)}
                    onClick={() => handleGenerate("xlsx")}
                  >
                    {generating === "xlsx" ? "Generating..." : "Export XLSX"}
                  </Button>
                </div>
              </Card>

              <Card className="lg:col-span-7 space-y-3">
                <h2 className="text-sm font-semibold">
                  Generated Report History ({reports?.length ?? 0})
                </h2>
                {!reports?.length ? (
                  <EmptyState
                    icon={<FileText className="h-5 w-5" />}
                    title="No Reports Exported"
                    description="Click Export PDF, DOCX, or XLSX to generate an audit package."
                  />
                ) : (
                  <div className="space-y-2.5">
                    {reports.map((r) => (
                      <div
                        key={r.id}
                        className="surface-panel flex items-center justify-between gap-3 p-3 text-xs"
                      >
                        <div>
                          <div className="font-semibold">{r.file_name}</div>
                          <div className="text-[11px] text-[var(--text-muted)]">
                            {r.report_format.toUpperCase()} •{" "}
                            {new Date(r.created_at).toLocaleString()}
                          </div>
                        </div>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            downloadProtectedFile(r.download_url, r.file_name)
                          }
                        >
                          Download
                        </Button>
                      </div>
                    ))}
                  </div>
                )}
              </Card>
            </div>
          )}
        </ProjectRequiredGate>
      </div>
    </AppShell>
  );
}
