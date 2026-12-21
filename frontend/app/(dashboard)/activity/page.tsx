"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Activity, Layers, Plus } from "lucide-react";
import { useApp } from "@/components/providers/AppProvider";
import { apiFetch } from "@/lib/api";
import { Badge, Button, Card, EmptyState, Input, PageHeader, Select, Textarea } from "@/components/ui/primitives";
import { formatDateTime } from "@/lib/utils";

export default function ActivityPage() {
  const { activeWorkspace } = useApp();
  const [events, setEvents] = useState<any[]>([]);
  const [projects, setProjects] = useState<any[]>([]);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [eventType, setEventType] = useState("manual_milestone");
  const [projectId, setProjectId] = useState("");
  const [groupMsg, setGroupMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    const [evRes, prRes] = await Promise.all([
      apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/activities`),
      apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/projects`),
    ]);
    setEvents(evRes.events || []);
    setProjects(prRes.projects || []);
    if (!projectId && prRes.projects?.[0]) setProjectId(prRes.projects[0].id);
  }, [activeWorkspace, projectId]);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  async function addActivity(e: React.FormEvent) {
    e.preventDefault();
    if (!activeWorkspace || !title.trim()) return;
    await apiFetch(`/api/v1/workspaces/${activeWorkspace.id}/activities`, {
      method: "POST",
      body: JSON.stringify({
        project_id: projectId || null,
        event_type: eventType,
        title,
        description,
      }),
    });
    setTitle("");
    setDescription("");
    await load();
  }

  async function runGrouping() {
    if (!activeWorkspace) return;
    const res = await apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/activities/group`, {
      method: "POST",
    });
    setGroupMsg(`Grouped activities into ${res.groups_created} work session(s).`);
    await load();
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Activity Stream"
        subtitle="Normalized commits, PRs, releases, webhooks, and manual engineering milestones."
        actions={
          <Button size="sm" variant="secondary" onClick={runGrouping}>
            <Layers className="w-3.5 h-3.5" /> Group Work Sessions
          </Button>
        }
      />

      {groupMsg && (
        <div className="rounded-xl bg-bw-indigo/15 border border-bw-indigo/30 px-4 py-2.5 text-xs text-indigo-200">
          {groupMsg}
        </div>
      )}

      <Card className="p-5">
        <form onSubmit={addActivity} className="space-y-3">
          <div className="text-sm font-medium">Log Manual Engineering Activity</div>
          <div className="grid sm:grid-cols-3 gap-3">
            <Input
              required
              placeholder="What did you build, fix, or learn?"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="sm:col-span-2"
            />
            <Select value={eventType} onChange={(e) => setEventType(e.target.value)}>
              <option value="manual_milestone">Milestone</option>
              <option value="bug_fix">Bug Fix</option>
              <option value="architecture_decision">Architecture Decision</option>
              <option value="release">Release</option>
              <option value="experiment">Experiment</option>
            </Select>
          </div>
          <Textarea
            rows={2}
            placeholder="Optional evidence, context, or technical details..."
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
          <div className="flex items-center justify-between gap-3">
            <Select value={projectId} onChange={(e) => setProjectId(e.target.value)} className="max-w-xs">
              <option value="">Workspace-wide</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </Select>
            <Button type="submit" size="sm">
              <Plus className="w-4 h-4" /> Capture Activity
            </Button>
          </div>
        </form>
      </Card>

      {events.length === 0 ? (
        <EmptyState
          icon={<Activity className="w-5 h-5" />}
          title="No activities captured yet"
          description="Connect GitHub in Integrations or log a manual engineering milestone above."
        />
      ) : (
        <div className="space-y-3">
          {events.map((ev) => (
            <Card key={ev.id} className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
              <div className="space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge className="bg-bw-indigo/15 text-indigo-300 border-bw-indigo/30">
                    {ev.provider} • {ev.event_type}
                  </Badge>
                  {ev.is_private_source && (
                    <Badge className="bg-amber-500/15 text-amber-300 border-amber-500/30">Private Repo</Badge>
                  )}
                  <span className="text-xs text-bw-muted">{formatDateTime(ev.occurred_at)}</span>
                </div>
                <div className="text-sm font-medium text-bw-text">{ev.title}</div>
                {ev.description && <p className="text-xs text-bw-secondary">{ev.description}</p>}
              </div>
              {ev.source_url && (
                <a
                  href={ev.source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-xs text-bw-sky hover:underline shrink-0"
                >
                  Source →
                </a>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
