"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { FolderKanban, Plus, Code2 } from "lucide-react";
import { useApp } from "@/components/providers/AppProvider";
import { apiFetch } from "@/lib/api";
import { Badge, Button, Card, EmptyState, Input, PageHeader, Select, Textarea } from "@/components/ui/primitives";
import { statusTone } from "@/lib/utils";

export default function ProjectsPage() {
  const { activeWorkspace } = useApp();
  const [projects, setProjects] = useState<any[]>([]);
  const [showCreate, setShowCreate] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [status, setStatus] = useState("in_development");
  const [technologies, setTechnologies] = useState("Python, FastAPI, Next.js");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    const res = await apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/projects`);
    setProjects(res.projects || []);
  }, [activeWorkspace]);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (!activeWorkspace) return;
    setError(null);
    try {
      await apiFetch(`/api/v1/workspaces/${activeWorkspace.id}/projects`, {
        method: "POST",
        body: JSON.stringify({
          name,
          description,
          status,
          technologies: technologies.split(",").map((t) => t.trim()).filter(Boolean),
        }),
      });
      setName("");
      setDescription("");
      setShowCreate(false);
      await load();
    } catch (err: any) {
      setError(err.message);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Projects"
        subtitle="Manage your software products, statuses, milestones, and public build pages."
        actions={
          <Button size="sm" onClick={() => setShowCreate((v) => !v)}>
            <Plus className="w-4 h-4" /> New Project
          </Button>
        }
      />

      {showCreate && (
        <Card className="p-6">
          <form onSubmit={handleCreate} className="space-y-4">
            <h2 className="text-base font-semibold">Create Project</h2>
            {error && <p className="text-xs text-rose-400">{error}</p>}
            <div className="grid sm:grid-cols-2 gap-4">
              <Input required placeholder="Project name (e.g. PulseAPI)" value={name} onChange={(e) => setName(e.target.value)} />
              <Select value={status} onChange={(e) => setStatus(e.target.value)}>
                <option value="idea">Idea</option>
                <option value="planning">Planning</option>
                <option value="in_development">In Development</option>
                <option value="testing">Testing</option>
                <option value="launched">Launched</option>
                <option value="maintenance">Maintenance</option>
              </Select>
            </div>
            <Textarea rows={2} placeholder="Short project description" value={description} onChange={(e) => setDescription(e.target.value)} />
            <Input placeholder="Technologies (comma separated)" value={technologies} onChange={(e) => setTechnologies(e.target.value)} />
            <div className="flex gap-2">
              <Button type="submit" size="sm">Create Project</Button>
              <Button type="button" size="sm" variant="ghost" onClick={() => setShowCreate(false)}>Cancel</Button>
            </div>
          </form>
        </Card>
      )}

      {projects.length === 0 ? (
        <EmptyState
          icon={<FolderKanban className="w-5 h-5" />}
          title="No projects yet"
          description="Create your first software project to track GitHub activity, milestones, and build stories."
          action={<Button size="sm" onClick={() => setShowCreate(true)}>Create Project</Button>}
        />
      ) : (
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-5">
          {projects.map((p) => (
            <Link key={p.id} href={`/projects/${p.id}`}>
              <Card className="p-5 h-full flex flex-col justify-between space-y-4 hover:border-bw-indigo/50 transition-colors">
                <div className="space-y-2">
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="font-semibold text-bw-text">{p.name}</h3>
                    <Badge className={statusTone(p.status)}>{p.status.replace("_", " ")}</Badge>
                  </div>
                  <p className="text-sm text-bw-secondary line-clamp-2">{p.description || "No description yet."}</p>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {(p.technologies || []).slice(0, 4).map((t: string) => (
                    <Badge key={t} className="text-[11px]">
                      <Code2 className="w-3 h-3 text-bw-sky" /> {t}
                    </Badge>
                  ))}
                </div>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
