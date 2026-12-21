"use client";

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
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
  ChevronsUpDown,
  Search,
  Check,
  CornerDownLeft,
  Folder,
  ListChecks,
} from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/useAppStore";
import { BrandLogo, BrandMark } from "@/components/BrandLogo";
import { UserAvatar } from "@/components/UserAvatar";
import { cn } from "@/components/ui/primitives";
import { WorkflowGuide } from "@/components/WorkflowRail";
import { useWorkflow } from "@/hooks/useWorkflow";
import type { Project } from "@/types";

interface NavItem {
  href: string;
  label: string;
  icon: React.ElementType;
  keywords?: string;
}

export const NAV_GROUPS: Array<{ title: string; items: NavItem[] }> = [
  {
    title: "Overview",
    items: [
      { href: "/", label: "Dashboard", icon: LayoutDashboard, keywords: "home summary kpi" },
      { href: "/projects", label: "Projects", icon: FolderKanban, keywords: "workspace new" },
    ],
  },
  {
    title: "CAD & 3D",
    items: [
      { href: "/drawings", label: "Drawings", icon: FileCode2, keywords: "upload dxf ifc pdf" },
      { href: "/viewer-2d", label: "2D Viewer", icon: Ruler, keywords: "plan cad vector" },
      { href: "/viewer-3d", label: "3D Explorer", icon: Box, keywords: "model building bim" },
    ],
  },
  {
    title: "Compliance & AI",
    items: [
      { href: "/compliance", label: "Compliance Audit", icon: ShieldCheck, keywords: "rules check findings" },
      { href: "/regulations", label: "Regulations & RAG", icon: BookOpen, keywords: "knowledge search coverage" },
      { href: "/rule-studio", label: "Rule Studio", icon: Wand2, keywords: "rules edit configure" },
      { href: "/rules", label: "Rule Register", icon: ListChecks, keywords: "verify evidence official source gazette" },
      { href: "/assistant", label: "AI Assistant", icon: Bot, keywords: "chat ask" },
      { href: "/corrections", label: "Corrections", icon: Wrench, keywords: "fix review" },
    ],
  },
  {
    title: "Site & Reports",
    items: [
      { href: "/gis", label: "GIS Site Intelligence", icon: MapPin, keywords: "map location site" },
      { href: "/analytics", label: "Analytics", icon: BarChart3, keywords: "charts trends" },
      { href: "/evaluation", label: "ML Evaluation", icon: FlaskConical, keywords: "precision recall f1 dataset" },
      { href: "/reports", label: "Reports", icon: FileDown, keywords: "pdf export download" },
      { href: "/activity", label: "Activity History", icon: History, keywords: "log audit trail" },
    ],
  },
  {
    title: "Account",
    items: [
      { href: "/profile", label: "Profile", icon: UserCircle, keywords: "photo name" },
      { href: "/settings", label: "Settings", icon: Settings, keywords: "theme preferences" },
    ],
  },
];

const ALL_ITEMS = NAV_GROUPS.flatMap((g) => g.items.map((i) => ({ ...i, group: g.title })));

