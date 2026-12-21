"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Globe, Milestone, Plus, Sparkles } from "lucide-react";
import { useApp } from "@/components/providers/AppProvider";
import { apiFetch } from "@/lib/api";
import { Badge, Button, Card, Input, PageHeader } from "@/components/ui/primitives";
import { formatDate, statusTone } from "@/lib/utils";

export default function ProjectDetailPage() {
  const params = useParams();
  const projectId = String(params?.id || "");
  const { activeWorkspace } = useApp();
  const [data, setData] = useState<any | null>(null);
  const [milestoneTitle, setMilestoneTitle] = useState("");
  const [publicSlug, setPublicSlug] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!activeWorkspace || !projectId) return;
    const res = await apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/projects/${projectId}`);
    setData(res);
  }, [activeWorkspace, projectId]);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  async function addMilestone(e: React.FormEvent) {
    e.preventDefault();
    if (!activeWorkspace || !milestoneTitle.trim()) return;
    await apiFetch(`/api/v1/workspaces/${activeWorkspace.id}/projects/${projectId}/milestones`, {
      method: "POST",
      body: JSON.stringify({ title: milestoneTitle, status: "in_progress", is_public: true }),
    });
    setMilestoneTitle("");
    await load();
  }

  async function publishPublicPage() {
    if (!activeWorkspace || !data?.project) return;
    const slug = `${data.project.slug}-${data.project.id.slice(0, 6)}`;
    const res = await apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/public-pages`, {
      method: "POST",
      body: JSON.stringify({
        project_id: projectId,
        slug,
        headline: `${data.project.name} — Build Journey`,
        description: data.project.description || "Transparent engineering updates and milestones.",
        is_published: true,
        show_tech_stack: true,
        show_milestones: true,
      }),
    });
    setPublicSlug(res.page.slug);
  }

  if (!data) return <div className="text-sm text-bw-secondary">Loading project dashboard...</div>;

  const { project, counts, milestones } = data;

  return (
    <div className="space-y-6">
      <PageHeader
        title={project.name}
        subtitle={project.description || "Project intelligence dashboard"}
        actions={
          <>
            <Badge className={statusTone(project.status)}>{project.status}</Badge>
            <Button size="sm" variant="secondary" onClick={publishPublicPage}>
              <Globe className="w-3.5 h-3.5" /> Publish Public Page
            </Button>
            {publicSlug && (
              <Link href={`/p/${publicSlug}`} target="_blank">
                <Button size="sm">Open /p/{publicSlug}</Button>
              </Link>
            )}
          </>
        }
      />

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        {[
          { k: "Activities", v: counts.activities },
          { k: "Stories", v: counts.stories },
          { k: "Drafts", v: counts.drafts },
          { k: "Journal Entries", v: counts.journal_entries },
        ].map((item) => (
          <Card key={item.k} className="p-4">
            <div className="text-xs text-bw-muted">{item.k}</div>
            <div className="text-2xl font-bold mt-1">{item.v}</div>
          </Card>
        ))}
      </div>

      <Card className="p-6 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold flex items-center gap-2">
            <Milestone className="w-4 h-4 text-bw-indigo" /> Milestones
          </h2>
          <Link href="/stories">
            <Button size="sm" variant="ghost">
              <Sparkles className="w-3.5 h-3.5" /> View Stories
            </Button>
          </Link>
        </div>

        <form onSubmit={addMilestone} className="flex gap-2">
          <Input
            placeholder="Add milestone (e.g. Ship v0.5 streaming webhook worker)"
            value={milestoneTitle}
            onChange={(e) => setMilestoneTitle(e.target.value)}
          />
          <Button type="submit" size="sm">
            <Plus className="w-4 h-4" /> Add
          </Button>
        </form>

        <div className="space-y-2">
          {(milestones || []).map((m: any) => (
            <div key={m.id} className="flex items-center justify-between p-3 rounded-xl bg-bw-surface border border-bw-border">
              <div>
                <div className="text-sm font-medium">{m.title}</div>
                <div className="text-xs text-bw-muted">{formatDate(m.target_date || m.completed_at)}</div>
              </div>
              <Badge className={statusTone(m.status)}>{m.status}</Badge>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
