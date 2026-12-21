"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { apiFetch, setStoredToken } from "@/lib/api";
import { useApp } from "@/components/providers/AppProvider";
import { Card } from "@/components/ui/primitives";

function CallbackInner() {
  const params = useSearchParams();
  const router = useRouter();
  const { refreshMe } = useApp();
  const [status, setStatus] = useState("Completing Google sign-in...");

  useEffect(() => {
    const code = params.get("code");
    const state = params.get("state");
    if (!code || !state) {
      setStatus("Missing OAuth callback parameters.");
      return;
    }
    apiFetch<{ session_token: string; user: { onboarding_completed: boolean } }>(
      `/api/v1/auth/google/callback?code=${encodeURIComponent(code)}&state=${encodeURIComponent(state)}`
    )
      .then(async (res) => {
        setStoredToken(res.session_token);
        await refreshMe();
        router.push(res.user.onboarding_completed ? "/overview" : "/onboarding");
      })
      .catch((err) => setStatus(err.message || "Google sign-in failed."));
  }, [params, router, refreshMe]);

  return (
    <div className="min-h-screen bg-bw-bg flex items-center justify-center p-6">
      <Card className="p-8 max-w-md w-full text-center space-y-3">
        <div className="text-sm font-medium text-bw-text">{status}</div>
      </Card>
    </div>
  );
}

export default function AuthCallbackPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-bw-bg" />}>
      <CallbackInner />
    </Suspense>
  );
}
