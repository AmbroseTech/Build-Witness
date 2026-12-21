"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { CheckCircle2, Code2, ExternalLink, Globe, Milestone, Sparkles } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { Badge, Button, Card } from "@/components/ui/primitives";
import { formatDate, statusTone } from "@/lib/utils";

export default function PublicProjectPage() {
  const params = useParams();
  const slug = String(params?.slug || "");
  const [data, setData] = useState<any | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!slug) return;
    apiFetch<any>(`/api/v1/public/pages/${encodeURIComponent(slug)}`, { token: null })
      .then(setData)
      .catch((e) => setError(e.message || "Public project page not found."));
  }, [slug]);

  if (error) {
    return (
      <div className="min-h-screen bg-bw-bg flex items-center justify-center p-6">
        <Card className="p-8 max-w-md w-full text-center space-y-4">
          <Globe className="w-8 h-8 text-bw-muted mx-auto" />
          <h1 className="text-lg font-semibold">Public Journey Not Found</h1>
          <p className="text-sm text-bw-secondary">{error}</p>
          <Link href="/">
            <Button variant="secondary">Return to BuildWitness</Button>
          </Link>
        </Card>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="min-h-screen bg-bw-bg flex items-center justify-center text-sm text-bw-secondary">
        Loading public build journey...
      </div>
    );
  }

  const { page, project, milestones, stories } = data;

  return (
    <div className="min-h-screen bg-bw-bg bg-grid-pattern text-bw-text">
      <header className="border-b border-bw-border/70 bg-bw-bg/85 backdrop-blur-md">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 h-14 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-2 text-sm font-semibold">
            <span className="w-7 h-7 rounded-lg bg-gradient-to-br from-bw-indigo to-bw-sky flex items-center justify-center text-white text-xs font-bold">
              BW
            </span>
            BuildWitness Public Journey
          </Link>
          <Badge className={statusTone(project.status)}>{project.status.replace("_", " ")}</Badge>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-4 sm:px-6 py-12 space-y-10">
        <Card className="p-8 space-y-5 border-bw-indigo/30">
          <div className="space-y-2">
            <div className="text-xs uppercase tracking-wider text-bw-sky font-medium">
              Verified Build-in-Public Page
            </div>
            <h1 className="text-3xl sm:text-4xl font-bold tracking-tight">{page.headline}</h1>
            <p className="text-bw-secondary text-base max-w-2xl">{page.description}</p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {page.show_tech_stack &&
              (project.technologies || []).map((t: string) => (
                <Badge key={t} className="bg-bw-surface text-bw-text">
                  <Code2 className="w-3 h-3 text-bw-sky" /> {t}
                </Badge>
              ))}
            {page.show_repository_link && project.repository_url && (
              <a href={project.repository_url} target="_blank" rel="noreferrer">
                <Button size="sm" variant="secondary">
                  Repository <ExternalLink className="w-3.5 h-3.5" />
                </Button>
              </a>
            )}
          </div>
        </Card>

        {page.show_milestones && milestones?.length > 0 && (
          <section className="space-y-4">
            <h2 className="text-xl font-semibold flex items-center gap-2">
              <Milestone className="w-5 h-5 text-bw-indigo" /> Project Milestones
            </h2>
            <div className="grid sm:grid-cols-2 gap-4">
              {milestones.map((m: any) => (
                <Card key={m.id} className="p-5 space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="font-medium text-bw-text">{m.title}</h3>
                    <Badge className={statusTone(m.status)}>{m.status}</Badge>
                  </div>
                  {m.description && <p className="text-sm text-bw-secondary">{m.description}</p>}
                  <div className="text-xs text-bw-muted">
                    {m.completed_at ? `Completed ${formatDate(m.completed_at)}` : `Target ${formatDate(m.target_date)}`}
                  </div>
                </Card>
              ))}
            </div>
          </section>
        )}

        <section className="space-y-4">
          <h2 className="text-xl font-semibold flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-bw-sky" /> Approved Build Stories
          </h2>
          {stories?.length ? (
            <div className="space-y-4">
              {stories.map((s: any) => (
                <Card key={s.id} className="p-6 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-lg font-semibold text-bw-text">{s.title}</h3>
                    <Badge className="bg-emerald-500/15 text-emerald-300 border-emerald-500/30">
                      <CheckCircle2 className="w-3 h-3" /> Approved • Score {Math.round(s.total_score || 0)}
                    </Badge>
                  </div>
                  <p className="text-sm text-bw-secondary leading-relaxed">{s.summary}</p>
                  {s.lesson_learned && (
                    <div className="text-xs text-bw-text bg-bw-surface border border-bw-border rounded-lg p-3">
                      <span className="text-bw-sky font-medium">Lesson learned: </span>
                      {s.lesson_learned}
                    </div>
                  )}
                </Card>
              ))}
            </div>
          ) : (
            <Card className="p-6 text-sm text-bw-secondary">
              No public approved stories published yet.
            </Card>
          )}
        </section>
      </main>
    </div>
  );
}
