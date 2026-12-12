import { FormEvent, useEffect, useState } from 'react';
import { cognivizApi } from '../services/cognivizService';
import { useAuthStore } from '../stores/authStore';

export default function SettingsPage() {
  const { preferences, refreshPreferences, activeWorkspaceId, workspaces, refreshWorkspaces } =
    useAuthStore();
  const activeWs = workspaces.find((w) => w.id === activeWorkspaceId);

  const [theme, setTheme] = useState(preferences?.theme ?? 'obsidian-dark');
  const [accentColor, setAccentColor] = useState(preferences?.accent_color ?? '#6d8cff');
  const [chartLib, setChartLib] = useState(preferences?.default_chart_library ?? 'echarts');
  const [llmProvider, setLlmProvider] = useState(preferences?.llm_provider ?? 'none');
  const [llmModel, setLlmModel] = useState(preferences?.llm_model ?? '');
  const [llmBaseUrl, setLlmBaseUrl] = useState(preferences?.llm_base_url ?? '');
  const [llmApiKey, setLlmApiKey] = useState('');
  const [wsName, setWsName] = useState(activeWs?.name ?? '');
  const [wsDesc, setWsDesc] = useState(activeWs?.description ?? '');
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    if (preferences) {
      setTheme(preferences.theme);
      setAccentColor(preferences.accent_color);
      setChartLib(preferences.default_chart_library);
      setLlmProvider(preferences.llm_provider);
      setLlmModel(preferences.llm_model);
      setLlmBaseUrl(preferences.llm_base_url);
    }
  }, [preferences]);

  useEffect(() => {
    if (activeWs) {
      setWsName(activeWs.name);
      setWsDesc(activeWs.description);
    }
  }, [activeWs?.id]);

  const handleSavePreferences = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await cognivizApi.updatePreferences({
        theme,
        accent_color: accentColor,
        default_chart_library: chartLib,
        llm_provider: llmProvider,
        llm_model: llmModel,
        llm_base_url: llmBaseUrl,
        llm_api_key: llmApiKey || undefined,
      });
      await refreshPreferences();
      setLlmApiKey('');
      setMsg('Preferences and AI provider settings saved to PostgreSQL.');
    } catch (err) {
      setMsg((err as Error).message);
    }
  };

  const handleSaveWorkspace = async (e: FormEvent) => {
    e.preventDefault();
    if (!activeWorkspaceId) return;
    await cognivizApi.updateWorkspace(activeWorkspaceId, { name: wsName, description: wsDesc });
    await refreshWorkspaces();
    setMsg('Workspace settings updated.');
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Settings</h1>
        <p className="text-sm text-slate-400">
          Configure appearance, AI/LLM provider credentials (with deterministic fallback), and workspace metadata.
        </p>
      </div>

      {msg && (
        <div className="rounded-lg border border-accent/40 bg-accent/10 px-4 py-2 text-xs text-slate-200">
          {msg}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <form
          onSubmit={handleSavePreferences}
          className="rounded-xl border border-surface-700 bg-surface-900 p-5 space-y-4"
        >
          <h2 className="text-sm font-semibold text-white">Theme & AI Provider Configuration</h2>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs text-slate-400">Theme</label>
              <select
                value={theme}
                onChange={(e) => setTheme(e.target.value)}
                className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
              >
                <option value="obsidian-dark">Obsidian Dark</option>
                <option value="charcoal-pro">Charcoal Enterprise</option>
                <option value="midnight-slate">Midnight Slate</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Default Chart Engine</label>
              <select
                value={chartLib}
                onChange={(e) => setChartLib(e.target.value)}
                className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
              >
                <option value="echarts">Apache ECharts</option>
                <option value="plotly">Plotly.js</option>
              </select>
            </div>
          </div>

          <div className="border-t border-surface-700 pt-3 space-y-3">
            <div>
              <label className="mb-1 block text-xs text-slate-400">AI / LLM Provider</label>
              <select
                value={llmProvider}
                onChange={(e) => setLlmProvider(e.target.value)}
                className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
              >
                <option value="none">Deterministic Built-in Engine (No External Key Needed)</option>
                <option value="openai">OpenAI / Compatible Endpoint</option>
                <option value="azure_openai">Azure OpenAI Compatible</option>
              </select>
            </div>

            {llmProvider !== 'none' && (
              <>
                <input
                  value={llmBaseUrl}
                  onChange={(e) => setLlmBaseUrl(e.target.value)}
                  placeholder="Base URL (e.g. https://api.openai.com/v1)"
                  className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
                />
                <input
                  value={llmModel}
                  onChange={(e) => setLlmModel(e.target.value)}
                  placeholder="Model (e.g. gpt-4o-mini)"
                  className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
                />
                <input
                  type="password"
                  value={llmApiKey}
                  onChange={(e) => setLlmApiKey(e.target.value)}
                  placeholder={
                    preferences?.has_llm_api_key
                      ? 'API Key saved securely (leave blank to keep)'
                      : 'Enter API Key (stored encrypted)'
                  }
                  className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
                />
              </>
            )}
          </div>

          <button
            type="submit"
            className="rounded-lg bg-accent px-4 py-2 text-xs font-semibold text-white"
          >
            Save Preferences
          </button>
        </form>

        <form
          onSubmit={handleSaveWorkspace}
          className="rounded-xl border border-surface-700 bg-surface-900 p-5 space-y-4"
        >
          <h2 className="text-sm font-semibold text-white">Active Workspace Settings</h2>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Workspace Name</label>
            <input
              value={wsName}
              onChange={(e) => setWsName(e.target.value)}
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Description</label>
            <textarea
              rows={3}
              value={wsDesc}
              onChange={(e) => setWsDesc(e.target.value)}
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            />
          </div>
          <button
            type="submit"
            className="rounded-lg border border-surface-700 bg-surface-800 px-4 py-2 text-xs font-semibold text-white hover:border-accent"
          >
            Update Workspace
          </button>
        </form>
      </div>
    </div>
  );
}
