import { FormEvent, useEffect, useState } from 'react';
import { Plus, UserPlus } from 'lucide-react';
import { cognivizApi } from '../services/cognivizService';
import { useAuthStore } from '../stores/authStore';
import type { WorkspaceMember, WorkspaceOverview } from '../types';

export default function WorkspacePage() {
  const { activeWorkspaceId, workspaces, refreshWorkspaces, setActiveWorkspace } = useAuthStore();
  const [overview, setOverview] = useState<WorkspaceOverview | null>(null);
  const [members, setMembers] = useState<WorkspaceMember[]>([]);
  const [newWsName, setNewWsName] = useState('');
  const [newWsDesc, setNewWsDesc] = useState('');
  const [memberEmail, setMemberEmail] = useState('');
  const [memberRole, setMemberRole] = useState('analyst');
  const [msg, setMsg] = useState<string | null>(null);

  const load = () => {
    if (!activeWorkspaceId) return;
    cognivizApi.getOverview(activeWorkspaceId).then(setOverview).catch(() => {});
    cognivizApi.listMembers(activeWorkspaceId).then(setMembers).catch(() => {});
  };

  useEffect(load, [activeWorkspaceId]);

  const handleCreateWs = async (e: FormEvent) => {
    e.preventDefault();
    if (!newWsName.trim()) return;
    const ws = await cognivizApi.createWorkspace({ name: newWsName, description: newWsDesc });
    await refreshWorkspaces();
    setActiveWorkspace(ws.id);
    setNewWsName('');
    setNewWsDesc('');
    setMsg(`Created workspace "${ws.name}"`);
  };

  const handleAddMember = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeWorkspaceId || !memberEmail.trim()) return;
    try {
      await cognivizApi.addMember(activeWorkspaceId, { email: memberEmail, role_name: memberRole });
      setMemberEmail('');
      load();
      setMsg('Workspace member updated.');
    } catch (err) {
      setMsg((err as Error).message);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Workspace Management</h1>
        <p className="text-sm text-slate-400">
          Manage private analytics workspaces, role-based access, and complete audit history.
        </p>
      </div>

      {msg && (
        <div className="rounded-lg border border-accent/40 bg-accent/10 px-4 py-2 text-xs text-slate-200">
          {msg}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Workspaces List & Create */}
        <div className="rounded-xl border border-surface-700 bg-surface-900 p-5 space-y-4">
          <h2 className="text-sm font-semibold text-white">Your Workspaces</h2>
          <div className="space-y-2">
            {workspaces.map((w) => (
              <div
                key={w.id}
                onClick={() => setActiveWorkspace(w.id)}
                className={`cursor-pointer rounded-lg border p-3 transition ${
                  w.id === activeWorkspaceId
                    ? 'border-accent bg-accent/10'
                    : 'border-surface-700 bg-surface-800/60 hover:border-slate-500'
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-medium text-white">{w.name}</span>
                  {w.id === activeWorkspaceId && (
                    <span className="rounded bg-accent px-2 py-0.5 text-[10px] font-semibold text-white">
                      Active
                    </span>
                  )}
                </div>
                <p className="mt-1 text-xs text-slate-400">{w.description || w.slug}</p>
              </div>
            ))}
          </div>

          <form onSubmit={handleCreateWs} className="border-t border-surface-700 pt-4 space-y-3">
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Create New Workspace
            </div>
            <input
              type="text"
              required
              value={newWsName}
              onChange={(e) => setNewWsName(e.target.value)}
              placeholder="Workspace name (e.g. Finance Q4)"
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            />
            <input
              type="text"
              value={newWsDesc}
              onChange={(e) => setNewWsDesc(e.target.value)}
              placeholder="Optional description"
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            />
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 rounded-lg bg-accent px-3.5 py-2 text-xs font-semibold text-white"
            >
              <Plus className="h-3.5 w-3.5" /> Create Workspace
            </button>
          </form>
        </div>

        {/* Members & RBAC */}
        <div className="rounded-xl border border-surface-700 bg-surface-900 p-5 space-y-4">
          <h2 className="text-sm font-semibold text-white">Members & Roles</h2>
          <div className="space-y-2">
            {members.map((m) => (
              <div
                key={m.id}
                className="flex items-center justify-between rounded-lg border border-surface-700 bg-surface-800/50 px-3 py-2"
              >
                <div>
                  <div className="text-sm font-medium text-white">{m.user_name}</div>
                  <div className="text-xs text-slate-400">{m.user_email}</div>
                </div>
                <span className="rounded bg-surface-700 px-2.5 py-1 text-xs capitalize text-slate-200">
                  {m.role_name}
                </span>
              </div>
            ))}
          </div>

          <form onSubmit={handleAddMember} className="border-t border-surface-700 pt-4 space-y-3">
            <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Invite Registered User
            </div>
            <div className="flex gap-2">
              <input
                type="email"
                value={memberEmail}
                onChange={(e) => setMemberEmail(e.target.value)}
                placeholder="colleague@company.com"
                className="flex-1 rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
              />
              <select
                value={memberRole}
                onChange={(e) => setMemberRole(e.target.value)}
                className="rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
              >
                <option value="analyst">Analyst</option>
                <option value="viewer">Viewer</option>
                <option value="admin">Admin</option>
              </select>
            </div>
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 rounded-lg border border-accent/50 bg-accent/15 px-3.5 py-2 text-xs font-semibold text-accent"
            >
              <UserPlus className="h-3.5 w-3.5" /> Assign Member
            </button>
          </form>
        </div>
      </div>

      {/* Full Activity Log */}
      <section className="rounded-xl border border-surface-700 bg-surface-900 p-5">
        <h2 className="mb-3 text-sm font-semibold text-white">Workspace Activity History</h2>
        <div className="space-y-2">
          {(overview?.activity_history ?? []).map((item) => (
            <div
              key={item.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-surface-700/60 bg-surface-800/40 px-3.5 py-2.5 text-xs"
            >
              <div className="flex items-center gap-2.5">
                <span className="rounded bg-surface-700 px-2 py-0.5 font-mono text-[10px] text-accent">
                  {item.action_type}
                </span>
                <span className="text-slate-200">{item.description}</span>
              </div>
              <span className="text-slate-500">
                {new Date(item.created_at).toLocaleString()}
              </span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
