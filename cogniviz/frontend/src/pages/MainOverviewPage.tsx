import { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Bot,
  Database,
  FileSpreadsheet,
  LayoutDashboard,
  Sparkles,
  Upload,
  Wand2,
} from 'lucide-react';
import { cognivizApi } from '../services/cognivizService';
import { useAuthStore } from '../stores/authStore';
import type { WorkspaceOverview } from '../types';

export default function MainOverviewPage() {
  const activeWorkspaceId = useAuthStore((s) => s.activeWorkspaceId);
  const [overview, setOverview] = useState<WorkspaceOverview | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    setLoading(true);
    cognivizApi
      .getOverview(activeWorkspaceId ?? undefined)
      .then((data) => {
        setOverview(data);
        setError(null);
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  }, [activeWorkspaceId]);

  if (loading) {
    return <div className="p-8 text-sm text-slate-400">Loading workspace overview...</div>;
  }
  if (error || !overview) {
    return (
      <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-6 text-sm text-rose-300">
        {error ?? 'Failed to load workspace overview'}
      </div>
    );
  }

  const statCards = [
    { label: 'Datasets', value: overview.stats.datasets, icon: Database, to: '/datasets' },
    { label: 'Dashboards', value: overview.stats.dashboards, icon: LayoutDashboard, to: '/dashboards' },
    { label: 'Reports', value: overview.stats.reports, icon: FileSpreadsheet, to: '/reports' },
    { label: 'Data Sources', value: overview.stats.data_sources, icon: Activity, to: '/data-sources' },
  ];

  const quickActions = [
    { label: 'Upload CSV / Excel', desc: 'Ingest & profile new data', icon: Upload, to: '/datasets' },
    { label: 'Auto-Generate Dashboard', desc: 'AI KPIs & charts in 1 click', icon: Sparkles, to: '/dashboards' },
    { label: 'Ask AI Analyst', desc: 'Natural language analytics', icon: Bot, to: '/ai-chat' },
    { label: 'Prepare Data', desc: 'Clean, normalize & transform', icon: Wand2, to: '/prepare' },
    { label: 'Build Chart', desc: '11 visualization types', icon: BarChart3, to: '/visualize' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-white">{overview.workspace.name}</h1>
          <p className="mt-0.5 text-sm text-slate-400">
            {overview.workspace.description || 'Enterprise Business Intelligence Command Center'}
          </p>
        </div>
        <Link
          to="/create"
          className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:opacity-90"
        >
          Open Create Hub
        </Link>
      </div>

      {/* KPI Metrics */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {statCards.map((s) => {
          const Icon = s.icon;
          return (
            <Link
              key={s.label}
              to={s.to}
              className="rounded-xl border border-surface-700 bg-surface-900 p-5 transition hover:border-accent/50"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
                  {s.label}
                </span>
                <Icon className="h-4 w-4 text-accent" />
              </div>
              <div className="mt-3 text-3xl font-bold text-white">{s.value}</div>
            </Link>
          );
        })}
      </div>

      {/* Quick Actions */}
      <section className="rounded-xl border border-surface-700 bg-surface-900 p-5">
        <h2 className="mb-3 text-sm font-semibold text-white">Quick Actions</h2>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {quickActions.map((qa) => {
            const Icon = qa.icon;
            return (
              <button
                key={qa.label}
                onClick={() => navigate(qa.to)}
                className="flex flex-col items-start rounded-lg border border-surface-700 bg-surface-800/70 p-3.5 text-left transition hover:border-accent/60 hover:bg-surface-800"
              >
                <Icon className="mb-2 h-5 w-5 text-accent" />
                <div className="text-sm font-medium text-white">{qa.label}</div>
                <div className="mt-0.5 text-xs text-slate-400">{qa.desc}</div>
              </button>
            );
          })}
        </div>
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Recent Datasets */}
        <section className="rounded-xl border border-surface-700 bg-surface-900 p-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Recent Datasets</h2>
            <Link to="/datasets" className="text-xs text-accent hover:underline">
              View all
            </Link>
          </div>
          {overview.recent_datasets.length === 0 ? (
            <p className="text-xs text-slate-500">No datasets yet. Upload a CSV or Excel file.</p>
          ) : (
            <ul className="space-y-2.5">
              {overview.recent_datasets.map((ds) => (
                <li
                  key={ds.id}
                  onClick={() => navigate(`/datasets/${ds.id}`)}
                  className="cursor-pointer rounded-lg border border-surface-700/70 bg-surface-800/50 p-3 hover:border-accent/50"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium text-white">{ds.name}</span>
                    <span className="rounded bg-surface-700 px-2 py-0.5 text-[10px] uppercase text-slate-300">
                      {ds.source_format}
                    </span>
                  </div>
                  <div className="mt-1 text-xs text-slate-400">
                    {ds.row_count.toLocaleString()} rows • {ds.column_count} cols
                    {ds.quality_score != null ? ` • Quality ${ds.quality_score}%` : ''}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* Recent Dashboards */}
        <section className="rounded-xl border border-surface-700 bg-surface-900 p-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Recent Dashboards</h2>
            <Link to="/dashboards" className="text-xs text-accent hover:underline">
              View all
            </Link>
          </div>
          {overview.recent_dashboards.length === 0 ? (
            <p className="text-xs text-slate-500">No dashboards saved yet.</p>
          ) : (
            <ul className="space-y-2.5">
              {overview.recent_dashboards.map((db) => (
                <li
                  key={db.id}
                  onClick={() => navigate(`/dashboards/${db.id}`)}
                  className="cursor-pointer rounded-lg border border-surface-700/70 bg-surface-800/50 p-3 hover:border-accent/50"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium text-white">{db.title}</span>
                    {db.is_auto_generated && (
                      <span className="rounded bg-accent/20 px-2 py-0.5 text-[10px] text-accent">
                        AI Auto
                      </span>
                    )}
                  </div>
                  <div className="mt-1 text-xs text-slate-400">
                    {db.widget_count} widgets
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* Data Sources & Activity */}
        <section className="rounded-xl border border-surface-700 bg-surface-900 p-5">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Activity & Connectors</h2>
            <Link to="/workspace" className="text-xs text-accent hover:underline">
              History
            </Link>
          </div>
          {overview.activity_history.length === 0 ? (
            <p className="text-xs text-slate-500">No activity recorded yet.</p>
          ) : (
            <ul className="space-y-2">
              {overview.activity_history.slice(0, 6).map((act) => (
                <li key={act.id} className="border-l-2 border-accent/40 pl-3 py-0.5">
                  <div className="text-xs text-slate-200">{act.description}</div>
                  <div className="text-[10px] text-slate-500">
                    {new Date(act.created_at).toLocaleString()}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
