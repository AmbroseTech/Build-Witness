"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertCircle, Lock, Mail, User } from "lucide-react";
import { apiFetch, setStoredToken } from "@/lib/api";
import { useApp } from "@/components/providers/AppProvider";
import { Button, Card, Input } from "@/components/ui/primitives";

export default function RegisterPage() {
  const router = useRouter();
  const { refreshMe } = useApp();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await apiFetch<{ session_token: string }>("/api/v1/auth/register", {
        method: "POST",
        body: JSON.stringify({ name, email, password }),
      });
      setStoredToken(res.session_token);
      await refreshMe();
      router.push("/onboarding");
    } catch (err: any) {
      setError(err.message || "Registration failed");
    } finally {
      setLoading(false);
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
          <h1 className="text-2xl font-semibold">Create your workspace</h1>
          <p className="text-sm text-bw-secondary">
            Start turning real commits and releases into authentic stories.
          </p>
        </div>

        {error && (
          <div className="flex items-start gap-2 rounded-lg bg-rose-500/10 border border-rose-500/30 p-3 text-xs text-rose-300">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-bw-secondary flex items-center gap-1.5">
              <User className="w-3.5 h-3.5" /> Full Name
            </label>
            <Input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Ambrose Builder"
            />
          </div>
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-bw-secondary flex items-center gap-1.5">
              <Mail className="w-3.5 h-3.5" /> Email
            </label>
            <Input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="ambrose@buildwitness.dev"
            />
          </div>
          <div className="space-y-1.5">
            <label className="text-xs font-medium text-bw-secondary flex items-center gap-1.5">
              <Lock className="w-3.5 h-3.5" /> Password (min 8 chars)
            </label>
            <Input
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••••••"
            />
          </div>
          <Button type="submit" className="w-full" disabled={loading}>
            {loading ? "Creating workspace..." : "Create Free Account"}
          </Button>
        </form>

        <p className="text-center text-xs text-bw-secondary">
          Already have an account?{" "}
          <Link href="/sign-in" className="text-bw-sky hover:underline">
            Sign in
          </Link>
        </p>
      </Card>
    </div>
  );
}
