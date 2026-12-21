"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Plug, RefreshCw, Unplug } from "lucide-react";
import { useApp } from "@/components/providers/AppProvider";
import { apiFetch } from "@/lib/api";
import { Badge, Button, Card, Input, PageHeader } from "@/components/ui/primitives";
import { statusTone } from "@/lib/utils";

export default function IntegrationsPage() {
  const { activeWorkspace } = useApp();
  const [catalog, setCatalog] = useState<any[]>([]);
  const [integrations, setIntegrations] = useState<any[]>([]);
  const [token, setToken] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    const [cat, list] = await Promise.all([
      apiFetch<any>("/api/v1/integrations/catalog"),
      apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/integrations`),
    ]);
    setCatalog(cat.providers || []);
    setIntegrations(list.integrations || []);
  }, [activeWorkspace]);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  async function connect(provider: string) {
    if (!activeWorkspace) return;
    setMsg(null);
    try {
      await apiFetch(`/api/v1/workspaces/${activeWorkspace.id}/integrations/connect`, {
        method: "POST",
        body: JSON.stringify({
          provider,
          access_token: token || undefined,
          display_name: `${provider.toUpperCase()} Integration`,
        }),
      });
      setToken("");
      setMsg(`Connected ${provider}.`);
      await load();
    } catch (err: any) {
      setMsg(err.message);
    }
  }

  async function sync(integrationId: string) {
    if (!activeWorkspace) return;
    const res = await apiFetch<any>(
      `/api/v1/workspaces/${activeWorkspace.id}/integrations/${integrationId}/sync`,
      { method: "POST", body: JSON.stringify({}) }
    );
    setMsg(`Sync completed: ${res.sync.events_created} new event(s) captured.`);
    await load();
  }

  async function disconnect(integrationId: string) {
    if (!activeWorkspace) return;
    await apiFetch(`/api/v1/workspaces/${activeWorkspace.id}/integrations/${integrationId}`, {
      method: "DELETE",
    });
    setMsg("Integration disconnected and credentials revoked.");
    await load();
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Developer Integrations"
        subtitle="Connect GitHub (first-class REST + webhook sync) and extensible adapters for GitLab, Bitbucket, Linear, Jira, Notion, Slack, and Discord."
      />

      {msg && (
        <div className="rounded-xl bg-bw-indigo/15 border border-bw-indigo/30 px-4 py-2.5 text-xs text-indigo-200">
          {msg}
        </div>
      )}

      {integrations.length > 0 && (
        <Card className="p-5 space-y-3">
          <h2 className="text-base font-semibold">Connected Integrations</h2>
          {integrations.map((ig) => (
            <div key={ig.id} className="p-4 rounded-xl bg-bw-surface border border-bw-border flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-medium text-sm">{ig.display_name}</span>
                  <Badge className={statusTone(ig.status)}>{ig.status}</Badge>
                </div>
                <div className="text-xs text-bw-muted mt-1">
                  Provider: {ig.provider} • Repos tracked: {ig.repositories?.length || 0}
                </div>
              </div>
              <div className="flex gap-2">
                <Button size="sm" variant="secondary" onClick={() => sync(ig.id)}>
                  <RefreshCw className="w-3.5 h-3.5" /> Sync Now
                </Button>
                <Button size="sm" variant="ghost" onClick={() => disconnect(ig.id)}>
                  <Unplug className="w-3.5 h-3.5" /> Disconnect
                </Button>
              </div>
            </div>
          ))}
        </Card>
      )}

      <Card className="p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-semibold">Integration Catalog</h2>
          <Input
            type="password"
            className="max-w-xs text-xs"
            placeholder="Optional Personal Access Token (e.g. GitHub PAT)"
            value={token}
            onChange={(e) => setToken(e.target.value)}
          />
        </div>
        <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {catalog.map((p) => (
            <div key={p.provider} className="p-4 rounded-xl bg-bw-surface border border-bw-border flex flex-col justify-between gap-3">
              <div>
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-sm capitalize">{p.provider}</span>
                  <Badge>{p.tier}</Badge>
                </div>
                <p className="text-xs text-bw-secondary mt-1.5">{p.description}</p>
              </div>
              <Button size="sm" variant="secondary" onClick={() => connect(p.provider)}>
                <Plug className="w-3.5 h-3.5" /> Connect
              </Button>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
