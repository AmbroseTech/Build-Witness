"use client";

import React, { useEffect, useState } from "react";
import { CreditCard, Download, ShieldCheck } from "lucide-react";
import { useApp } from "@/components/providers/AppProvider";
import { apiFetch } from "@/lib/api";
import { Badge, Button, Card, PageHeader } from "@/components/ui/primitives";

export default function SettingsPage() {
  const { user, activeWorkspace } = useApp();
  const [billing, setBilling] = useState<any | null>(null);
  const [aiHealth, setAiHealth] = useState<any | null>(null);
  const [exported, setExported] = useState<string | null>(null);

  useEffect(() => {
    if (!activeWorkspace) return;
    apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/billing`)
      .then(setBilling)
      .catch(() => {});
    apiFetch<any>("/api/v1/ai/health")
      .then(setAiHealth)
      .catch(() => {});
  }, [activeWorkspace]);

  async function exportMyData() {
    const data = await apiFetch<any>("/api/v1/auth/export");
    setExported(JSON.stringify(data, null, 2));
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Settings, Privacy & Billing"
        subtitle="Manage your account, AI provider status, plan entitlements, and full data export."
      />

      <div className="grid lg:grid-cols-2 gap-6">
        <Card className="p-6 space-y-3">
          <h2 className="text-base font-semibold flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-emerald-400" /> Account & AI Provider Status
          </h2>
          <div className="text-sm text-bw-secondary space-y-1">
            <div>Name: <span className="text-bw-text">{user?.name}</span></div>
            <div>Email: <span className="text-bw-text">{user?.email}</span></div>
            <div>
              Active AI Provider:{" "}
              <Badge className="bg-bw-indigo/15 text-indigo-300 border-bw-indigo/30">
                {aiHealth?.configured_provider || "fallback"} ({aiHealth?.model || "deterministic"})
              </Badge>
            </div>
          </div>
          <Button size="sm" variant="secondary" onClick={exportMyData}>
            <Download className="w-3.5 h-3.5" /> Export All Account Data (JSON)
          </Button>
        </Card>

        <Card className="p-6 space-y-3">
          <h2 className="text-base font-semibold flex items-center gap-2">
            <CreditCard className="w-4 h-4 text-bw-sky" /> Plan & Entitlements
          </h2>
          {billing?.plan ? (
            <div className="space-y-2 text-sm text-bw-secondary">
              <div className="flex items-center justify-between">
                <span>Current Plan</span>
                <Badge className="bg-emerald-500/15 text-emerald-300 border-emerald-500/30">
                  {billing.plan.name} (${(billing.plan.price_monthly_cents / 100).toFixed(0)}/mo)
                </Badge>
              </div>
              <div>Max Projects: {billing.plan.max_projects}</div>
              <div>Max Integrations: {billing.plan.max_integrations}</div>
              <div>Monthly AI Generations: {billing.plan.max_ai_generations_monthly}</div>
            </div>
          ) : (
            <p className="text-sm text-bw-secondary">Loading subscription details...</p>
          )}
        </Card>
      </div>

      {exported && (
        <Card className="p-5 space-y-2">
          <div className="flex justify-between items-center">
            <span className="text-xs font-semibold text-bw-sky">Account Data Export</span>
            <Button size="sm" variant="ghost" onClick={() => setExported(null)}>Close</Button>
          </div>
          <pre className="text-xs bg-bw-surface p-3 rounded-lg max-h-72 overflow-auto text-bw-secondary">
            {exported}
          </pre>
        </Card>
      )}
    </div>
  );
}
