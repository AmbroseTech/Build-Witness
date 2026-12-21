"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  ArrowRight,
  BarChart3,
  FolderKanban,
  Globe,
  Send,
  Sparkles,
  Wand2,
} from "lucide-react";
import { useApp } from "@/components/providers/AppProvider";
import { apiFetch } from "@/lib/api";
import { Badge, Button, Card, PageHeader } from "@/components/ui/primitives";
import { formatDateTime, statusTone } from "@/lib/utils";

export default function OverviewPage() {
  const { activeWorkspace } = useApp();
  const [overview, setOverview] = useState<any | null>(null);
  const [publicPages, setPublicPages] = useState<any[]>([]);

  useEffect(() => {
    if (!activeWorkspace) return;
    apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/overview`)
      .then(setOverview)
      .catch(() => {});
    apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/public-pages`)
      .then((res) => setPublicPages(res.pages || []))
      .catch(() => {});
  }, [activeWorkspace]);

  const s = overview?.summary || {};
  const stats = [
    { label: "Projects", value: s.projects_count ?? 0, icon: FolderKanban, href: "/projects" },
    { label: "Captured Activities", value: s.activities_count ?? 0, icon: Activity, href: "/activity" },
    { label: "Discovered Stories", value: s.stories_count ?? 0, icon: Sparkles, href: "/stories" },
    { label: "Content Drafts", value: s.drafts_count ?? 0, icon: Wand2, href: "/content" },
    { label: "Scheduled", value: s.scheduled_count ?? 0, icon: Send, href: "/calendar" },
    { label: "Published", value: s.published_count ?? 0, icon: BarChart3, href: "/publishing" },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        title="Workspace Overview"
        subtitle={`Active workspace: ${activeWorkspace?.name || "—"}`}
        actions={
          <>
            <Link href="/stories">
              <Button variant="secondary" size="sm">
                <Sparkles className="w-3.5 h-3.5" /> Discover Stories
              </Button>
            </Link>
            <Link href="/content">
              <Button size="sm">
                <Wand2 className="w-3.5 h-3.5" /> Open Content Studio
              </Button>
            </Link>
          </>
        }
      />

      <div className="grid grid-cols-2 lg:grid-cols-6 gap-4">
        {stats.map((st) => {
          const Icon = st.icon;
          return (
            <Link key={st.label} href={st.href}>
              <Card className="p-4 hover:border-bw-indigo/50 transition-colors space-y-2">
                <div className="flex items-center justify-between text-bw-muted">
                  <span className="text-xs">{st.label}</span>
                  <Icon className="w-4 h-4 text-bw-indigo" />
                </div>
                <div className="text-2xl font-bold text-bw-text">{st.value}</div>
              </Card>
            </Link>
          );
        })}
      </div>

      {publicPages.length > 0 && (
        <Card className="p-5 border-bw-sky/30 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-bw-sky/15 text-bw-sky flex items-center justify-center">
              <Globe className="w-5 h-5" />
            </div>
            <div>
              <div className="text-sm font-semibold text-bw-text">Live Public Project Journey</div>
              <div className="text-xs text-bw-secondary">{publicPages[0].headline}</div>
            </div>
          </div>
          <Link href={`/p/${publicPages[0].slug}`} target="_blank">
            <Button size="sm" variant="secondary">
              View Public Page <ArrowRight className="w-3.5 h-3.5" />
            </Button>
          </Link>
        </Card>
      )}

      <div className="grid lg:grid-cols-2 gap-6">
        <Card className="p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">Recent Stories</h2>
            <Link href="/stories" className="text-xs text-bw-sky hover:underline">
              View all
            </Link>
          </div>
          <div className="space-y-3">
            {(overview?.recent_stories || []).length === 0 ? (
              <p className="text-sm text-bw-secondary">No stories discovered yet. Sync GitHub or add activity first.</p>
            ) : (
              overview.recent_stories.map((st: any) => (
                <Link
                  key={st.id}
                  href={`/stories/${st.id}`}
                  className="block p-3.5 rounded-xl bg-bw-surface border border-bw-border hover:border-bw-indigo/40 transition-colors"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-medium text-bw-text">{st.title}</span>
                    <Badge className={statusTone(st.status)}>{st.status}</Badge>
                  </div>
                  <div className="text-xs text-bw-muted mt-1">
                    Score {Math.round(st.total_score || 0)}/100 • {formatDateTime(st.created_at)}
                  </div>
                </Link>
              ))
            )}
          </div>
        </Card>

        <Card className="p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">Recent Content Drafts</h2>
            <Link href="/content" className="text-xs text-bw-sky hover:underline">
              Open studio
            </Link>
          </div>
          <div className="space-y-3">
            {(overview?.recent_drafts || []).length === 0 ? (
              <p className="text-sm text-bw-secondary">No drafts generated yet.</p>
            ) : (
              overview.recent_drafts.map((d: any) => (
                <Link
                  key={d.id}
                  href="/content"
                  className="block p-3.5 rounded-xl bg-bw-surface border border-bw-border hover:border-bw-indigo/40 transition-colors"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-medium text-bw-text">{d.title}</span>
                    <Badge className={statusTone(d.status)}>{d.platform}</Badge>
                  </div>
                  <div className="text-xs text-bw-muted mt-1">Updated {formatDateTime(d.updated_at)}</div>
                </Link>
              ))
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
