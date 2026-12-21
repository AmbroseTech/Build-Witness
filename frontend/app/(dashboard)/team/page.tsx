"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Shield, UserPlus, Users } from "lucide-react";
import { useApp } from "@/components/providers/AppProvider";
import { apiFetch } from "@/lib/api";
import { Badge, Button, Card, Input, PageHeader, Select } from "@/components/ui/primitives";
import { formatDateTime } from "@/lib/utils";

export default function TeamPage() {
  const { activeWorkspace } = useApp();
  const [members, setMembers] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("editor");
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(async () => {
    if (!activeWorkspace) return;
    const [mRes, aRes] = await Promise.all([
      apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/members`),
      apiFetch<any>(`/api/v1/workspaces/${activeWorkspace.id}/audit-logs`),
    ]);
    setMembers(mRes.members || []);
    setAuditLogs(aRes.logs || []);
  }, [activeWorkspace]);

  useEffect(() => {
    load().catch(() => {});
  }, [load]);

  async function invite(e: React.FormEvent) {
    e.preventDefault();
    if (!activeWorkspace || !email.trim()) return;
    setNotice(null);
    try {
      await apiFetch(`/api/v1/workspaces/${activeWorkspace.id}/invitations`, {
        method: "POST",
        body: JSON.stringify({ email, role }),
      });
      setEmail("");
      setNotice(`Invitation sent to ${email} as ${role}.`);
      await load();
    } catch (err: any) {
      setNotice(err.message);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Team & Access Control"
        subtitle="Workspace role-based access control (owner, admin, editor, contributor, viewer) and audit logs."
      />

      {notice && (
        <div className="rounded-xl bg-bw-indigo/15 border border-bw-indigo/30 px-4 py-2.5 text-xs text-indigo-200">
          {notice}
        </div>
      )}

      <Card className="p-5">
        <form onSubmit={invite} className="grid sm:grid-cols-3 gap-3 items-end">
          <Input required type="email" placeholder="teammate@company.com" value={email} onChange={(e) => setEmail(e.target.value)} />
          <Select value={role} onChange={(e) => setRole(e.target.value)}>
            <option value="admin">Admin</option>
            <option value="editor">Editor</option>
            <option value="contributor">Contributor</option>
            <option value="viewer">Viewer</option>
          </Select>
          <Button type="submit" size="sm">
            <UserPlus className="w-4 h-4" /> Invite Member
          </Button>
        </form>
      </Card>

      <div className="grid lg:grid-cols-2 gap-6">
        <Card className="p-5 space-y-3">
          <h2 className="text-base font-semibold flex items-center gap-2">
            <Users className="w-4 h-4 text-bw-indigo" /> Members ({members.length})
          </h2>
          {members.map((m) => (
            <div key={m.user_id} className="p-3 rounded-xl bg-bw-surface border border-bw-border flex items-center justify-between">
              <div>
                <div className="text-sm font-medium">{m.name}</div>
                <div className="text-xs text-bw-muted">{m.email}</div>
              </div>
              <Badge className="bg-bw-indigo/15 text-indigo-300 border-bw-indigo/30">{m.role}</Badge>
            </div>
          ))}
        </Card>

        <Card className="p-5 space-y-3">
          <h2 className="text-base font-semibold flex items-center gap-2">
            <Shield className="w-4 h-4 text-bw-sky" /> Workspace Audit Log
          </h2>
          <div className="space-y-2 max-h-80 overflow-y-auto">
            {auditLogs.map((l) => (
              <div key={l.id} className="p-2.5 rounded-lg bg-bw-surface border border-bw-border text-xs flex justify-between gap-2">
                <span className="text-bw-text font-mono">{l.action}</span>
                <span className="text-bw-muted">{formatDateTime(l.created_at)}</span>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
