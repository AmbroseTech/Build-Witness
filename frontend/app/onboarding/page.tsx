"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { Sparkles, CheckCircle2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useApp } from "@/components/providers/AppProvider";
import { Button, Card, Input, Select } from "@/components/ui/primitives";

export default function OnboardingPage() {
  const router = useRouter();
  const { refreshMe, seedDemoWorkspace } = useApp();
  const [role, setRole] = useState("Indie Founder & Full-Stack Engineer");
  const [goals, setGoals] = useState("Share weekly engineering milestones,Grow authentic developer audience");
  const [platforms, setPlatforms] = useState("x_post,linkedin_post,devto_article");
  const [tone, setTone] = useState("authentic_builder");
  const [saving, setSaving] = useState(false);

  async function handleComplete(withDemo: boolean) {
    setSaving(true);
    try {
      await apiFetch("/api/v1/auth/onboarding", {
        method: "POST",
        body: JSON.stringify({
          role,
          goals: goals.split(",").map((s) => s.trim()).filter(Boolean),
          preferred_platforms: platforms.split(",").map((s) => s.trim()).filter(Boolean),
          tone_preference: tone,
        }),
      });
      if (withDemo) {
        await seedDemoWorkspace(false);
      } else {
        await refreshMe();
      }
      router.push("/overview");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="min-h-screen bg-bw-bg bg-grid-pattern flex items-center justify-center p-4">
      <Card className="w-full max-w-xl p-8 space-y-6">
        <div className="space-y-2">
          <div className="inline-flex items-center gap-1.5 text-xs text-bw-indigo font-medium">
            <Sparkles className="w-4 h-4" /> Workspace Setup
          </div>
          <h1 className="text-2xl font-semibold">Personalize your BuildWitness voice</h1>
          <p className="text-sm text-bw-secondary">
            These preferences tune story discovery and content generation. You can update them anytime.
          </p>
        </div>

        <div className="space-y-4">
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-bw-secondary">Your Builder Role</label>
            <Input value={role} onChange={(e) => setRole(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-bw-secondary">Goals (comma separated)</label>
            <Input value={goals} onChange={(e) => setGoals(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-bw-secondary">Preferred Platforms</label>
            <Input value={platforms} onChange={(e) => setPlatforms(e.target.value)} />
          </div>
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-bw-secondary">Default Tone</label>
            <Select value={tone} onChange={(e) => setTone(e.target.value)}>
              <option value="authentic_builder">Authentic Builder (Direct & Grounded)</option>
              <option value="technical_educator">Technical Educator (Deep Dives)</option>
              <option value="founder_candid">Candid Founder (Lessons & Trade-offs)</option>
            </Select>
          </div>
        </div>

        <div className="flex flex-col sm:flex-row gap-3 pt-2">
          <Button className="flex-1" disabled={saving} onClick={() => handleComplete(true)}>
            <CheckCircle2 className="w-4 h-4" />
            {saving ? "Setting up..." : "Finish & Launch Demo Workspace"}
          </Button>
          <Button
            variant="secondary"
            className="flex-1"
            disabled={saving}
            onClick={() => handleComplete(false)}
          >
            Start with Empty Workspace
          </Button>
        </div>
      </Card>
    </div>
  );
}
