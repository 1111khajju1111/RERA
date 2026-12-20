"use client";

import React from "react";
import Link from "next/link";
import { ChevronRight, Moon, Sun, Settings, Monitor } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { AnimatedSwitch, Badge, PageHeader, SegmentedControl } from "@/components/ui/primitives";
import { UserAvatar } from "@/components/UserAvatar";
import { useAppStore } from "@/stores/useAppStore";

function Group({ title, footer, children }: { title: string; footer?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section>
      <h2 className="mb-2 px-1 text-[13px] font-medium text-[var(--text-secondary)]">{title}</h2>
      <div className="surface-card divide-y divide-[var(--border-subtle)] overflow-hidden">{children}</div>
      {footer && <p className="mt-2 px-1 text-xs leading-5 text-[var(--text-muted)]">{footer}</p>}
    </section>
  );
}

function Row({ label, description, children }: { label: string; description?: React.ReactNode; children?: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-3 px-5 py-4 @xl:flex-row @xl:items-center @xl:justify-between">
      <div className="min-w-0">
        <p className="text-[14px] font-medium">{label}</p>
        {description && <p className="mt-0.5 text-[13px] leading-5 text-[var(--text-secondary)]">{description}</p>}
      </div>
      {children && <div className="shrink-0">{children}</div>}
    </div>
  );
}

export default function SettingsPage() {
  const { user, theme, setTheme, sidebarExpanded, toggleSidebar, guideOpen, setGuideOpen } = useAppStore();

  return (
    <AppShell>
      <div className="mx-auto flex max-w-3xl flex-col gap-8">
        <PageHeader title="Settings" icon={<Settings />} subtitle="Account, appearance and how the workspace behaves." />

        <Group title="Account">
          <Link href="/profile" className="flex items-center gap-4 px-5 py-4 transition-colors hover:bg-[var(--bg-hover)]">
            <UserAvatar size="md" />
            <div className="min-w-0 flex-1">
              <p className="truncate text-[15px] font-medium">{user?.full_name}</p>
              <p className="truncate text-[13px] text-[var(--text-secondary)]">{user?.email}</p>
            </div>
            <span className="hidden text-[13px] text-[var(--text-secondary)] @xl:inline">Manage Profile &amp; Photo</span>
            <ChevronRight className="h-4 w-4 text-[var(--text-muted)]" />
          </Link>
        </Group>

        <Group title="Appearance" footer="Your choice is saved in this browser.">
          <Row label="Theme" description="Light suits bright offices; dark is easier at night.">
            <SegmentedControl
              ariaLabel="Theme"
              value={theme}
              onChange={setTheme}
              options={[
                { value: "light", label: "Light Theme", icon: <Sun /> },
                { value: "dark", label: "Dark Theme", icon: <Moon /> },
              ]}
            />
          </Row>
          <div className="px-5 py-4">
            <AnimatedSwitch
              checked={sidebarExpanded}
              onChange={() => toggleSidebar()}
              label="Expanded sidebar"
              description="Show page names next to the icons on large screens."
            />
          </div>
          <div className="px-5 py-4">
            <AnimatedSwitch
              checked={guideOpen}
              onChange={setGuideOpen}
              label="Audit guide rail"
              description="Show the step-by-step audit guide on the right of every project page."
            />
          </div>
        </Group>

        <Group title="Rules & AI" footer="Engine switches are set per project.">
          <Link href="/compliance" className="flex items-center justify-between gap-4 px-5 py-4 transition-colors hover:bg-[var(--bg-hover)]">
            <div>
              <p className="text-[14px] font-medium">Rule engine &amp; RAG controls</p>
              <p className="mt-0.5 text-[13px] text-[var(--text-secondary)]">Turn the rule engine, regulation retrieval and unverified rules on or off.</p>
            </div>
            <ChevronRight className="h-4 w-4 shrink-0 text-[var(--text-muted)]" />
          </Link>
          <Row
            label="AI model"
            description="Language-model answers use the server's configured provider. They explain results but never change a rule outcome."
          >
            <Badge variant="neutral">Server-Managed Credentials</Badge>
          </Row>
        </Group>

        <Group title="Security & notifications">
          <Row label="Sessions" description="Sign-in tokens are short-lived, and every project is only visible to its owner." />
          <Row label="Notifications" description="Brief confirmations appear for uploads, setting changes and exports.">
            <Monitor className="h-4 w-4 text-[var(--text-muted)]" />
          </Row>
        </Group>
      </div>
    </AppShell>
  );
}
