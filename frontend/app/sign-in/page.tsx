"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertCircle, FlaskConical, Lock, Mail } from "lucide-react";
import { apiFetch, setStoredToken } from "@/lib/api";
import { useApp } from "@/components/providers/AppProvider";
import { Button, Card, Input } from "@/components/ui/primitives";

export default function SignInPage() {
  const router = useRouter();
  const { refreshMe, authProviders } = useApp();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await apiFetch<{ session_token: string; user: { onboarding_completed: boolean } }>(
        "/api/v1/auth/login",
        {
          method: "POST",
          body: JSON.stringify({ email, password }),
        }
      );
      setStoredToken(res.session_token);
      await refreshMe();
      router.push(res.user.onboarding_completed ? "/overview" : "/onboarding");
    } catch (err: any) {
      setError(err.message || "Sign-in failed");
    } finally {
      setLoading(false);
    }
  }

  async function handleGoogleLogin() {
    setError(null);
    try {
      const res = await apiFetch<{ configured: boolean; authorization_url?: string; message?: string }>(
        "/api/v1/auth/google/authorize"
      );
      if (res.configured && res.authorization_url) {
        window.location.href = res.authorization_url;
      } else {
        setError(res.message || "Google OAuth is not configured on this server.");
      }
    } catch (err: any) {
      setError(err.message || "Google sign-in unavailable.");
    }
  }

  return (
    <div className="min-h-screen bg-bw-bg bg-grid-pattern flex items-center justify-center p-4">
      <Card className="w-full max-w-md p-8 space-y-6">
        <div className="text-center space-y-2">
          <Link href="/" className="inline-flex items-center gap-2 font-semibold text-bw-text">
            <span className="w-8 h-8 rounded-lg bg-gradient-to-br from-bw-indigo to-bw-sky flex items-center justify-center text-white text-sm font-bold">
              BW
            </span>
            BuildWitness
          </Link>
          <h1 className="text-2xl font-semibold">Welcome back</h1>
          <p className="text-sm text-bw-secondary">Sign in to your build-in-public workspace.</p>
        </div>

        {error && (
          <div className="flex items-start gap-2 rounded-lg bg-rose-500/10 border border-rose-500/30 p-3 text-xs text-rose-300">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        <Button
          type="button"
          variant="secondary"
          className="w-full"
          onClick={handleGoogleLogin}
          disabled={!authProviders.google_oauth_configured}
        >
          Continue with Google
          {!authProviders.google_oauth_configured && (
            <span className="text-[11px] text-bw-muted">(Configure OAuth env)</span>
          )}
        </Button>

        <div className="relative text-center">
          <div className="border-t border-bw-border" />
          <span className="bg-bw-card px-3 text-xs text-bw-muted relative -top-2.5">
            or with email
          </span>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-bw-secondary flex items-center gap-1.5">
              <Mail className="w-3.5 h-3.5" /> Email
            </label>
            <Input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="founder@buildwitness.dev"
            />
          </div>
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-bw-secondary flex items-center gap-1.5">
              <Lock className="w-3.5 h-3.5" /> Password
            </label>
            <Input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••••••"
            />
          </div>
          <Button type="submit" className="w-full" disabled={loading}>
            {loading ? "Signing in..." : "Sign In"}
          </Button>
        </form>

        <Button
          type="button"
          variant="outline"
          className="w-full border-amber-500/30 text-amber-300 hover:bg-amber-500/10"
          disabled={loading}
          onClick={async () => {
            setError(null);
            setLoading(true);
            try {
              const res = await apiFetch<{ session_token: string }>("/api/v1/auth/login", {
                method: "POST",
                body: JSON.stringify({ email: "demo@buildwitness.dev", password: "DemoPass1234!" }),
              });
              setStoredToken(res.session_token);
              await refreshMe();
              router.push("/overview");
            } catch (err: any) {
              setError(err.message || "Demo account is not seeded on this server.");
            } finally {
              setLoading(false);
            }
          }}
        >
          <FlaskConical className="w-4 h-4" /> Explore Live Demo Workspace
        </Button>

        <p className="text-center text-xs text-bw-secondary">
          Don&apos;t have an account?{" "}
          <Link href="/register" className="text-bw-sky hover:underline">
            Create one free
          </Link>
        </p>
      </Card>
    </div>
  );
}
