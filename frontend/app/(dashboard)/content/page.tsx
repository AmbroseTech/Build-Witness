"use client";

import React, { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Copy, History, ShieldAlert, Sparkles, Wand2 } from "lucide-react";
import { useApp } from "@/components/providers/AppProvider";
import { apiFetch } from "@/lib/api";
import { Badge, Button, Card, Input, PageHeader, Select, Textarea } from "@/components/ui/primitives";
import { statusTone } from "@/lib/utils";

const PLATFORMS = [
  { id: "x_post", label: "X / Twitter Post" },
  { id: "x_thread", label: "X / Twitter Thread" },
  { id: "linkedin_post", label: "LinkedIn Post" },
  { id: "reddit_post", label: "Reddit Post" },
  { id: "devto_article", label: "Dev.to Article" },
  { id: "changelog", label: "Changelog" },
  { id: "newsletter", label: "Newsletter" },
  { id: "blog_post", label: "Technical Blog Post" },
];

export default function ContentStudioPage() {
  const { activeWorkspace } = useApp();
  const [stories, setStories] = useState<any[]>([]);
  const [drafts, setDrafts] = useState<any[]>([]);
  const [selectedDraft, setSelectedDraft] = useState<any | null>(null);
  const [versions, setVersions] = useState<any[]>([]);
  const [storyId, setStoryId] = useState("");
  const [platform, setPlatform] = useState("x_post");
  const [mode, setMode] = useState("build_update");
  const [generating, setGenerating] = useState(false);
  const [editBody, setEditBody] = useState("");
  const [copied, setCopied] = useState(false);

  // Voice sample
  const [sampleTitle, setSampleTitle] = useState("");
  const [sampleBody, setSampleBody] = useState("");
  const [voiceProfile, setVoiceProfile] = useState<any | null>(null);

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    const [stRes, drRes, vpRes] = await Promise.all([
      apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/stories`),
      apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/drafts`),
      apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/voice-profiles`),
    ]);
    setStories(stRes.stories || []);
    setDrafts(drRes.drafts || []);
    setVoiceProfile(vpRes.profiles?.[0] || null);
    if (!storyId && stRes.stories?.[0]) setStoryId(stRes.stories[0].id);
    if (!selectedDraft && drRes.drafts?.[0]) {
      setSelectedDraft(drRes.drafts[0]);
      setEditBody(drRes.drafts[0].body);
    }
  }, [activeWorkspace, storyId, selectedDraft]);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  useEffect(() => {
    if (!activeWorkspace || !selectedDraft) return;
    apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/drafts/${selectedDraft.id}/versions`)
      .then((res) => setVersions(res.versions || []))
      .catch(() => {});
  }, [activeWorkspace, selectedDraft]);

  async function generate() {
    if (!activeWorkspace) return;
    setGenerating(true);
    try {
      const res = await apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/drafts/generate`, {
        method: "POST",
        body: JSON.stringify({
          story_id: storyId || null,
          platform,
          mode,
          voice_profile_id: voiceProfile?.id || null,
        }),
      });
      setSelectedDraft(res.draft);
      setEditBody(res.draft.body);
      await load();
    } finally {
      setGenerating(false);
    }
  }

  async function saveEdit() {
    if (!activeWorkspace || !selectedDraft) return;
    const res = await apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/drafts/${selectedDraft.id}`, {
      method: "PATCH",
      body: JSON.stringify({ body: editBody, change_summary: "Manual editor revision" }),
    });
    setSelectedDraft(res.draft);
    await load();
  }

  async function transform(action: string) {
    if (!activeWorkspace || !selectedDraft) return;
    const res = await apiFetch<any>(
      `/api/v1/workspaces/${activeWorkspace.id}/drafts/${selectedDraft.id}/transform`,
      { method: "POST", body: JSON.stringify({ action }) }
    );
    setSelectedDraft(res.draft);
    setEditBody(res.draft.body);
    await load();
  }

  async function addWritingSample(e: React.FormEvent) {
    e.preventDefault();
    if (!activeWorkspace || !sampleBody.trim()) return;
    const res = await apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/writing-samples`, {
      method: "POST",
      body: JSON.stringify({ title: sampleTitle || "My Sample Post", platform: "x_post", content: sampleBody }),
    });
    setVoiceProfile(res.voice_profile);
    setSampleTitle("");
    setSampleBody("");
  }

  const wordCount = editBody.trim() ? editBody.trim().split(/\s+/).length : 0;

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Content Studio & Voice Engine"
        subtitle="Generate authentic platform-tailored posts grounded in verified build stories and your personal voice."
      />

      {/* Generator Bar */}
      <Card className="p-5 grid sm:grid-cols-4 gap-3 items-end">
        <div className="space-y-1">
          <label className="text-[11px] text-bw-muted uppercase">Source Story</label>
          <Select value={storyId} onChange={(e) => setStoryId(e.target.value)}>
            <option value="">General workspace update</option>
            {stories.map((s) => (
              <option key={s.id} value={s.id}>
                {s.title}
              </option>
            ))}
          </Select>
        </div>
        <div className="space-y-1">
          <label className="text-[11px] text-bw-muted uppercase">Platform Format</label>
          <Select value={platform} onChange={(e) => setPlatform(e.target.value)}>
            {PLATFORMS.map((p) => (
              <option key={p.id} value={p.id}>{p.label}</option>
            ))}
          </Select>
        </div>
        <div className="space-y-1">
          <label className="text-[11px] text-bw-muted uppercase">Angle / Mode</label>
          <Select value={mode} onChange={(e) => setMode(e.target.value)}>
            <option value="build_update">Build Update</option>
            <option value="lesson_learned">Lesson Learned</option>
            <option value="technical_deep_dive">Technical Deep Dive</option>
            <option value="launch_announcement">Launch Announcement</option>
          </Select>
        </div>
        <Button onClick={generate} disabled={generating}>
          <Wand2 className="w-4 h-4" /> {generating ? "Generating..." : "Generate Draft"}
        </Button>
      </Card>

      <div className="grid lg:grid-cols-3 gap-6">
        {/* Draft list */}
        <Card className="p-4 space-y-3 max-h-[600px] overflow-y-auto">
          <h2 className="text-sm font-semibold">Drafts ({drafts.length})</h2>
          {drafts.map((d) => (
            <button
              key={d.id}
              onClick={() => {
                setSelectedDraft(d);
                setEditBody(d.body);
              }}
              className={`w-full text-left p-3 rounded-xl border transition-colors ${
                selectedDraft?.id === d.id
                  ? "bg-bw-indigo/15 border-bw-indigo/40"
                  : "bg-bw-surface border-bw-border hover:border-bw-indigo/30"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-medium text-bw-text truncate">{d.title}</span>
                <Badge className={statusTone(d.status)}>{d.platform}</Badge>
              </div>
              <div className="text-[11px] text-bw-muted mt-1">
                Authenticity {d.authenticity_score}/100 • {d.character_count} chars
              </div>
            </button>
          ))}
        </Card>

        {/* Editor */}
        <Card className="p-5 lg:col-span-2 space-y-4">
          {selectedDraft ? (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-semibold">{selectedDraft.title}</h2>
                  <div className="text-xs text-bw-muted">
                    {editBody.length} chars • {wordCount} words • Provider: {selectedDraft.ai_provider_used}
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <Badge className="bg-emerald-500/15 text-emerald-300 border-emerald-500/30">
                    <CheckCircle2 className="w-3 h-3" /> Authenticity {selectedDraft.authenticity_score}/100
                  </Badge>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => {
                      navigator.clipboard?.writeText(editBody);
                      setCopied(true);
                      setTimeout(() => setCopied(false), 1500);
                    }}
                  >
                    <Copy className="w-3.5 h-3.5" /> {copied ? "Copied" : "Copy"}
                  </Button>
                </div>
              </div>

              <Textarea rows={11} value={editBody} onChange={(e) => setEditBody(e.target.value)} />

              <div className="flex flex-wrap items-center gap-2">
                <Button size="sm" onClick={saveEdit}>Save New Version</Button>
                {["better_hook", "shorten", "expand", "clearer", "more_technical", "simpler"].map((act) => (
                  <Button key={act} size="sm" variant="secondary" onClick={() => transform(act)}>
                    <Sparkles className="w-3 h-3" /> {act.replace("_", " ")}
                  </Button>
                ))}
              </div>

              {selectedDraft.authenticity_warnings?.length > 0 && (
                <div className="rounded-xl bg-amber-500/10 border border-amber-500/30 p-3 space-y-1">
                  <div className="text-xs font-medium text-amber-300 flex items-center gap-1.5">
                    <ShieldAlert className="w-3.5 h-3.5" /> Authenticity Warnings
                  </div>
                  {selectedDraft.authenticity_warnings.map((w: string) => (
                    <div key={w} className="text-xs text-amber-200/90">• {w}</div>
                  ))}
                </div>
              )}

              <div className="pt-2 border-t border-bw-border space-y-2">
                <div className="text-xs font-medium text-bw-secondary flex items-center gap-1.5">
                  <History className="w-3.5 h-3.5" /> Version History ({versions.length})
                </div>
                <div className="flex flex-wrap gap-2">
                  {versions.map((v) => (
                    <button
                      key={v.id}
                      onClick={() => setEditBody(v.body)}
                      className="text-xs px-2.5 py-1 rounded-lg bg-bw-surface border border-bw-border hover:border-bw-indigo/40"
                    >
                      v{v.version_number}: {v.change_summary}
                    </button>
                  ))}
                </div>
              </div>
            </>
          ) : (
            <p className="text-sm text-bw-secondary">Select a draft or generate a new one above.</p>
          )}
        </Card>
      </div>

      {/* Personal Voice Engine */}
      <Card className="p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold">Personal Voice Profile</h2>
            <p className="text-xs text-bw-secondary">
              Add your own writing samples so BuildWitness adapts cadence, structure, and phrasing to sound like you.
            </p>
          </div>
          {voiceProfile && (
            <Badge className="bg-bw-indigo/15 text-indigo-300 border-bw-indigo/30">
              {voiceProfile.name} • {voiceProfile.tone} • avg {Math.round(voiceProfile.avg_sentence_length || 0)} words/sentence
            </Badge>
          )}
        </div>
        <form onSubmit={addWritingSample} className="space-y-3">
          <Input placeholder="Sample title (e.g. Launch Thread)" value={sampleTitle} onChange={(e) => setSampleTitle(e.target.value)} />
          <Textarea
            rows={3}
            placeholder="Paste an authentic post or article excerpt you wrote..."
            value={sampleBody}
            onChange={(e) => setSampleBody(e.target.value)}
          />
          <Button type="submit" size="sm" variant="secondary">Analyze & Update Voice Profile</Button>
        </form>
      </Card>
    </div>
  );
}
