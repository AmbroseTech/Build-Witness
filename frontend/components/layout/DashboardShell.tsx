"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BarChart3,
  BookOpen,
  Calendar,
  Compass,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  Menu,
  Plug,
  Search,
  Send,
  Settings,
  Sparkles,
  Users,
  Wand2,
  X,
  FlaskConical,
  ExternalLink,
} from "lucide-react";
import { useApp } from "@/components/providers/AppProvider";
import { Badge, Button, Input, Select } from "@/components/ui/primitives";
import { cn } from "@/lib/utils";
import { apiFetch } from "@/lib/api";

const NAV_ITEMS = [
  { href: "/overview", label: "Overview", icon: LayoutDashboard },
  { href: "/projects", label: "Projects", icon: FolderKanban },
  { href: "/activity", label: "Activity", icon: Activity },
  { href: "/stories", label: "Stories", icon: Sparkles },
  { href: "/journal", label: "Build Journal", icon: BookOpen },
  { href: "/content", label: "AI Content Studio", icon: Wand2 },
  { href: "/calendar", label: "Calendar", icon: Calendar },
  { href: "/publishing", label: "Publishing", icon: Send },
  { href: "/analytics", label: "Analytics", icon: BarChart3 },
  { href: "/strategist", label: "AI Strategist", icon: Compass },
  { href: "/integrations", label: "Integrations", icon: Plug },
  { href: "/team", label: "Team", icon: Users },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function DashboardShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, workspaces, activeWorkspace, loading, setActiveWorkspaceById, logout, seedDemoWorkspace } = useApp();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<any | null>(null);
  const [seeding, setSeeding] = useState(false);

  async function runSearch(q: string) {
    setSearchQuery(q);
    if (!q.trim() || !activeWorkspace) {
      setSearchResults(null);
      return;
    }
    try {
      const data = await apiFetch<any>(
        `/api/v1/workspaces/${activeWorkspace.id}/search?q=${encodeURIComponent(q)}`
      );
      setSearchResults(data.results);
    } catch {
      setSearchResults(null);
    }
  }

  async function handleSeedDemo() {
    setSeeding(true);
    try {
      await seedDemoWorkspace(false);
      router.push("/overview");
    } finally {
      setSeeding(false);
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-bw-bg flex items-center justify-center">
        <div className="flex items-center gap-3 text-bw-secondary">
          <div className="w-4 h-4 rounded-full border-2 border-bw-indigo border-t-transparent animate-spin" />
          <span className="text-sm">Loading BuildWitness workspace...</span>
        </div>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="min-h-screen bg-bw-bg bg-grid-pattern flex items-center justify-center p-6">
        <div className="max-w-md w-full bg-bw-card border border-bw-border rounded-2xl p-8 text-center space-y-4">
          <div className="w-12 h-12 mx-auto rounded-xl bg-bw-indigo/20 border border-bw-indigo/30 flex items-center justify-center text-bw-indigo">
            <Sparkles className="w-6 h-6" />
          </div>
          <h2 className="text-xl font-semibold text-bw-text">Sign in to BuildWitness</h2>
          <p className="text-sm text-bw-secondary">
            Access your workspace, GitHub activity intelligence, story discovery, and AI content studio.
          </p>
          <div className="flex gap-3 justify-center pt-2">
            <Link href="/sign-in">
              <Button>Sign In</Button>
            </Link>
            <Link href="/register">
              <Button variant="secondary">Create Account</Button>
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const sidebarContent = (
    <div className="flex flex-col h-full bg-bw-surface border-r border-bw-border">
      <div className="p-4 border-b border-bw-border flex items-center justify-between">
        <Link href="/overview" className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-bw-indigo to-bw-sky flex items-center justify-center text-white font-bold text-sm shadow-glow">
            BW
          </div>
          <div>
            <div className="text-sm font-semibold text-bw-text leading-tight">BuildWitness</div>
            <div className="text-[11px] text-bw-muted leading-tight">Build-in-Public OS</div>
          </div>
        </Link>
        <button
          className="lg:hidden text-bw-secondary hover:text-bw-text"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation"
        >
          <X className="w-5 h-5" />
        </button>
      </div>

      <div className="p-3 border-b border-bw-border space-y-2">
        <label className="text-[11px] uppercase tracking-wider text-bw-muted font-medium">
          Workspace
        </label>
        <Select
          aria-label="Workspace selector"
          value={activeWorkspace?.id || ""}
          onChange={(e) => setActiveWorkspaceById(e.target.value)}
        >
          {workspaces.map((w) => (
            <option key={w.id} value={w.id}>
              {w.name} ({w.role})
            </option>
          ))}
        </Select>
        {activeWorkspace?.is_demo ? (
          <Badge className="w-full justify-center bg-amber-500/15 text-amber-300 border-amber-500/30">
            <FlaskConical className="w-3 h-3" /> Isolated Demo Workspace
          </Badge>
        ) : (
          <Button
            size="sm"
            variant="ghost"
            className="w-full justify-start text-xs text-bw-sky hover:text-sky-300"
            onClick={handleSeedDemo}
            disabled={seeding}
          >
            <FlaskConical className="w-3.5 h-3.5" />
            {seeding ? "Seeding Demo..." : "Launch Demo Workspace"}
          </Button>
        )}
      </div>

      <nav className="flex-1 overflow-y-auto p-3 space-y-0.5">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={() => setMobileOpen(false)}
              className={cn(
                "flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm font-medium transition-colors",
                active
                  ? "bg-bw-indigo/15 text-white border border-bw-indigo/30"
                  : "text-bw-secondary hover:text-bw-text hover:bg-white/5 border border-transparent"
              )}
            >
              <Icon className={cn("w-4 h-4", active ? "text-bw-indigo" : "text-bw-muted")} />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>

      <div className="p-3 border-t border-bw-border flex items-center justify-between gap-2">
        <div className="min-w-0">
          <div className="text-xs font-medium text-bw-text truncate">{user.name}</div>
          <div className="text-[11px] text-bw-muted truncate">{user.email}</div>
        </div>
        <Button
          size="sm"
          variant="ghost"
          aria-label="Sign out"
          onClick={async () => {
            await logout();
            router.push("/");
          }}
        >
          <LogOut className="w-4 h-4" />
        </Button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-bw-bg flex">
      {/* Desktop sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 sticky top-0 h-screen">{sidebarContent}</aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-64 h-full">{sidebarContent}</div>
          <div className="flex-1 bg-black/60" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      {/* Main area */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-30 h-14 bg-bw-bg/85 backdrop-blur-md border-b border-bw-border px-4 lg:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 flex-1 max-w-xl relative">
            <button
              className="lg:hidden text-bw-secondary hover:text-bw-text"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-bw-muted absolute left-3 top-1/2 -translate-y-1/2" />
              <Input
                value={searchQuery}
                onChange={(e) => runSearch(e.target.value)}
                placeholder="Search projects, stories, drafts, journal..."
                className="pl-9 py-1.5 text-xs bg-bw-surface/80"
              />
              {searchResults && (
                <div className="absolute left-0 right-0 mt-1 bg-bw-card border border-bw-border rounded-xl shadow-xl p-3 space-y-2 z-50 max-h-80 overflow-y-auto">
                  <div className="flex justify-between items-center text-[11px] text-bw-muted">
                    <span>Search Results</span>
                    <button onClick={() => { setSearchQuery(""); setSearchResults(null); }}>Close</button>
                  </div>
                  {(["projects", "stories", "drafts", "journal"] as const).map((k) =>
                    (searchResults[k] || []).length > 0 ? (
                      <div key={k} className="space-y-1">
                        <div className="text-[10px] uppercase text-bw-muted">{k}</div>
                        {searchResults[k].map((item: any) => (
                          <Link
                            key={item.id}
                            href={k === "projects" ? `/projects/${item.id}` : k === "stories" ? `/stories/${item.id}` : `/${k === "drafts" ? "content" : k}`}
                            onClick={() => setSearchResults(null)}
                            className="block px-2 py-1 rounded hover:bg-white/5 text-xs text-bw-text"
                          >
                            {item.name || item.title}
                          </Link>
                        ))}
                      </div>
                    ) : null
                  )}
                </div>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Link href="/content">
              <Button size="sm">
                <Wand2 className="w-3.5 h-3.5" /> New Post
              </Button>
            </Link>
            <Link href="/" className="hidden sm:inline-flex items-center gap-1 text-xs text-bw-secondary hover:text-bw-text px-2">
              Site <ExternalLink className="w-3 h-3" />
            </Link>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-8 max-w-7xl w-full mx-auto space-y-6">{children}</main>
      </div>
    </div>
  );
}
