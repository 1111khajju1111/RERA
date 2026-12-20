import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { UserProfile } from "@/types";

export interface ToastItem {
  id: string;
  title: string;
  description?: string;
  variant: "success" | "error" | "info";
}

interface AppState {
  _hasHydrated: boolean;
  setHasHydrated: (state: boolean) => void;
  token: string | null;
  user: UserProfile | null;
  theme: "dark" | "light";
  sidebarExpanded: boolean;
  guideOpen: boolean;
  activeProjectId: string | null;
  highlightedObjectId: string | null;
  highlightedRuleCategory: string | null;
  toasts: ToastItem[];
  setAuth: (token: string, user: UserProfile) => void;
  setUser: (user: UserProfile) => void;
  logout: () => void;
  toggleTheme: () => void;
  setTheme: (theme: "dark" | "light") => void;
  toggleSidebar: () => void;
  setGuideOpen: (open: boolean) => void;
  setActiveProjectId: (id: string | null) => void;
  setHighlight: (objectId: string | null, category?: string | null) => void;
  pushToast: (toast: Omit<ToastItem, "id">) => void;
  dismissToast: (id: string) => void;
}

export const useAppStore = create<AppState>()(
  persist(
    (set) => ({
      _hasHydrated: false,
      setHasHydrated: (state) => set({ _hasHydrated: state }),
      token: null,
      user: null,
      theme: "light",
      sidebarExpanded: true,
      guideOpen: true,
      activeProjectId: null,
      highlightedObjectId: null,
      highlightedRuleCategory: null,
      toasts: [],
      setAuth: (token, user) => set({ token, user }),
      setUser: (user) => set({ user }),
      logout: () => set({ token: null, user: null, activeProjectId: null }),
      toggleTheme: () =>
        set((s) => ({ theme: s.theme === "dark" ? "light" : "dark" })),
      setTheme: (theme) => set({ theme }),
      toggleSidebar: () =>
        set((s) => ({ sidebarExpanded: !s.sidebarExpanded })),
      setGuideOpen: (open) => set({ guideOpen: open }),
      setActiveProjectId: (id) => set({ activeProjectId: id }),
      setHighlight: (objectId, category = null) =>
        set({
          highlightedObjectId: objectId,
          highlightedRuleCategory: category,
        }),
      pushToast: (toast) =>
        set((s) => {
          const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
          setTimeout(() => {
            useAppStore.getState().dismissToast(id);
          }, 4200);
          return { toasts: [...s.toasts, { ...toast, id }] };
        }),
      dismissToast: (id) =>
        set((s) => ({ toasts: s.toasts.filter((t) => t.id !== id) })),
    }),
    {
      name: "rera-auditor-storage",
      onRehydrateStorage: () => (state) => {
        state?.setHasHydrated(true);
      },
      partialize: (state) => ({
        token: state.token,
        user: state.user,
        theme: state.theme,
        sidebarExpanded: state.sidebarExpanded,
        guideOpen: state.guideOpen,
        activeProjectId: state.activeProjectId,
      }),
    }
  )
);
