"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import {
  FlaskConical,
  Wand2,
  LayoutDashboard,
  FolderKanban,
  FileCode2,
  Ruler,
  Box,
  ShieldCheck,
  BookOpen,
  Bot,
  MapPin,
  Wrench,
  BarChart3,
  FileDown,
  History,
  UserCircle,
  Settings,
  Sun,
  Moon,
  LogOut,
  Menu,
  X,
  PanelLeftOpen,
  PanelLeftClose,
  ChevronDown,
  ListChecks,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import { BrandLogo } from "@/components/BrandLogo";
import { UserAvatar } from "@/components/UserAvatar";
import { cn } from "@/components/ui/primitives";
import type { Project } from "@/types";

interface NavItem {
  href: string;
  label: string;
  icon: React.ElementType;
}

const NAV_GROUPS: Array<{ title: string; items: NavItem[] }> = [
  {
    title: "Overview",
    items: [
      { href: "/", label: "Dashboard", icon: LayoutDashboard },
      { href: "/projects", label: "Projects", icon: FolderKanban },
    ],
  },
  {
    title: "CAD & 3D",
    items: [
      { href: "/drawings", label: "Drawings", icon: FileCode2 },
      { href: "/viewer-2d", label: "2D Viewer", icon: Ruler },
      { href: "/viewer-3d", label: "3D Explorer", icon: Box },
    ],
  },
  {
    title: "Compliance & AI",
    items: [
      { href: "/compliance", label: "Compliance Audit", icon: ShieldCheck },
      { href: "/regulations", label: "Regulations & RAG", icon: BookOpen },
      { href: "/rule-studio", label: "Rule Studio", icon: Wand2 },
      { href: "/rules", label: "Rule Register", icon: ListChecks },
      { href: "/assistant", label: "AI Assistant", icon: Bot },
      { href: "/corrections", label: "Corrections", icon: Wrench },
    ],
  },
  {
    title: "Site & Reports",
    items: [
      { href: "/gis", label: "GIS Site Intelligence", icon: MapPin },
      { href: "/analytics", label: "Analytics", icon: BarChart3 },
      { href: "/evaluation", label: "ML Evaluation", icon: FlaskConical },
      { href: "/reports", label: "Reports", icon: FileDown },
      { href: "/activity", label: "Activity History", icon: History },
    ],
  },
  {
    title: "Account",
    items: [
      { href: "/profile", label: "Profile", icon: UserCircle },
      { href: "/settings", label: "Settings", icon: Settings },
    ],
  },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const {
    token,
    user,
    theme,
    toggleTheme,
    logout,
    sidebarExpanded,
    toggleSidebar,
    activeProjectId,
    setActiveProjectId,
    pushToast,
  } = useAppStore();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [accountMenuOpen, setAccountMenuOpen] = useState(false);

  const { data: projects } = useQuery({
    queryKey: ["projects-nav"],
    queryFn: () => apiFetch<Project[]>("/api/projects"),
    enabled: Boolean(token),
  });

  useEffect(() => {
    if (projects && projects.length > 0) {
      const exists = projects.some((p) => p.id === activeProjectId);
      if (!activeProjectId || !exists) {
        setActiveProjectId(projects[0].id);
      }
    }
  }, [projects, activeProjectId, setActiveProjectId]);

  const handleLogout = async () => {
    try {
      await apiFetch("/api/auth/logout", { method: "POST" });
    } catch {
      // Ignore network errors during logout
    }
    logout();
    pushToast({ title: "Signed out", variant: "info" });
    router.push("/login");
  };

  const isRouteActive = (href: string) =>
    href === "/"
      ? pathname === "/"
      : pathname === href || pathname.startsWith(`${href}/`);

  return (
    <div className="flex min-h-screen bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      {/* Desktop Collapsible Icon-Rail Sidebar */}
      <aside
        className={cn(
          "hidden shrink-0 flex-col border-r border-[var(--border-subtle)] bg-[var(--bg-surface)] transition-all duration-200 lg:flex sticky top-0 h-screen z-40",
          sidebarExpanded ? "w-64" : "w-[68px]"
        )}
      >
        <div
          className={cn(
            "flex h-16 items-center border-b border-[var(--border-subtle)]",
            sidebarExpanded ? "justify-between px-4" : "justify-center px-2"
          )}
        >
          <Link href="/" aria-label="RERA AUDITOR AI Home">
            <BrandLogo compact={!sidebarExpanded} size={34} />
          </Link>
          {sidebarExpanded && (
            <button
              onClick={toggleSidebar}
              data-testid="sidebar-toggle"
              aria-label="Collapse sidebar"
              className="rounded-lg p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-panel)] hover:text-[var(--text-primary)] cursor-pointer"
            >
              <PanelLeftClose className="h-4 w-4" />
            </button>
          )}
        </div>

        {!sidebarExpanded && (
          <div className="flex justify-center border-b border-[var(--border-subtle)] py-2">
            <button
              onClick={toggleSidebar}
              data-testid="sidebar-toggle"
              aria-label="Expand sidebar"
              className="group relative flex h-9 w-9 items-center justify-center rounded-lg text-[var(--text-secondary)] hover:bg-[var(--bg-panel)] hover:text-[var(--text-primary)] cursor-pointer"
            >
              <PanelLeftOpen className="h-4 w-4" />
              <span className="pointer-events-none absolute left-full ml-3 whitespace-nowrap rounded-md border border-[var(--border-subtle)] bg-[#080808] px-2.5 py-1 text-xs font-medium text-white opacity-0 shadow-lg transition-opacity duration-150 group-hover:opacity-100 z-50">
                Expand Sidebar
              </span>
            </button>
          </div>
        )}

        <nav
          aria-label="Main navigation"
          className="flex-1 space-y-4 overflow-y-auto overflow-x-visible px-2.5 py-3"
        >
          {NAV_GROUPS.map((group) => (
            <div key={group.title} className="space-y-1">
              {sidebarExpanded ? (
                <div className="px-2.5 pb-1 text-xs font-semibold text-[var(--text-muted)]">
                  {group.title}
                </div>
              ) : (
                <div className="mx-auto my-1 h-px w-6 bg-[var(--border-subtle)]" />
              )}

              {group.items.map((item) => {
                const Icon = item.icon;
                const active = isRouteActive(item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={cn(
                      "group relative flex items-center rounded-lg text-sm font-medium transition-colors",
                      sidebarExpanded
                        ? "gap-3 px-3 py-2"
                        : "h-10 w-10 mx-auto justify-center",
                      active
                        ? "bg-[var(--accent-soft)] text-[var(--accent-primary)]"
                        : "text-[var(--text-secondary)] hover:bg-[var(--bg-panel)] hover:text-[var(--text-primary)]"
                    )}
                  >
                    {active && (
                      <span className="absolute left-0 top-2 bottom-2 w-0.5 rounded-full bg-[var(--accent-primary)]" />
                    )}
                    <Icon className="h-[18px] w-[18px] shrink-0" />
                    {sidebarExpanded ? (
                      <span className="truncate">{item.label}</span>
                    ) : (
                      <span className="pointer-events-none absolute left-full ml-3 whitespace-nowrap rounded-md border border-[var(--border-subtle)] bg-[#080808] px-2.5 py-1 text-xs font-medium text-white opacity-0 shadow-lg transition-opacity duration-150 group-hover:opacity-100 z-50">
                        {item.label}
                      </span>
                    )}
                  </Link>
                );
              })}
            </div>
          ))}
        </nav>

        <div className="border-t border-[var(--border-subtle)] p-2.5">
          <Link
            href="/profile"
            className={cn(
              "group relative flex items-center rounded-lg p-1.5 hover:bg-[var(--bg-panel)] transition-colors",
              sidebarExpanded ? "gap-2.5" : "justify-center"
            )}
          >
            <UserAvatar size="sm" />
            {sidebarExpanded ? (
              <div className="min-w-0 flex-1">
                <div className="truncate text-xs font-semibold">
                  {user?.full_name || "Engineer"}
                </div>
                <div className="truncate text-[10px] text-[var(--text-muted)]">
                  {user?.professional_role || user?.email}
                </div>
              </div>
            ) : (
              <span className="pointer-events-none absolute left-full ml-3 whitespace-nowrap rounded-md border border-[var(--border-subtle)] bg-[#080808] px-2.5 py-1 text-xs font-medium text-white opacity-0 shadow-lg transition-opacity duration-150 group-hover:opacity-100 z-50">
                {user?.full_name || "Profile"}
              </span>
            )}
          </Link>
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Engineering Header Bar */}
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-[var(--border-subtle)] bg-[var(--bg-surface)]/92 px-4 -md lg:px-6">
          <div className="flex min-w-0 items-center gap-3">
            <button
              onClick={() => setMobileNavOpen(true)}
              className="rounded-lg p-2 text-[var(--text-secondary)] hover:bg-[var(--bg-panel)] lg:hidden"
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="lg:hidden">
              <BrandLogo compact size={30} />
            </div>

            {projects && projects.length > 0 && (
              <div className="hidden items-center gap-2 sm:flex">
                <span className="text-xs font-medium text-[var(--text-muted)]">
                  Active project
                </span>
                <select
                  aria-label="Select active project"
                  value={activeProjectId || ""}
                  onChange={(e) => setActiveProjectId(e.target.value)}
                  className="max-w-[240px] truncate rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-panel)] px-2.5 py-1.5 text-xs font-semibold text-[var(--text-primary)] focus:outline-none focus:ring-2 focus:ring-[var(--accent-primary)]"
                >
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} ({p.jurisdiction})
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={toggleTheme}
              data-testid="theme-toggle"
              aria-label="Switch color theme"
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-panel)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)] hover:border-[var(--border-strong)] cursor-pointer"
            >
              {theme === "dark" ? (
                <>
                  <Sun className="h-3.5 w-3.5 text-[var(--status-review)]" />
                  <span className="hidden sm:inline">Light</span>
                </>
              ) : (
                <>
                  <Moon className="h-3.5 w-3.5 text-[var(--accent-primary)]" />
                  <span className="hidden sm:inline">Dark</span>
                </>
              )}
            </button>

            <div className="relative">
              <button
                onClick={() => setAccountMenuOpen(!accountMenuOpen)}
                className="flex items-center gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2 py-1 hover:bg-[var(--bg-panel)] cursor-pointer"
                aria-label="Account menu"
              >
                <UserAvatar size="sm" />
                <span className="hidden max-w-[120px] truncate text-xs font-medium md:inline">
                  {user?.full_name || "Account"}
                </span>
                <ChevronDown className="h-3.5 w-3.5 text-[var(--text-muted)]" />
              </button>

              {accountMenuOpen && (
                <>
                  <div
                    className="fixed inset-0 z-40"
                    onClick={() => setAccountMenuOpen(false)}
                  />
                  <div className="surface-card absolute right-0 z-50 mt-2 w-52 p-1.5 shadow-xl">
                    <div className="border-b border-[var(--border-subtle)] px-3 py-2 text-xs">
                      <div className="truncate font-semibold">
                        {user?.full_name}
                      </div>
                      <div className="truncate text-[11px] text-[var(--text-muted)]">
                        {user?.email}
                      </div>
                    </div>
                    <Link
                      href="/profile"
                      onClick={() => setAccountMenuOpen(false)}
                      className="mt-1 flex items-center gap-2 rounded-md px-3 py-2 text-xs hover:bg-[var(--bg-panel)]"
                    >
                      <UserCircle className="h-3.5 w-3.5" />
                      Profile &amp; Photo
                    </Link>
                    <Link
                      href="/settings"
                      onClick={() => setAccountMenuOpen(false)}
                      className="flex items-center gap-2 rounded-md px-3 py-2 text-xs hover:bg-[var(--bg-panel)]"
                    >
                      <Settings className="h-3.5 w-3.5" />
                      Settings
                    </Link>
                    <button
                      onClick={handleLogout}
                      className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-xs text-[var(--status-fail)] hover:bg-[var(--bg-panel)] cursor-pointer"
                    >
                      <LogOut className="h-3.5 w-3.5" />
                      Sign Out
                    </button>
                  </div>
                </>
              )}
            </div>
          </div>
        </header>

        {/* Mobile Slide-Out Navigation Drawer with Backdrop */}
        <AnimatePresence>
          {mobileNavOpen && (
            <div className="fixed inset-0 z-50 lg:hidden">
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                onClick={() => setMobileNavOpen(false)}
                className="fixed inset-0 bg-[#080808]/70 -xs"
              />
              <motion.aside
                initial={{ x: -280 }}
                animate={{ x: 0 }}
                exit={{ x: -280 }}
                transition={{ type: "spring", damping: 28, stiffness: 320 }}
                className="fixed inset-y-0 left-0 z-50 flex w-72 flex-col border-r border-[var(--border-subtle)] bg-[var(--bg-surface)] shadow-2xl"
              >
                <div className="flex h-16 items-center justify-between border-b border-[var(--border-subtle)] px-4">
                  <BrandLogo size={32} />
                  <button
                    onClick={() => setMobileNavOpen(false)}
                    className="rounded-lg p-1.5 text-[var(--text-secondary)] hover:bg-[var(--bg-panel)]"
                    aria-label="Close navigation drawer"
                  >
                    <X className="h-5 w-5" />
                  </button>
                </div>

                <nav className="flex-1 space-y-4 overflow-y-auto p-3">
                  {NAV_GROUPS.map((group) => (
                    <div key={group.title} className="space-y-1">
                      <div className="px-3 pb-1 text-xs font-semibold text-[var(--text-muted)]">
                        {group.title}
                      </div>
                      {group.items.map((item) => {
                        const Icon = item.icon;
                        const active = isRouteActive(item.href);
                        return (
                          <Link
                            key={item.href}
                            href={item.href}
                            onClick={() => setMobileNavOpen(false)}
                            className={cn(
                              "flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium",
                              active
                                ? "bg-[var(--accent-soft)] text-[var(--accent-primary)]"
                                : "text-[var(--text-secondary)] hover:bg-[var(--bg-panel)] hover:text-[var(--text-primary)]"
                            )}
                          >
                            <Icon className="h-4 w-4 shrink-0" />
                            <span>{item.label}</span>
                          </Link>
                        );
                      })}
                    </div>
                  ))}
                </nav>

                <div className="border-t border-[var(--border-subtle)] p-3">
                  <button
                    onClick={handleLogout}
                    className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-[var(--status-fail)] hover:bg-[var(--bg-panel)]"
                  >
                    <LogOut className="h-4 w-4" />
                    Sign Out
                  </button>
                </div>
              </motion.aside>
            </div>
          )}
        </AnimatePresence>

        <main className="mx-auto w-full max-w-[1600px] flex-1 p-4 sm:p-6">
          {children}
        </main>
      </div>
    </div>
  );
}
