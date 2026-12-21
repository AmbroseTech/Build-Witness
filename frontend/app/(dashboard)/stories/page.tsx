"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, Sparkles, XCircle } from "lucide-react";
import { useApp } from "@/components/providers/AppProvider";
import { apiFetch } from "@/lib/api";
import { Badge, Button, Card, EmptyState, PageHeader } from "@/components/ui/primitives";
import { statusTone } from "@/lib/utils";

export default function StoriesPage() {
  const { activeWorkspace } = useApp();
  const [stories, setStories] = useState<any[]>([]);
  const [running, setRunning] = useState(false);

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    const res = await apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/stories`);
    setStories(res.stories || []);
  }, [activeWorkspace]);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  async function discover() {
    if (!activeWorkspace) return;
    setRunning(true);
    try {
      await apiFetch(`/api/v1/workspaces/${activeWorkspace.id}/stories/discover`, {
        method: "POST",
        body: JSON.stringify({}),
      });
      await load();
    } finally {
      setRunning(false);
    }
  }

  async function review(storyId: string, decision: "approved" | "rejected") {
    if (!activeWorkspace) return;
    await apiFetch(`/api/v1/workspaces/${activeWorkspace.id}/stories/${storyId}/review`, {
      method: "POST",
      body: JSON.stringify({ decision }),
    });
    await load();
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Story Discovery Engine"
        subtitle="High-signal engineering stories scored with transparent evidence and human review."
        actions={
          <Button size="sm" onClick={discover} disabled={running}>
            <Sparkles className="w-3.5 h-3.5" /> {running ? "Discovering..." : "Run Story Discovery"}
          </Button>
        }
      />

      {stories.length === 0 ? (
        <EmptyState
          icon={<Sparkles className="w-5 h-5" />}
          title="No stories discovered yet"
          description="Capture GitHub or manual activities, then click Run Story Discovery."
          action={<Button size="sm" onClick={discover}>Discover Stories</Button>}
        />
      ) : (
        <div className="space-y-4">
          {stories.map((st) => (
            <Card key={st.id} className="p-5 space-y-3">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="space-y-1">
                  <Link href={`/stories/${st.id}`} className="text-base font-semibold text-bw-text hover:text-bw-sky">
                    {st.title}
                  </Link>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge className={statusTone(st.status)}>{st.status}</Badge>
                    <Badge className="bg-bw-indigo/15 text-indigo-300 border-bw-indigo/30">
                      Score {Math.round(st.total_score || 0)}/100
                    </Badge>
                    <Badge>{st.story_type}</Badge>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  {st.status !== "approved" && (
                    <Button size="sm" onClick={() => review(st.id, "approved")}>
                      <CheckCircle2 className="w-3.5 h-3.5" /> Approve
                    </Button>
                  )}
                  {st.status !== "rejected" && (
                    <Button size="sm" variant="ghost" onClick={() => review(st.id, "rejected")}>
                      <XCircle className="w-3.5 h-3.5" /> Reject
                    </Button>
                  )}
                  <Link href={`/stories/${st.id}`}>
                    <Button size="sm" variant="secondary">Inspect</Button>
                  </Link>
                </div>
              </div>
              <p className="text-sm text-bw-secondary">{st.summary}</p>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
