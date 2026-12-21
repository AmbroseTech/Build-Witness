"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { BookOpen, Compass, Send, Wand2 } from "lucide-react";
import { useApp } from "@/components/providers/AppProvider";
import { apiFetch } from "@/lib/api";
import { Badge, Button, Card, Input, PageHeader } from "@/components/ui/primitives";

const QUICK_PROMPTS = [
  "What should I post about today based on my recent work?",
  "Summarize this week's engineering progress for an X thread.",
  "Which approved story has the strongest audience angle?",
];

export default function StrategistPage() {
  const router = useRouter();
  const { activeWorkspace } = useApp();
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<any[]>([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);

  const ensureConversation = useCallback(async () => {
    if (!activeWorkspace) return null;
    const list = await apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/strategist/conversations`);
    if (list.conversations?.length > 0) {
      const id = list.conversations[0].id;
      setConversationId(id);
      const msgs = await apiFetch<any>(
        `/api/v1/workspaces/${activeWorkspace.id}/strategist/conversations/${id}/messages`
      );
      setMessages(msgs.messages || []);
      return id;
    }
    const created = await apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/strategist/conversations`, {
      method: "POST",
      body: JSON.stringify({ title: "Build-in-Public Strategy" }),
    });
    setConversationId(created.conversation.id);
    setMessages([]);
    return created.conversation.id;
  }, [activeWorkspace]);

  useEffect(() => {
    ensureConversation().catch(() => {});
  }, [ensureConversation]);

  async function sendPrompt(text: string) {
    if (!activeWorkspace || !text.trim()) return;
    setSending(true);
    try {
      const cid = conversationId || (await ensureConversation());
      if (!cid) return;
      setMessages((prev) => [...prev, { id: `tmp-${Date.now()}`, role: "user", content: text, sources: [] }]);
      setInput("");
      const res = await apiFetch<any>(
        `/api/v1/workspaces/${activeWorkspace.id}/strategist/conversations/${cid}/messages`,
        { method: "POST", body: JSON.stringify({ content: text }) }
      );
      setMessages((prev) => [...prev, res.message]);
    } finally {
      setSending(false);
    }
  }

  async function convert(messageId: string, target: "to-draft" | "to-journal") {
    if (!activeWorkspace) return;
    await apiFetch(`/api/v1/workspaces/${activeWorkspace.id}/strategist/messages/${messageId}/${target}`, {
      method: "POST",
    });
    router.push(target === "to-draft" ? "/content" : "/journal");
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Build-in-Public Strategist"
        subtitle="Context-aware guidance grounded in your workspace's verified projects, stories, and analytics."
      />

      <div className="flex flex-wrap gap-2">
        {QUICK_PROMPTS.map((q) => (
          <Button key={q} size="sm" variant="secondary" onClick={() => sendPrompt(q)} disabled={sending}>
            <Compass className="w-3.5 h-3.5 text-bw-sky" /> {q}
          </Button>
        ))}
      </div>

      <Card className="p-6 space-y-4 min-h-[380px] flex flex-col justify-between">
        <div className="space-y-4 overflow-y-auto max-h-[480px]">
          {messages.length === 0 ? (
            <div className="text-sm text-bw-secondary text-center py-12">
              Ask your strategist what to share next, how to frame a release, or which story deserves a thread.
            </div>
          ) : (
            messages.map((m) => (
              <div
                key={m.id}
                className={`p-4 rounded-xl border space-y-2 ${
                  m.role === "user"
                    ? "bg-bw-indigo/15 border-bw-indigo/30 ml-8"
                    : "bg-bw-surface border-bw-border mr-8"
                }`}
              >
                <div className="text-[11px] uppercase tracking-wider text-bw-muted">{m.role}</div>
                <pre className="text-sm text-bw-text whitespace-pre-wrap font-sans leading-relaxed">
                  {m.content}
                </pre>
                {m.sources?.length > 0 && (
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {m.sources.map((src: any, i: number) => (
                      <Badge key={i} className="text-[11px]">
                        {src.source_type}: {src.label}
                      </Badge>
                    ))}
                  </div>
                )}
                {m.role === "assistant" && (
                  <div className="flex gap-2 pt-1">
                    <Button size="sm" variant="secondary" onClick={() => convert(m.id, "to-draft")}>
                      <Wand2 className="w-3 h-3" /> Save as Draft
                    </Button>
                    <Button size="sm" variant="ghost" onClick={() => convert(m.id, "to-journal")}>
                      <BookOpen className="w-3 h-3" /> Save to Journal
                    </Button>
                  </div>
                )}
              </div>
            ))
          )}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendPrompt(input);
          }}
          className="flex gap-2 pt-4 border-t border-bw-border"
        >
          <Input
            placeholder="Ask your strategist about your recent builds..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
          />
          <Button type="submit" disabled={sending}>
            <Send className="w-4 h-4" /> Send
          </Button>
        </form>
      </Card>
    </div>
  );
}
