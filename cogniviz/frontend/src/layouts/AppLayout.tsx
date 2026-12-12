import { useEffect, useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Bot,
  ChevronDown,
  Cpu,
  Database,
  FileSpreadsheet,
  FolderKanban,
  LayoutDashboard,
  LayoutGrid,
  LogOut,
  Menu,
  PlusSquare,
  Settings,
  Sparkles,
  User,
  Wand2,
  X,
} from 'lucide-react';
import { useAuthStore } from '../stores/authStore';

const NAV_SECTIONS = [
  {
    label: 'Workspace',
    items: [
      { to: '/', label: 'Overview', icon: LayoutGrid },
      { to: '/workspace', label: 'Workspace', icon: FolderKanban },
      { to: '/create', label: 'Create Hub', icon: PlusSquare },
    ],
  },
  {
    label: 'Data Engineering',
    items: [
      { to: '/data-sources', label: 'Data Sources', icon: Database },
      { to: '/datasets', label: 'Dataset Explorer', icon: Activity },
      { to: '/prepare', label: 'Data Prep Studio', icon: Wand2 },
    ],
  },
  {
    label: 'Intelligence & BI',
    items: [
      { to: '/visualize', label: 'Visualization Studio', icon: BarChart3 },
      { to: '/dashboards', label: 'Dashboards', icon: LayoutDashboard },
      { to: '/ai-chat', label: 'AI Analytics Chat', icon: Bot },
      { to: '/insights', label: 'AI Insights', icon: Sparkles },
      { to: '/predict', label: 'Predictive ML', icon: Cpu },
      { to: '/reports', label: 'Report Center', icon: FileSpreadsheet },
    ],
  },
  {
    label: 'Account',
    items: [
      { to: '/profile', label: 'Profile', icon: User },
      { to: '/settings', label: 'Settings', icon: Settings },
    ],
  },
];

export function AppLayout() {
  const { user, workspaces, activeWorkspaceId, setActiveWorkspace, preferences, logout } =
    useAuthStore();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    if (preferences?.accent_color) {
      document.documentElement.style.setProperty('--cogniviz-accent', preferences.accent_color);
    }
  }, [preferences?.accent_color]);

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  return (
    <div className="flex min-h-screen bg-surface-950 text-slate-200">
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/60 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-surface-700/80 bg-surface-900 transition-transform lg:static lg:translate-x-0 ${
          sidebarOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex h-14 items-center justify-between border-b border-surface-700/80 px-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-accent/20 text-accent font-bold">
              C
            </div>
            <div>
              <div className="text-sm font-semibold tracking-tight text-white">Cogniviz</div>
              <div className="text-[10px] uppercase tracking-widest text-slate-500">
                AI Analytics BI
              </div>
            </div>
          </div>
          <button
            className="text-slate-400 hover:text-white lg:hidden"
            onClick={() => setSidebarOpen(false)}
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
          {NAV_SECTIONS.map((section) => (
            <div key={section.label}>
              <div className="mb-1.5 px-2.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                {section.label}
              </div>
              <div className="space-y-0.5">
                {section.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === '/'}
                      onClick={() => setSidebarOpen(false)}
                      className={({ isActive }) =>
                        `flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-sm font-medium transition-colors ${
                          isActive
                            ? 'bg-accent/15 text-white border border-accent/30'
                            : 'text-slate-400 hover:bg-surface-800 hover:text-slate-200 border border-transparent'
                        }`
                      }
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      <span>{item.label}</span>
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="border-t border-surface-700/80 p-3">
          <div className="flex items-center justify-between rounded-lg bg-surface-800/70 px-3 py-2">
            <div className="min-w-0">
              <div className="truncate text-xs font-medium text-white">
                {user?.full_name ?? 'Analyst'}
              </div>
              <div className="truncate text-[11px] text-slate-400">
                {user?.role?.name ?? 'analyst'}
              </div>
            </div>
            <button
              onClick={handleLogout}
              title="Sign out"
              className="rounded p-1.5 text-slate-400 hover:bg-surface-700 hover:text-rose-400"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 items-center justify-between border-b border-surface-700/80 bg-surface-900/70 px-4 backdrop-blur">
          <div className="flex items-center gap-3">
            <button
              className="rounded-lg p-1.5 text-slate-400 hover:bg-surface-800 hover:text-white lg:hidden"
              onClick={() => setSidebarOpen(true)}
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="relative flex items-center">
              <select
                value={activeWorkspaceId ?? ''}
                onChange={(e) => setActiveWorkspace(e.target.value)}
                aria-label="Active workspace"
                className="appearance-none rounded-lg border border-surface-700 bg-surface-800 py-1.5 pl-3 pr-8 text-xs font-medium text-slate-200 focus:border-accent focus:outline-none"
              >
                {workspaces.map((ws) => (
                  <option key={ws.id} value={ws.id}>
                    {ws.name}
                  </option>
                ))}
              </select>
              <ChevronDown className="pointer-events-none absolute right-2.5 h-3.5 w-3.5 text-slate-400" />
            </div>
          </div>

          <div className="flex items-center gap-2">
            <NavLink
              to="/create"
              className="rounded-lg bg-accent px-3 py-1.5 text-xs font-semibold text-white hover:opacity-90"
            >
              + New Analysis
            </NavLink>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-5 lg:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
