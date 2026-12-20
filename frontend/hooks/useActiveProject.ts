"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import type { Project } from "@/types";

export function useActiveProject() {
  const router = useRouter();
  const { _hasHydrated, token, activeProjectId, setActiveProjectId } = useAppStore();

  useEffect(() => {
    if (_hasHydrated && !token) router.push("/login");
  }, [_hasHydrated, token, router]);

  const {
    data: projects,
    isLoading: projectsLoading,
    refetch: refetchProjects,
  } = useQuery({
    queryKey: ["projects-all"],
    queryFn: () => apiFetch<Project[]>("/api/projects"),
    enabled: Boolean(token),
  });

  const resolvedProjectId =
    activeProjectId && projects?.some((p) => p.id === activeProjectId)
      ? activeProjectId
      : projects?.[0]?.id || null;

  useEffect(() => {
    if (resolvedProjectId && resolvedProjectId !== activeProjectId) {
      setActiveProjectId(resolvedProjectId);
    }
  }, [resolvedProjectId, activeProjectId, setActiveProjectId]);

  const activeProject =
    projects?.find((p) => p.id === resolvedProjectId) || null;

  return {
    token,
    projects: projects || [],
    activeProject,
    projectId: resolvedProjectId,
    projectsLoading,
    refetchProjects,
    setActiveProjectId,
  };
}
