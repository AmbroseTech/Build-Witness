"use client";

import React, { useCallback, useEffect, useState } from "react";
import { BarChart3, RotateCcw, Upload } from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useApp } from "@/components/providers/AppProvider";
import { apiFetch } from "@/lib/api";
import { Badge, Button, Card, PageHeader, Textarea } from "@/components/ui/primitives";

const SAMPLE_CSV = `date,platform,title,impressions,likes,comments,shares,clicks,bookmarks,follower_delta
2026-12-18,x_thread,How we eliminated tail-latency spikes in PulseAPI,3420,118,22,31,94,45,19
2026-12-20,linkedin_post,Shipping v0.4.0 async ingestion lessons,2150,74,15,12,51,18,11`;

export default function AnalyticsPage() {
  const { activeWorkspace } = useApp();
  const [dash, setDash] = useState<any | null>(null);
  const [csvText, setCsvText] = useState(SAMPLE_CSV);
  const [preview, setPreview] = useState<any | null>(null);

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    const res = await apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/analytics`);
    setDash(res);
  }, [activeWorkspace]);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  async function runPreview() {
    if (!activeWorkspace) return;
    const res = await apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/analytics/import/preview`, {
      method: "POST",
      body: JSON.stringify({ csv_text: csvText }),
    });
    setPreview(res);
  }

  async function confirmImport() {
    if (!activeWorkspace) return;
    await apiFetch(`/api/v1/workspaces/${activeWorkspace.id}/analytics/import/confirm`, {
      method: "POST",
      body: JSON.stringify({ filename: "manual-metrics.csv", csv_text: csvText }),
    });
    setPreview(null);
    await load();
  }

  async function undoImport(importId: string) {
    if (!activeWorkspace) return;
    await apiFetch(`/api/v1/workspaces/${activeWorkspace.id}/analytics/imports/${importId}/undo`, {
      method: "POST",
    });
    await load();
  }

  const t = dash?.totals || {};

  return (
    <div className="space-y-6">
      <PageHeader
        title="Audience & Content Analytics"
        subtitle="100% real CSV-imported or verified provider metrics — zero fabricated numbers."
      />

      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        {[
          ["Impressions", t.impressions ?? 0],
          ["Likes", t.likes ?? 0],
          ["Comments", t.comments ?? 0],
          ["Clicks", t.clicks ?? 0],
          ["Avg Engagement %", `${t.avg_engagement_rate ?? 0}%`],
        ].map(([label, val]) => (
          <Card key={String(label)} className="p-4">
            <div className="text-xs text-bw-muted">{label}</div>
            <div className="text-2xl font-bold mt-1">{val}</div>
          </Card>
        ))}
      </div>

      <Card className="p-6 space-y-4">
        <h2 className="text-base font-semibold flex items-center gap-2">
          <BarChart3 className="w-4 h-4 text-bw-sky" /> Impressions & Engagement Over Time
        </h2>
        <div className="h-64 w-full">
          {(dash?.time_series || []).length > 0 ? (
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={dash.time_series}>
                <CartesianGrid strokeDasharray="3 3" stroke="#263248" />
                <XAxis dataKey="date" stroke="#94A3B8" fontSize={12} />
                <YAxis stroke="#94A3B8" fontSize={12} />
                <Tooltip
                  contentStyle={{ backgroundColor: "#172033", borderColor: "#263248", borderRadius: 12 }}
                />
                <Line type="monotone" dataKey="impressions" stroke="#6366F1" strokeWidth={2.5} dot={{ r: 4 }} />
                <Line type="monotone" dataKey="engagements" stroke="#38BDF8" strokeWidth={2.5} dot={{ r: 4 }} />
              </LineChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-full flex items-center justify-center text-sm text-bw-secondary">
              Import CSV analytics below to populate charts.
            </div>
          )}
        </div>
      </Card>

      {(dash?.insights || []).length > 0 && (
        <div className="grid md:grid-cols-2 gap-4">
          {dash.insights.map((ins: any, idx: number) => (
            <Card key={idx} className="p-5 space-y-1.5 border-bw-indigo/30">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-sm font-semibold">{ins.title}</h3>
                <Badge>n = {ins.sample_size} ({ins.confidence})</Badge>
              </div>
              <p className="text-xs text-bw-secondary">{ins.description}</p>
            </Card>
          ))}
        </div>
      )}

      <Card className="p-6 space-y-4">
        <h2 className="text-base font-semibold flex items-center gap-2">
          <Upload className="w-4 h-4 text-bw-indigo" /> CSV Analytics Import (Preview → Confirm → Undo)
        </h2>
        <Textarea rows={4} value={csvText} onChange={(e) => setCsvText(e.target.value)} className="font-mono text-xs" />
        <div className="flex gap-2">
          <Button size="sm" variant="secondary" onClick={runPreview}>Preview CSV</Button>
          <Button size="sm" onClick={confirmImport}>Import Rows</Button>
        </div>
        {preview && (
          <div className="text-xs text-bw-secondary bg-bw-surface p-3 rounded-lg border border-bw-border">
            Preview: {preview.total_rows} row(s), {preview.valid_rows} valid, {preview.error_count} error(s).
          </div>
        )}

        {(dash?.imports || []).length > 0 && (
          <div className="space-y-2 pt-2 border-t border-bw-border">
            <div className="text-xs font-medium text-bw-secondary">Recent Imports</div>
            {dash.imports.map((imp: any) => (
              <div key={imp.id} className="flex items-center justify-between text-xs bg-bw-surface p-2.5 rounded-lg border border-bw-border">
                <span>
                  {imp.filename} • {imp.rows_imported} imported, {imp.rows_skipped} skipped ({imp.status})
                </span>
                {imp.status === "completed" && (
                  <Button size="sm" variant="ghost" onClick={() => undoImport(imp.id)}>
                    <RotateCcw className="w-3 h-3" /> Undo
                  </Button>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
