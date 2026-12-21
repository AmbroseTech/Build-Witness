"use client";

import React, { useCallback, useEffect, useState } from "react";
import { BookOpen, Download, Plus, Sparkles } from "lucide-react";
import { useApp } from "@/components/providers/AppProvider";
import { apiFetch } from "@/lib/api";
import { Badge, Button, Card, EmptyState, Input, PageHeader, Textarea } from "@/components/ui/primitives";
import { formatDate } from "@/lib/utils";

export default function JournalPage() {
  const { activeWorkspace } = useApp();
  const [entries, setEntries] = useState<any[]>([]);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [exportedMd, setExportedMd] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    const res = await apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/journal`);
    setEntries(res.entries || []);
  }, [activeWorkspace]);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  async function createEntry(e: React.FormEvent) {
    e.preventDefault();
    if (!activeWorkspace || !title.trim()) return;
    await apiFetch(`/api/v1/workspaces/${activeWorkspace.id}/journal`, {
      method: "POST",
      body: JSON.stringify({ title, content_markdown: content, mood: "focused" }),
    });
    setTitle("");
    setContent("");
    await load();
  }

  async function generateSummary() {
    if (!activeWorkspace) return;
    await apiFetch(`/api/v1/workspaces/${activeWorkspace.id}/journal/generate-summary?period=weekly`, {
      method: "POST",
    });
    await load();
  }

  async function exportMarkdown() {
    if (!activeWorkspace) return;
    const res = await apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/journal/export`);
    setExportedMd(res.markdown);
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Build Journal"
        subtitle="Structured Markdown engineering logs, weekly recaps, and exportable build history."
        actions={
          <>
            <Button size="sm" variant="secondary" onClick={generateSummary}>
              <Sparkles className="w-3.5 h-3.5" /> Generate Weekly Recap
            </Button>
            <Button size="sm" variant="outline" onClick={exportMarkdown}>
              <Download className="w-3.5 h-3.5" /> Export Markdown
            </Button>
          </>
        }
      />

      <Card className="p-5">
        <form onSubmit={createEntry} className="space-y-3">
          <Input required placeholder="Journal entry title..." value={title} onChange={(e) => setTitle(e.target.value)} />
          <Textarea
            rows={4}
            required
            placeholder="Write your engineering reflection in Markdown..."
            value={content}
            onChange={(e) => setContent(e.target.value)}
          />
          <Button type="submit" size="sm">
            <Plus className="w-4 h-4" /> Save Entry
          </Button>
        </form>
      </Card>

      {exportedMd && (
        <Card className="p-5 space-y-2 border-bw-sky/30">
          <div className="flex justify-between items-center">
            <span className="text-xs font-semibold text-bw-sky">Exported Markdown</span>
            <Button size="sm" variant="ghost" onClick={() => setExportedMd(null)}>Close</Button>
          </div>
          <pre className="text-xs bg-bw-surface p-3 rounded-lg overflow-x-auto text-bw-secondary whitespace-pre-wrap">
            {exportedMd}
          </pre>
        </Card>
      )}

      {entries.length === 0 ? (
        <EmptyState
          icon={<BookOpen className="w-5 h-5" />}
          title="No journal entries yet"
          description="Log a reflection above or convert an approved story into a journal entry."
        />
      ) : (
        <div className="space-y-4">
          {entries.map((en) => (
            <Card key={en.id} className="p-6 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-base font-semibold text-bw-text">{en.title}</h3>
                <div className="flex items-center gap-2">
                  <Badge>{en.entry_type}</Badge>
                  <span className="text-xs text-bw-muted">{formatDate(en.entry_date)}</span>
                </div>
              </div>
              <pre className="text-sm text-bw-secondary whitespace-pre-wrap font-sans leading-relaxed">
                {en.content_markdown}
              </pre>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
