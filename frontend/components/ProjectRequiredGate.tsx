"use client";

import React from "react";
import Link from "next/link";
import { FolderKanban, Plus } from "lucide-react";
import { EmptyState, Skeleton, buttonClasses } from "@/components/ui/primitives";
import type { Project } from "@/types";

export function ProjectRequiredGate({
  loading,
  project,
  children,
}: {
  loading: boolean;
  project: Project | null;
  children: (project: Project) => React.ReactNode;
}) {
  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-24 rounded-[var(--radius-card)]" />
        <Skeleton className="h-72 rounded-[var(--radius-card)]" />
      </div>
    );
  }
  if (!project) {
    return (
      <EmptyState
        icon={<FolderKanban className="h-6 w-6" />}
        title="No project selected"
        description="Create a project on the Projects page, or pick one from the project switcher at the top, to use this page."
        action={
          <Link href="/projects" className={buttonClasses("primary", "sm")}>
            <Plus className="h-4 w-4" />
            Go to Projects
          </Link>
        }
      />
    );
  }
  return <>{children(project)}</>;
}