function useIsRouteActive() {
  const pathname = usePathname();
  return useCallback(
    (href: string) =>
      href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`),
    [pathname]
  );
}

/* ------------------------------------------------------------------ */
/* Navigation list (shared by desktop sidebar and mobile drawer)        */
/* ------------------------------------------------------------------ */

function NavList({
  expanded,
  onNavigate,
}: {
  expanded: boolean;
  onNavigate?: () => void;
}) {
  const isActive = useIsRouteActive();
  return (
    <nav aria-label="Main navigation" className={cn("flex flex-col", expanded ? "gap-6" : "gap-3")}>
      {NAV_GROUPS.map((group, gi) => (
        <div key={group.title} className="flex flex-col gap-0.5">
          {expanded ? (
            <div className="px-3 pb-1.5 text-xs font-medium text-[var(--text-muted)]">{group.title}</div>
          ) : (
            gi > 0 && <div className="mx-auto mb-2 h-px w-7 bg-[var(--border-subtle)]" aria-hidden />
          )}
          {group.items.map((item) => {
            const Icon = item.icon;
            const active = isActive(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={onNavigate}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "group/nav relative flex items-center rounded-lg text-[13.5px] font-medium transition-colors duration-150",
                  expanded ? "h-9 gap-3 px-3" : "mx-auto h-10 w-10 justify-center",
                  active
                    ? "bg-[var(--accent-soft)] text-[var(--accent-primary)]"
                    : "text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
                )}
              >
                {active && expanded && (
                  <span className="absolute -left-3 top-1.5 bottom-1.5 w-[3px] rounded-r-full bg-[var(--accent-primary)]" aria-hidden />
                )}
                <Icon className="h-[18px] w-[18px] shrink-0" strokeWidth={1.9} />
                {expanded ? (
                  <span className="truncate">{item.label}</span>
                ) : (
                  <span
                    role="tooltip"
                    className="pointer-events-none absolute left-full z-50 ml-3 whitespace-nowrap rounded-md bg-[#171b26] px-2.5 py-1.5 text-xs font-medium text-white opacity-0 shadow-lg transition-opacity duration-150 group-hover/nav:opacity-100 group-focus-visible/nav:opacity-100 dark:bg-[#e9ebf1] dark:text-[#0d0f14]"
                  >
                    {item.label}
                  </span>
                )}
              </Link>
            );
          })}
        </div>
      ))}
    </nav>
  );
}

/* ------------------------------------------------------------------ */
/* Project switcher                                                    */
/* ------------------------------------------------------------------ */

function ProjectSwitcher({ projects }: { projects: Project[] }) {
  const { activeProjectId, setActiveProjectId } = useAppStore();
  const [open, setOpen] = useState(false);
  const active = projects.find((p) => p.id === activeProjectId) ?? projects[0];
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onDoc = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("mousedown", onDoc);
    window.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDoc);
      window.removeEventListener("keydown", onKey);
    };
  }, [open]);

  return (
    <div ref={ref} className="relative min-w-0">
      {/* Native select kept for keyboard/assistive users and automated tests */}
      <label className="sr-only" htmlFor="active-project-select">
        Active project
      </label>
      <select
        id="active-project-select"
        aria-label="Select active project"
        value={active?.id || ""}
        onChange={(e) => setActiveProjectId(e.target.value)}
        className="sr-only"
        tabIndex={-1}
      >
        {projects.map((p) => (
          <option key={p.id} value={p.id}>
            {p.name} ({p.jurisdiction})
          </option>
        ))}
      </select>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={`Active project: ${active?.name ?? "none"}. Change project`}
        className="flex h-9 max-w-[380px] min-w-0 cursor-pointer items-center gap-2.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] pl-2 pr-2.5 text-left shadow-[var(--shadow-card)] transition-colors hover:border-[var(--border-strong)]"
      >
        <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-[var(--accent-soft)] text-[var(--accent-primary)]">
          <Folder className="h-3.5 w-3.5" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block truncate text-[13px] font-medium leading-4">{active?.name}</span>
        </span>
        <span className="hidden shrink-0 rounded bg-[var(--bg-panel)] px-1.5 py-px text-[11px] font-medium text-[var(--text-secondary)] xl:inline">
          {active?.jurisdiction}
        </span>
        <ChevronsUpDown className="h-3.5 w-3.5 shrink-0 text-[var(--text-muted)]" />
      </button>

      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: -4 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -4 }}
            transition={{ duration: 0.14 }}
            className="absolute left-0 top-full z-50 mt-2 w-[min(340px,calc(100vw-2rem))] overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] shadow-[var(--shadow-popover)]"
          >
            <div className="border-b border-[var(--border-subtle)] px-3.5 py-2.5 text-xs font-medium text-[var(--text-muted)]">
              Switch active project
            </div>
            <ul role="listbox" aria-label="Projects" className="max-h-72 overflow-y-auto p-1.5">
              {projects.map((p) => {
                const selected = p.id === active?.id;
                return (
                  <li key={p.id} role="option" aria-selected={selected}>
                    <button
                      type="button"
                      onClick={() => {
                        setActiveProjectId(p.id);
                        setOpen(false);
                      }}
                      className={cn(
                        "flex w-full cursor-pointer items-center gap-3 rounded-lg px-2.5 py-2 text-left transition-colors hover:bg-[var(--bg-hover)]",
                        selected && "bg-[var(--bg-hover)]"
                      )}
                    >
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-[13px] font-medium">{p.name}</span>
                        <span className="block truncate text-xs text-[var(--text-muted)]">
                          {[p.city, p.jurisdiction].filter(Boolean).join(", ")} · {p.drawings_count ?? 0} drawings
                        </span>
                      </span>
                      {selected && <Check className="h-4 w-4 shrink-0 text-[var(--accent-primary)]" />}
                    </button>
                  </li>
                );
              })}
            </ul>
            <div className="border-t border-[var(--border-subtle)] p-1.5">
              <Link
                href="/projects"
                onClick={() => setOpen(false)}
                className="flex items-center gap-2 rounded-lg px-2.5 py-2 text-[13px] font-medium text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
              >
                <FolderKanban className="h-4 w-4" />
                Manage projects
              </Link>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Command palette (search pages and projects)                         */
/* ------------------------------------------------------------------ */

function CommandPalette({
  open,
  onClose,
  projects,
}: {
  open: boolean;
  onClose: () => void;
  projects: Project[];
}) {
  const router = useRouter();
  const setActiveProjectId = useAppStore((s) => s.setActiveProjectId);
  const [q, setQ] = useState("");
  const [cursor, setCursor] = useState(0);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open) {
      setQ("");
      setCursor(0);
      setTimeout(() => inputRef.current?.focus(), 20);
    }
  }, [open]);

  const results = useMemo(() => {
    const term = q.trim().toLowerCase();
    const pages = ALL_ITEMS.filter((i) =>
      !term || `${i.label} ${i.group} ${i.keywords ?? ""}`.toLowerCase().includes(term)
    ).map((i) => ({
      key: `page:${i.href}`,
      kind: "Page" as const,
      label: i.label,
      sub: i.group,
      icon: i.icon,
      run: () => router.push(i.href),
    }));
    const projs = projects
      .filter((p) => !term || `${p.name} ${p.jurisdiction} ${p.city ?? ""}`.toLowerCase().includes(term))
      .slice(0, 6)
      .map((p) => ({
        key: `project:${p.id}`,
        kind: "Project" as const,
        label: p.name,
        sub: [p.city, p.jurisdiction].filter(Boolean).join(", "),
        icon: Folder,
        run: () => {
          setActiveProjectId(p.id);
          router.push(`/projects/${p.id}`);
        },
      }));
    return [...projs, ...pages];
  }, [q, projects, router, setActiveProjectId]);

  useEffect(() => setCursor(0), [q]);

  const choose = (i: number) => {
    const r = results[i];
    if (!r) return;
    r.run();
    onClose();
  };

  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-[70] flex items-start justify-center px-4 pt-[12vh]" role="dialog" aria-modal="true" aria-label="Search">
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 bg-[#0d0f14]/45 backdrop-blur-[2px]"
            onClick={onClose}
          />
          <motion.div
            initial={{ opacity: 0, y: -8, scale: 0.99 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -8, scale: 0.99 }}
            transition={{ duration: 0.16 }}
            className="relative w-full max-w-xl overflow-hidden rounded-2xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] shadow-[var(--shadow-popover)]"
          >
            <div className="flex items-center gap-3 border-b border-[var(--border-subtle)] px-4">
              <Search className="h-4 w-4 shrink-0 text-[var(--text-muted)]" />
              <input
                ref={inputRef}
                value={q}
                onChange={(e) => setQ(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "ArrowDown") {
                    e.preventDefault();
                    setCursor((c) => Math.min(c + 1, results.length - 1));
                  } else if (e.key === "ArrowUp") {
                    e.preventDefault();
                    setCursor((c) => Math.max(c - 1, 0));
                  } else if (e.key === "Enter") {
                    e.preventDefault();
                    choose(cursor);
                  } else if (e.key === "Escape") {
                    onClose();
                  }
                }}
                placeholder="Search pages and projects"
                aria-label="Search pages and projects"
                className="h-14 w-full bg-transparent text-[15px] text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:outline-none"
              />
              <kbd className="hidden rounded border border-[var(--border-subtle)] px-1.5 py-0.5 text-[11px] text-[var(--text-muted)] sm:inline">Esc</kbd>
            </div>
            <ul className="max-h-[52vh] overflow-y-auto p-2" role="listbox" aria-label="Results">
              {results.length === 0 && (
                <li className="px-3 py-8 text-center text-[13px] text-[var(--text-muted)]">
                  Nothing matches “{q}”.
                </li>
              )}
              {results.map((r, i) => {
                const Icon = r.icon;
                const showHeading = i === 0 || results[i - 1].kind !== r.kind;
                return (
                  <React.Fragment key={r.key}>
                    {showHeading && (
                      <li className="px-3 pb-1 pt-2.5 text-xs font-medium text-[var(--text-muted)]" aria-hidden>
                        {r.kind === "Project" ? "Projects" : "Pages"}
                      </li>
                    )}
                    <li role="option" aria-selected={i === cursor}>
                      <button
                        type="button"
                        onMouseEnter={() => setCursor(i)}
                        onClick={() => choose(i)}
                        className={cn(
                          "flex w-full cursor-pointer items-center gap-3 rounded-lg px-3 py-2.5 text-left",
                          i === cursor ? "bg-[var(--bg-hover)]" : ""
                        )}
                      >
                        <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md border border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-secondary)]">
                          <Icon className="h-3.5 w-3.5" />
                        </span>
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-[13.5px] font-medium">{r.label}</span>
                          {r.sub && <span className="block truncate text-xs text-[var(--text-muted)]">{r.sub}</span>}
                        </span>
                        {i === cursor && <CornerDownLeft className="h-3.5 w-3.5 shrink-0 text-[var(--text-muted)]" />}
                      </button>
                    </li>
                  </React.Fragment>
                );
              })}
            </ul>
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  );
}

/* ------------------------------------------------------------------ */
/* Shell                                                               */
/* ------------------------------------------------------------------ */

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
    guideOpen,
    setGuideOpen,
  } = useAppStore();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [mobileGuideOpen, setMobileGuideOpen] = useState(false);
  const workflow = useWorkflow();
  const [accountMenuOpen, setAccountMenuOpen] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);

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

  // Close the mobile drawers on route change.
  useEffect(() => {
    setMobileNavOpen(false);
    setMobileGuideOpen(false);
  }, [pathname]);

  // ⌘K / Ctrl+K opens search.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setSearchOpen((o) => !o);
      }
      if (e.key === "Escape") setAccountMenuOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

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

  const guideAvailable =
    Boolean(workflow.project) && !["/profile", "/settings"].some((r) => pathname.startsWith(r));
  const guideDone = workflow.steps.filter((st) => st.done).length;

  const current = ALL_ITEMS.find((i) =>
    i.href === "/" ? pathname === "/" : pathname === i.href || pathname.startsWith(`${i.href}/`)
  );

  return (
    <div className="flex min-h-screen bg-[var(--bg-canvas)] text-[var(--text-primary)]">
      {/* Desktop sidebar */}
      <aside
        className={cn(
          "sticky top-0 z-40 hidden h-screen shrink-0 flex-col border-r border-[var(--border-subtle)] bg-[var(--glass)] backdrop-blur-xl transition-[width] duration-200 ease-out lg:flex",
          sidebarExpanded ? "w-[236px]" : "w-[72px]"
        )}
      >
        <div
          className={cn(
            "flex h-16 shrink-0 items-center",
            sidebarExpanded ? "justify-between pl-5 pr-3" : "justify-center"
          )}
        >
          <Link href="/" aria-label="RERA Auditor AI home" className="rounded-lg">
            <BrandLogo compact={!sidebarExpanded} size={32} />
          </Link>
          {sidebarExpanded && (
            <button
              onClick={toggleSidebar}
              data-testid="sidebar-toggle"
              aria-label="Collapse sidebar"
              className="cursor-pointer rounded-lg p-2 text-[var(--text-muted)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
            >
              <PanelLeftClose className="h-4 w-4" />
            </button>
          )}
        </div>

        {!sidebarExpanded && (
          <div className="flex justify-center pb-3">
            <button
              onClick={toggleSidebar}
              data-testid="sidebar-toggle"
              aria-label="Expand sidebar"
              className="group/nav relative flex h-10 w-10 cursor-pointer items-center justify-center rounded-lg text-[var(--text-muted)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
            >
              <PanelLeftOpen className="h-4 w-4" />
              <span className="pointer-events-none absolute left-full z-50 ml-3 whitespace-nowrap rounded-md bg-[#171b26] px-2.5 py-1.5 text-xs font-medium text-white opacity-0 shadow-lg transition-opacity group-hover/nav:opacity-100 dark:bg-[#e9ebf1] dark:text-[#0d0f14]">
                Expand sidebar
              </span>
            </button>
          </div>
        )}

        <div className={cn("flex-1 overflow-y-auto pb-6 pt-2", sidebarExpanded ? "px-3" : "px-2")}>
          <NavList expanded={sidebarExpanded} />
        </div>

        <div className="shrink-0 border-t border-[var(--border-subtle)] p-3">
          <Link
            href="/profile"
            className={cn(
              "group/nav relative flex items-center rounded-lg p-2 transition-colors hover:bg-[var(--bg-hover)]",
              sidebarExpanded ? "gap-3" : "justify-center"
            )}
          >
            <UserAvatar size="sm" />
            {sidebarExpanded ? (
              <div className="min-w-0 flex-1">
                <div className="truncate text-[13px] font-medium">{user?.full_name || "Engineer"}</div>
                <div className="truncate text-xs text-[var(--text-muted)]">
                  {user?.professional_role || user?.email}
                </div>
              </div>
            ) : (
              <span className="pointer-events-none absolute left-full z-50 ml-3 whitespace-nowrap rounded-md bg-[#171b26] px-2.5 py-1.5 text-xs font-medium text-white opacity-0 shadow-lg transition-opacity group-hover/nav:opacity-100 dark:bg-[#e9ebf1] dark:text-[#0d0f14]">
                {user?.full_name || "Profile"}
              </span>
            )}
          </Link>
        </div>
      </aside>

      {/* Main column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-[var(--border-subtle)] bg-[var(--glass-canvas)] px-4 backdrop-blur-xl backdrop-saturate-150 sm:px-6 lg:px-8">
          <div className="flex min-w-0 flex-1 items-center gap-3">
            <button
              onClick={() => setMobileNavOpen(true)}
              className="-ml-1 cursor-pointer rounded-lg p-2 text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] lg:hidden"
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <Link href="/" className="lg:hidden" aria-label="RERA Auditor AI home">
              <BrandMark size={28} />
            </Link>

            {current && (
              <div className="hidden min-w-0 items-center gap-2 text-[13px] md:flex">
                <span className="text-[var(--text-muted)]">{current.group}</span>
                <span className="text-[var(--border-strong)]">/</span>
                <span className="truncate font-medium text-[var(--text-primary)]">{current.label}</span>
              </div>
            )}

            {projects && projects.length > 0 && (
              <>
                <span className="mx-1 hidden h-5 w-px bg-[var(--border-subtle)] md:block" aria-hidden />
                <div className="hidden min-w-0 sm:block">
                  <ProjectSwitcher projects={projects} />
                </div>
              </>
            )}
          </div>

          <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
            <button
              type="button"
              onClick={() => setSearchOpen(true)}
              aria-label="Search pages and projects"
              className="flex h-9 cursor-pointer items-center gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] px-2.5 text-[13px] text-[var(--text-muted)] shadow-[var(--shadow-card)] transition-colors hover:border-[var(--border-strong)] hover:text-[var(--text-secondary)] sm:w-56 sm:px-3"
            >
              <Search className="h-4 w-4 shrink-0" />
              <span className="hidden flex-1 text-left sm:inline">Search</span>
              <kbd className="hidden rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] px-1.5 text-[11px] font-medium sm:inline">
                Ctrl K
              </kbd>
            </button>

            {guideAvailable && (
              <button
                type="button"
                onClick={() => {
                  if (typeof window !== "undefined" && window.innerWidth >= 1280) setGuideOpen(!guideOpen);
                  else setMobileGuideOpen(true);
                }}
                aria-label={guideOpen ? "Hide audit guide" : "Show audit guide"}
                aria-pressed={guideOpen}
                title="Audit guide"
                className={cn(
                  "flex h-9 cursor-pointer items-center gap-1.5 rounded-full px-2.5 text-[13px] font-medium transition-colors",
                  guideOpen
                    ? "text-[var(--accent-primary)] hover:bg-[var(--accent-soft)] xl:bg-[var(--accent-soft)]"
                    : "text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
                )}
              >
                <ListChecks className="h-[18px] w-[18px]" />
                <span className="hidden tabular-nums md:inline">
                  {guideDone}/{workflow.steps.length}
                </span>
              </button>
            )}

            <button
              onClick={toggleTheme}
              data-testid="theme-toggle"
              aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
              title={theme === "dark" ? "Light theme" : "Dark theme"}
              className="flex h-9 w-9 cursor-pointer items-center justify-center rounded-lg text-[var(--text-secondary)] transition-colors hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
            >
              {theme === "dark" ? <Sun className="h-[18px] w-[18px]" /> : <Moon className="h-[18px] w-[18px]" />}
            </button>

            <div className="relative">
              <button
                onClick={() => setAccountMenuOpen(!accountMenuOpen)}
                className="flex h-9 cursor-pointer items-center gap-2 rounded-lg pl-1 pr-1.5 transition-colors hover:bg-[var(--bg-hover)]"
                aria-label="Account menu"
                aria-haspopup="menu"
                aria-expanded={accountMenuOpen}
              >
                <UserAvatar size="sm" />
                <ChevronDown className="hidden h-3.5 w-3.5 text-[var(--text-muted)] sm:block" />
              </button>

              <AnimatePresence>
                {accountMenuOpen && (
                  <>
                    <div className="fixed inset-0 z-40" onClick={() => setAccountMenuOpen(false)} />
                    <motion.div
                      role="menu"
                      initial={{ opacity: 0, y: -4 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -4 }}
                      transition={{ duration: 0.14 }}
                      className="absolute right-0 z-50 mt-2 w-64 overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--bg-elevated)] shadow-[var(--shadow-popover)]"
                    >
                      <div className="flex items-center gap-3 border-b border-[var(--border-subtle)] px-4 py-3.5">
                        <UserAvatar size="md" />
                        <div className="min-w-0">
                          <div className="truncate text-[13.5px] font-semibold">{user?.full_name}</div>
                          <div className="truncate text-xs text-[var(--text-muted)]">{user?.email}</div>
                        </div>
                      </div>
                      <div className="p-1.5">
                        <Link
                          role="menuitem"
                          href="/profile"
                          onClick={() => setAccountMenuOpen(false)}
                          className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
                        >
                          <UserCircle className="h-4 w-4" />
                          Profile &amp; photo
                        </Link>
                        <Link
                          role="menuitem"
                          href="/settings"
                          onClick={() => setAccountMenuOpen(false)}
                          className="flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] text-[var(--text-secondary)] hover:bg-[var(--bg-hover)] hover:text-[var(--text-primary)]"
                        >
                          <Settings className="h-4 w-4" />
                          Settings
                        </Link>
                      </div>
                      <div className="border-t border-[var(--border-subtle)] p-1.5">
                        <button
                          role="menuitem"
                          onClick={handleLogout}
                          className="flex w-full cursor-pointer items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] text-[var(--status-fail)] hover:bg-[var(--status-fail-bg)]"
                        >
                          <LogOut className="h-4 w-4" />
                          Sign Out
                        </button>
                      </div>
                    </motion.div>
                  </>
                )}
              </AnimatePresence>
            </div>
          </div>
        </header>

        {/* Mobile drawer */}
        <AnimatePresence>
          {mobileNavOpen && (
            <div className="fixed inset-0 z-50 lg:hidden">
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                onClick={() => setMobileNavOpen(false)}
                className="fixed inset-0 bg-[#0d0f14]/50 backdrop-blur-[2px]"
              />
              <motion.aside
                initial={{ x: -300 }}
                animate={{ x: 0 }}
                exit={{ x: -300 }}
                transition={{ type: "spring", damping: 30, stiffness: 340 }}
                className="fixed inset-y-0 left-0 z-50 flex w-[288px] max-w-[85vw] flex-col border-r border-[var(--border-subtle)] bg-[var(--bg-surface)] shadow-2xl"
              >
                <div className="flex h-16 shrink-0 items-center justify-between pl-5 pr-3">
                  <BrandLogo size={30} />
                  <button
                    onClick={() => setMobileNavOpen(false)}
                    className="cursor-pointer rounded-lg p-2 text-[var(--text-secondary)] hover:bg-[var(--bg-hover)]"
                    aria-label="Close navigation drawer"
                  >
                    <X className="h-5 w-5" />
                  </button>
                </div>

                {projects && projects.length > 0 && (
                  <div className="px-4 pb-3 sm:hidden">
                    <ProjectSwitcher projects={projects} />
                  </div>
                )}

                <div className="flex-1 overflow-y-auto px-3 pb-6 pt-1">
                  <NavList expanded onNavigate={() => setMobileNavOpen(false)} />
                </div>

                <div className="flex shrink-0 items-center gap-3 border-t border-[var(--border-subtle)] p-4">
                  <UserAvatar size="sm" />
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-[13px] font-medium">{user?.full_name || "Engineer"}</div>
                    <div className="truncate text-xs text-[var(--text-muted)]">{user?.email}</div>
                  </div>
                  <button
                    onClick={handleLogout}
                    aria-label="Sign Out"
                    className="cursor-pointer rounded-lg p-2 text-[var(--status-fail)] hover:bg-[var(--status-fail-bg)]"
                  >
                    <LogOut className="h-4 w-4" />
                  </button>
                </div>
              </motion.aside>
            </div>
          )}
        </AnimatePresence>

        <CommandPalette open={searchOpen} onClose={() => setSearchOpen(false)} projects={projects ?? []} />

        {/* Mobile / tablet guide drawer */}
        <AnimatePresence>
          {mobileGuideOpen && guideAvailable && (
            <div className="fixed inset-0 z-50 xl:hidden">
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                onClick={() => setMobileGuideOpen(false)}
                className="fixed inset-0 bg-black/30 backdrop-blur-sm"
              />
              <motion.aside
                initial={{ x: 340 }}
                animate={{ x: 0 }}
                exit={{ x: 340 }}
                transition={{ type: "spring", damping: 30, stiffness: 340 }}
                className="fixed inset-y-0 right-0 z-50 w-[320px] max-w-[88vw] overflow-y-auto bg-[var(--bg-surface)] p-6 shadow-2xl"
                aria-label="Audit guide"
              >
                <WorkflowGuide inline onClose={() => setMobileGuideOpen(false)} onNavigate={() => setMobileGuideOpen(false)} />
              </motion.aside>
            </div>
          )}
        </AnimatePresence>

        <div className="flex min-w-0 flex-1">
          <main className="@container mx-auto w-full min-w-0 max-w-[1440px] flex-1 px-4 py-6 sm:px-6 sm:py-9 lg:px-9 xl:px-10">
            {children}
          </main>

          {guideAvailable && guideOpen && (
            <aside
              className="sticky top-16 hidden h-[calc(100vh-4rem)] w-[268px] shrink-0 overflow-y-auto border-l border-[var(--border-subtle)] bg-[var(--glass)] px-6 py-7 backdrop-blur-xl xl:block"
              aria-label="Audit guide"
            >
              <WorkflowGuide onClose={() => setGuideOpen(false)} />
            </aside>
          )}
        </div>
      </div>
    </div>
  );
}
