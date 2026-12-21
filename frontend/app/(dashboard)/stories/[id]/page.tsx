"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { BookOpen, CheckCircle2, ShieldCheck, Wand2 } from "lucide-react";
import { useApp } from "@/components/providers/AppProvider";
import { apiFetch } from "@/lib/api";
import { Badge, Button, Card, PageHeader } from "@/components/ui/primitives";
import { statusTone } from "@/lib/utils";

export default function StoryDetailPage() {
  const params = useParams();
  const router = useRouter();
  const storyId = String(params?.id || "");
  const { activeWorkspace } = useApp();
  const [data, setData] = useState<any | null>(null);

  const load = useCallback(async () => {
    if (!activeWorkspace || !storyId) return;
    const res = await apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/stories/${storyId}`);
    setData(res);
  }, [activeWorkspace, storyId]);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  async function approve() {
    if (!activeWorkspace) return;
    await apiFetch(`/api/v1/workspaces/${activeWorkspace.id}/stories/${storyId}/review`, {
      method: "POST",
      body: JSON.stringify({ decision: "approved" }),
    });
    await load();
  }

  async function toJournal() {
    if (!activeWorkspace) return;
    await apiFetch(`/api/v1/workspaces/${activeWorkspace.id}/stories/${storyId}/to-journal`, {
      method: "POST",
    });
    router.push("/journal");
  }

  if (!data) return <div className="text-sm text-bw-secondary">Loading story evidence...</div>;

  const { story, score, evidence } = data;

  return (
    <div className="space-y-6">
      <PageHeader
        title={story.title}
        subtitle={story.summary}
        actions={
          <>
            <Badge className={statusTone(story.status)}>{story.status}</Badge>
            {story.status !== "approved" && (
              <Button size="sm" onClick={approve}>
                <CheckCircle2 className="w-3.5 h-3.5" /> Approve Story
              </Button>
            )}
            <Button size="sm" variant="secondary" onClick={toJournal}>
              <BookOpen className="w-3.5 h-3.5" /> Convert to Journal
            </Button>
            <Link href={`/content?story_id=${story.id}`}>
              <Button size="sm">
                <Wand2 className="w-3.5 h-3.5" /> Generate Post
              </Button>
            </Link>
          </>
        }
      />

      {score && (
        <Card className="p-6 space-y-4">
          <h2 className="text-base font-semibold">Transparent Story Score ({Math.round(score.total_score)}/100)</h2>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
            {[
              ["Technical Depth", score.technical_depth],
              ["User Value", score.user_value],
              ["Milestone", score.milestone_significance],
              ["Novelty", score.novelty],
              ["Clarity", score.clarity],
              ["Storytelling", score.storytelling_potential],
            ].map(([label, val]) => (
              <div key={String(label)} className="bg-bw-surface border border-bw-border rounded-xl p-3">
                <div className="text-[11px] text-bw-muted">{label}</div>
                <div className="text-lg font-bold text-bw-text mt-1">{Math.round(Number(val || 0))}</div>
              </div>
            ))}
          </div>
          {score.explanation && <p className="text-xs text-bw-secondary">{score.explanation}</p>}
        </Card>
      )}

      <Card className="p-6 space-y-4">
        <h2 className="text-base font-semibold flex items-center gap-2">
          <ShieldCheck className="w-4 h-4 text-emerald-400" /> Verified Evidence & Fact Classification
        </h2>
        <div className="space-y-2.5">
          {(evidence || []).map((ev: any) => (
            <div key={ev.id} className="p-3.5 rounded-xl bg-bw-surface border border-bw-border space-y-1">
              <div className="flex items-center justify-between gap-2">
                <Badge className="bg-emerald-500/15 text-emerald-300 border-emerald-500/30">
                  {ev.evidence_type}
                </Badge>
                {ev.source_url && (
                  <a href={ev.source_url} target="_blank" rel="noreferrer" className="text-xs text-bw-sky hover:underline">
                    View source
                  </a>
                )}
              </div>
              <p className="text-sm text-bw-text">{ev.claim}</p>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
