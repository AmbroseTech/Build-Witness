"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  apiFetch,
  getStoredToken,
  getStoredWorkspaceId,
  setStoredToken,
  setStoredWorkspaceId,
} from "@/lib/api";

export interface UserMe {
  id: string;
  email: string;
  name: string;
  avatar_url?: string | null;
  email_verified: boolean;
  onboarding_completed: boolean;
}

export interface WorkspaceSummary {
  id: string;
  name: string;
  slug: string;
  role: string;
  is_demo: boolean;
  description?: string | null;
}

interface AppContextValue {
  user: UserMe | null;
  workspaces: WorkspaceSummary[];
  activeWorkspace: WorkspaceSummary | null;
  loading: boolean;
  authProviders: { google_oauth_configured: boolean; email_password_enabled: boolean };
  setActiveWorkspaceById: (id: string) => void;
  refreshMe: () => Promise<void>;
  logout: () => Promise<void>;
  seedDemoWorkspace: (reset?: boolean) => Promise<{ workspace_id: string; public_page_slug: string }>;
}

const AppContext = createContext<AppContextValue | undefined>(undefined);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserMe | null>(null);
  const [workspaces, setWorkspaces] = useState<WorkspaceSummary[]>([]);
  const [activeWorkspaceId, setActiveWorkspaceId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [authProviders, setAuthProviders] = useState({
    google_oauth_configured: false,
    email_password_enabled: true,
  });

  const refreshMe = useCallback(async () => {
    try {
      const data = await apiFetch<{
        user: UserMe;
        workspaces: WorkspaceSummary[];
      }>("/api/v1/auth/me");
      setUser(data.user);
      setWorkspaces(data.workspaces || []);
      const stored = getStoredWorkspaceId();
      const match = data.workspaces.find((w) => w.id === stored) || data.workspaces[0] || null;
      if (match) {
        setActiveWorkspaceId(match.id);
        setStoredWorkspaceId(match.id);
      }
    } catch {
      setUser(null);
      setWorkspaces([]);
      setActiveWorkspaceId(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    apiFetch<any>("/api/v1/health")
      .then((h) => {
        if (h?.auth) {
          setAuthProviders({
            google_oauth_configured: Boolean(h.auth.google_oauth_configured),
            email_password_enabled: true,
          });
        }
      })
      .catch(() => {});

    if (getStoredToken()) {
      refreshMe();
    } else {
      refreshMe();
    }
  }, [refreshMe]);

  const setActiveWorkspaceById = useCallback((id: string) => {
    setActiveWorkspaceId(id);
    setStoredWorkspaceId(id);
  }, []);

  const logout = useCallback(async () => {
    try {
      await apiFetch("/api/v1/auth/logout", { method: "POST" });
    } catch {
      // ignore
    }
    setStoredToken(null);
    setStoredWorkspaceId(null);
    setUser(null);
    setWorkspaces([]);
    setActiveWorkspaceId(null);
  }, []);

  const seedDemoWorkspace = useCallback(
    async (reset = false) => {
      const res = await apiFetch<{ workspace_id: string; public_page_slug: string }>(
        `/api/v1/workspaces/demo/seed${reset ? "?reset=true" : ""}`,
        { method: "POST" }
      );
      setStoredWorkspaceId(res.workspace_id);
      await refreshMe();
      return res;
    },
    [refreshMe]
  );

  const activeWorkspace = workspaces.find((w) => w.id === activeWorkspaceId) || workspaces[0] || null;

  return (
    <AppContext.Provider
      value={{
        user,
        workspaces,
        activeWorkspace,
        loading,
        authProviders,
        setActiveWorkspaceById,
        refreshMe,
        logout,
        seedDemoWorkspace,
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}
