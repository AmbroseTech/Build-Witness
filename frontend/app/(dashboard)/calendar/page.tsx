"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Calendar as CalendarIcon, Plus, XCircle } from "lucide-react";
import { useApp } from "@/components/providers/AppProvider";
import { apiFetch } from "@/lib/api";
import { Badge, Button, Card, EmptyState, Input, PageHeader, Select } from "@/components/ui/primitives";
import { formatDateTime, statusTone } from "@/lib/utils";

export default function CalendarPage() {
  const { activeWorkspace } = useApp();
  const [drafts, setDrafts] = useState<any[]>([]);
  const [scheduled, setScheduled] = useState<any[]>([]);
  const [draftId, setDraftId] = useState("");
  const [scheduledFor, setScheduledFor] = useState(() => {
    const d = new Date(Date.now() + 3600_000);
    return d.toISOString().slice(0, 16);
  });

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    const [drRes, pubRes] = await Promise.all([
      apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/drafts`),
      apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/publishing`),
    ]);
    setDrafts(drRes.drafts || []);
    setScheduled(pubRes.scheduled || []);
    if (!draftId && drRes.drafts?.[0]) setDraftId(drRes.drafts[0].id);
  }, [activeWorkspace, draftId]);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  async function schedulePost(e: React.FormEvent) {
    e.preventDefault();
    if (!activeWorkspace || !draftId) return;
    await apiFetch(`/api/v1/workspaces/${activeWorkspace.id}/publishing/schedule`, {
      method: "POST",
      body: JSON.stringify({
        draft_id: draftId,
        scheduled_for: new Date(scheduledFor).toISOString(),
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
      }),
    });
    await load();
  }

  async function cancelPost(id: string) {
    if (!activeWorkspace) return;
    await apiFetch(`/api/v1/workspaces/${activeWorkspace.id}/publishing/scheduled/${id}/cancel`, {
      method: "POST",
    });
    await load();
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Content Calendar"
        subtitle="Schedule reviewed drafts with timezone awareness and idempotent queue protection."
      />

      <Card className="p-5">
        <form onSubmit={schedulePost} className="grid sm:grid-cols-3 gap-3 items-end">
          <div className="space-y-1">
            <label className="text-xs text-bw-secondary">Select Draft</label>
            <Select value={draftId} onChange={(e) => setDraftId(e.target.value)}>
              {drafts.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.title} ({d.platform})
                </option>
              ))}
            </Select>
          </div>
          <div className="space-y-1">
            <label className="text-xs text-bw-secondary">Scheduled Time</label>
            <Input
              type="datetime-local"
              value={scheduledFor}
              onChange={(e) => setScheduledFor(e.target.value)}
            />
          </div>
          <Button type="submit" size="sm">
            <Plus className="w-4 h-4" /> Schedule Draft
          </Button>
        </form>
      </Card>

      {scheduled.length === 0 ? (
        <EmptyState
          icon={<CalendarIcon className="w-5 h-5" />}
          title="No scheduled posts"
          description="Schedule a draft above to build a consistent weekly shipping cadence."
        />
      ) : (
        <div className="space-y-3">
          {scheduled.map((sp) => (
            <Card key={sp.id} className="p-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <Badge className={statusTone(sp.status)}>{sp.status}</Badge>
                  <Badge>{sp.platform}</Badge>
                  <span className="text-xs text-bw-muted">{formatDateTime(sp.scheduled_for)} ({sp.timezone})</span>
                </div>
                <div className="text-xs text-bw-secondary mt-1">
                  Attempts: {sp.retry_count} • Draft ID: {sp.draft_id.slice(0, 8)}
                </div>
              </div>
              {sp.status === "scheduled" && (
                <Button size="sm" variant="ghost" onClick={() => cancelPost(sp.id)}>
                  <XCircle className="w-3.5 h-3.5" /> Cancel
                </Button>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
