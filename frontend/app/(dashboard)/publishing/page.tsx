"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Play, Send } from "lucide-react";
import { useApp } from "@/components/providers/AppProvider";
import { apiFetch } from "@/lib/api";
import { Badge, Button, Card, Input, PageHeader } from "@/components/ui/primitives";
import { formatDateTime, statusTone } from "@/lib/utils";

export default function PublishingPage() {
  const { activeWorkspace } = useApp();
  const [data, setData] = useState<{ scheduled: any[]; published: any[] }>({ scheduled: [], published: [] });
  const [externalUrl, setExternalUrl] = useState("https://x.com/builder/status/123456");

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    const res = await apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/publishing`);
    setData({ scheduled: res.scheduled || [], published: res.published || [] });
  }, [activeWorkspace]);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  async function execute(id: string) {
    if (!activeWorkspace) return;
    await apiFetch(`/api/v1/workspaces/${activeWorkspace.id}/publishing/scheduled/${id}/execute`, {
      method: "POST",
      body: JSON.stringify({ external_url: externalUrl }),
    });
    await load();
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Publishing Queue & History"
        subtitle="Explicitly distinguishes provider-confirmed vs. user-confirmed manual publications."
      />

      <Card className="p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-semibold">Pending & Retryable Queue</h2>
          <Input
            className="max-w-xs text-xs"
            value={externalUrl}
            onChange={(e) => setExternalUrl(e.target.value)}
            placeholder="Published post URL (for manual confirmation)"
          />
        </div>
        {data.scheduled.length === 0 ? (
          <p className="text-sm text-bw-secondary">No items in the publishing queue.</p>
        ) : (
          <div className="space-y-2">
            {data.scheduled.map((sp) => (
              <div key={sp.id} className="p-3.5 rounded-xl bg-bw-surface border border-bw-border flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <Badge className={statusTone(sp.status)}>{sp.status}</Badge>
                  <span className="text-sm font-medium">{sp.platform}</span>
                  <span className="text-xs text-bw-muted">{formatDateTime(sp.scheduled_for)}</span>
                </div>
                {["scheduled", "failed"].includes(sp.status) && (
                  <Button size="sm" onClick={() => execute(sp.id)}>
                    <Play className="w-3.5 h-3.5" /> Publish / Confirm Now
                  </Button>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>

      <Card className="p-5 space-y-3">
        <h2 className="text-base font-semibold flex items-center gap-2">
          <Send className="w-4 h-4 text-emerald-400" /> Published History
        </h2>
        {data.published.length === 0 ? (
          <p className="text-sm text-bw-secondary">No published posts recorded yet.</p>
        ) : (
          <div className="space-y-2">
            {data.published.map((pub) => (
              <div key={pub.id} className="p-3.5 rounded-xl bg-bw-surface border border-bw-border flex flex-wrap items-center justify-between gap-3">
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <Badge className="bg-emerald-500/15 text-emerald-300 border-emerald-500/30">
                      <CheckCircle2 className="w-3 h-3" /> {pub.confirmation_type}
                    </Badge>
                    <Badge>{pub.platform}</Badge>
                    <span className="text-xs text-bw-muted">{formatDateTime(pub.published_at)}</span>
                  </div>
                  <p className="text-xs text-bw-secondary line-clamp-1">{pub.body_snapshot}</p>
                </div>
                {pub.external_url && (
                  <a href={pub.external_url} target="_blank" rel="noreferrer" className="text-xs text-bw-sky hover:underline">
                    Open Post →
                  </a>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
