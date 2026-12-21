"use client";

import React from "react";
import Link from "next/link";
import { FolderKanban, Plus } from "lucide-react";
import { Button, EmptyState, Skeleton } from "@/components/ui/primitives";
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
        <Skeleton className="h-16" />
        <Skeleton className="h-72" />
      </div>
    );
  }
  if (!project) {
    return (
      <EmptyState
        icon={<FolderKanban className="h-6 w-6" />}
        title="No Project Selected"
        description="Create a project or launch the Guided Sample Demo from the Dashboard or Projects page to use this workspace."
        action={
          <Link href="/projects">
            <Button size="sm">
              <Plus className="h-4 w-4" />
              Go to Projects
            </Button>
          </Link>
        }
      />
    );
  }
  return <>{children(project)}</>;
}
