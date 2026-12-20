"use client";

import React from "react";
import Link from "next/link";
import { useQueryClient } from "@tanstack/react-query";
import {
  User,
  Palette,
  Bot,
  ShieldCheck,
  Bell,
  Lock,
  Sun,
  Moon,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { EngineControlsPanel } from "@/components/EngineControlsPanel";
import {
  Badge,
  Button,
  Card,
  PageHeader,
} from "@/components/ui/primitives";
import { useActiveProject } from "@/hooks/useActiveProject";
import { useAppStore } from "@/stores/useAppStore";
import type { Project, ProjectSettings } from "@/types";

export default function SettingsPage() {
  const queryClient = useQueryClient();
  const { user, theme, setTheme, sidebarExpanded, toggleSidebar } =
    useAppStore();
  const { activeProject } = useActiveProject();

  const handleSettingsUpdated = (next: ProjectSettings) => {
    queryClient.setQueryData<Project[]>(["projects-all"], (old) =>
      old
        ? old.map((p) => (p.id === next.project_id ? { ...p, settings: next } : p))
        : old
    );
  };

  return (
    <AppShell>
      <div className="mx-auto max-w-4xl space-y-6">
        <PageHeader
          title="Settings"
          subtitle="Configure account preferences, workspace appearance, AI & RAG behavior, and security"
        />

        <div className="grid gap-5 md:grid-cols-2">
          {/* Account */}
          <Card className="space-y-3">
            <div className="flex items-center gap-2 text-sm font-semibold">
              <User className="h-4 w-4 text-[var(--accent-primary)]" />
              Account
            </div>
            <div className="text-xs text-[var(--text-secondary)]">
              Signed in as <strong>{user?.full_name}</strong> ({user?.email})
            </div>
            <Link href="/profile">
              <Button size="sm" variant="secondary">
                Manage Profile &amp; Photo
              </Button>
            </Link>
          </Card>

          {/* Appearance */}
          <Card className="space-y-3">
            <div className="flex items-center gap-2 text-sm font-semibold">
              <Palette className="h-4 w-4 text-[var(--accent-primary)]" />
              Appearance
            </div>
            <div className="flex flex-wrap gap-2">
              <Button
                size="sm"
                variant={theme === "dark" ? "primary" : "outline"}
                onClick={() => setTheme("dark")}
              >
                <Moon className="h-3.5 w-3.5" />
                Dark Theme
              </Button>
              <Button
                size="sm"
                variant={theme === "light" ? "primary" : "outline"}
                onClick={() => setTheme("light")}
              >
                <Sun className="h-3.5 w-3.5" />
                Light Theme
              </Button>
              <Button size="sm" variant="secondary" onClick={toggleSidebar}>
                Sidebar: {sidebarExpanded ? "Expanded" : "Collapsed"}
              </Button>
            </div>
          </Card>

          {/* AI Configuration */}
          <Card className="space-y-2 text-xs">
            <div className="flex items-center gap-2 text-sm font-semibold">
              <Bot className="h-4 w-4 text-[var(--accent-primary)]" />
              AI Configuration
            </div>
            <p className="text-[var(--text-secondary)]">
              LLM inference uses backend-configured Groq (`GROQ_API_KEY` and
              `GROQ_MODEL`) with strict separation from deterministic rule
              evaluation.
            </p>
            <Badge variant="info">Server-Managed Credentials</Badge>
          </Card>

          {/* Notifications & Security */}
          <Card className="space-y-2 text-xs">
            <div className="flex items-center gap-2 text-sm font-semibold">
              <Lock className="h-4 w-4 text-[var(--status-pass)]" />
              Security &amp; Notifications
            </div>
            <p className="text-[var(--text-secondary)]">
              JWT bearer tokens are short-lived and project endpoints enforce
              strict user ownership validation.
            </p>
            <div className="flex items-center gap-2 text-[var(--text-muted)]">
              <Bell className="h-3.5 w-3.5" />
              Toast alerts enabled for uploads, toggles, and exports.
            </div>
          </Card>
        </div>

        {/* Rule Engine & RAG */}
        {activeProject?.settings && (
          <div className="space-y-2">
            <div className="flex items-center gap-2 text-sm font-semibold">
              <ShieldCheck className="h-4 w-4 text-[var(--accent-primary)]" />
              Rule Engine &amp; RAG Controls ({activeProject.name})
            </div>
            <EngineControlsPanel
              projectId={activeProject.id}
              settings={activeProject.settings}
              onUpdated={handleSettingsUpdated}
            />
          </div>
        )}
      </div>
    </AppShell>
  );
}
