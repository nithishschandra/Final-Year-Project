import { FormEvent, useEffect, useState } from 'react';
import { Database, Download, PlugZap, Plus, Trash2 } from 'lucide-react';
import { cognivizApi } from '../services/cognivizService';
import { useAuthStore } from '../stores/authStore';
import type { DataSource } from '../types';

export default function DataSourceManagerPage() {
  const activeWorkspaceId = useAuthStore((s) => s.activeWorkspaceId);
  const [sources, setSources] = useState<DataSource[]>([]);
  const [name, setName] = useState('');
  const [sourceType, setSourceType] = useState<'postgresql' | 'mysql' | 'mssql' | 'rest_api'>('postgresql');
  const [host, setHost] = useState('localhost');
  const [port, setPort] = useState('5432');
  const [databaseName, setDatabaseName] = useState('');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [baseUrl, setBaseUrl] = useState('');
  const [apiKey, setApiKey] = useState('');
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [importTarget, setImportTarget] = useState<DataSource | null>(null);
  const [importName, setImportName] = useState('');
  const [tableOrEndpoint, setTableOrEndpoint] = useState('');
  const [sqlQuery, setSqlQuery] = useState('');

  const load = () => {
    cognivizApi
      .listDataSources(activeWorkspaceId ?? undefined)
      .then(setSources)
      .catch(() => {});
  };

  useEffect(load, [activeWorkspaceId]);

  const handleCreate = async (e: FormEvent) => {
    e.preventDefault();
    setStatusMsg(null);
    try {
      await cognivizApi.createDataSource({
        workspace_id: activeWorkspaceId,
        name,
        source_type: sourceType,
        host,
        port: port ? Number(port) : null,
        database_name: databaseName,
        username,
        password,
        base_url: baseUrl,
        api_key: apiKey,
      });
      setName('');
      setPassword('');
      setApiKey('');
      setStatusMsg('Data source configuration saved securely (credentials encrypted).');
      load();
    } catch (err) {
      setStatusMsg((err as Error).message);
    }
  };

  const handleTest = async (id: string) => {
    const res = await cognivizApi.testDataSource(id);
    setStatusMsg(`${res.status.toUpperCase()}: ${res.message}`);
    load();
  };

  const handleImport = async (e: FormEvent) => {
    e.preventDefault();
    if (!importTarget) return;
    try {
      const ds = await cognivizApi.importDataSource(importTarget.id, {
        dataset_name: importName || `${importTarget.name} Import`,
        table_or_endpoint: tableOrEndpoint,
        query: sqlQuery,
      });
      setStatusMsg(`Imported dataset "${ds.name}" (${ds.row_count} rows).`);
      setImportTarget(null);
    } catch (err) {
      setStatusMsg((err as Error).message);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Data Source Manager</h1>
        <p className="text-sm text-slate-400">
          Connect external PostgreSQL, MySQL, SQL Server databases or REST APIs with read-only SQL enforcement.
        </p>
      </div>

      {statusMsg && (
        <div className="rounded-lg border border-accent/40 bg-accent/10 px-4 py-2.5 text-xs text-slate-200">
          {statusMsg}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
        <form
          onSubmit={handleCreate}
          className="lg:col-span-2 rounded-xl border border-surface-700 bg-surface-900 p-5 space-y-3.5"
        >
          <h2 className="text-sm font-semibold text-white">New Connection</h2>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Connection Name</label>
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Production Sales DB"
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Source Type</label>
            <select
              value={sourceType}
              onChange={(e) => {
                const t = e.target.value as typeof sourceType;
                setSourceType(t);
                setPort(t === 'postgresql' ? '5432' : t === 'mysql' ? '3306' : t === 'mssql' ? '1433' : '');
              }}
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            >
              <option value="postgresql">PostgreSQL</option>
              <option value="mysql">MySQL</option>
              <option value="mssql">Microsoft SQL Server</option>
              <option value="rest_api">REST API (JSON)</option>
            </select>
          </div>

          {sourceType === 'rest_api' ? (
            <>
              <div>
                <label className="mb-1 block text-xs text-slate-400">Base Endpoint URL</label>
                <input
                  required
                  value={baseUrl}
                  onChange={(e) => setBaseUrl(e.target.value)}
                  placeholder="https://api.example.com/v1/sales"
                  className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
                />
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-400">API Key / Bearer Token (optional)</label>
                <input
                  type="password"
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
                />
              </div>
            </>
          ) : (
            <>
              <div className="grid grid-cols-3 gap-2">
                <div className="col-span-2">
                  <label className="mb-1 block text-xs text-slate-400">Host</label>
                  <input
                    value={host}
                    onChange={(e) => setHost(e.target.value)}
                    className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs text-slate-400">Port</label>
                  <input
                    value={port}
                    onChange={(e) => setPort(e.target.value)}
                    className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
                  />
                </div>
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-400">Database Name</label>
                <input
                  value={databaseName}
                  onChange={(e) => setDatabaseName(e.target.value)}
                  placeholder="analytics_db"
                  className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="mb-1 block text-xs text-slate-400">Username</label>
                  <input
                    value={username}
                    onChange={(e) => setUsername(e.target.value)}
                    className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs text-slate-400">Password</label>
                  <input
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
                  />
                </div>
              </div>
            </>
          )}

          <button
            type="submit"
            className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-accent py-2 text-sm font-semibold text-white"
          >
            <Plus className="h-4 w-4" /> Save Data Source
          </button>
        </form>

        <div className="lg:col-span-3 space-y-4">
          <div className="rounded-xl border border-surface-700 bg-surface-900 p-5">
            <h2 className="mb-3 text-sm font-semibold text-white">Configured Sources</h2>
            {sources.length === 0 ? (
              <p className="text-xs text-slate-500">
                No external connections configured yet. Use the form on the left, or upload CSV/Excel in Dataset Explorer.
              </p>
            ) : (
              <div className="space-y-3">
                {sources.map((src) => (
                  <div
                    key={src.id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-surface-700 bg-surface-800/60 p-3.5"
                  >
                    <div className="flex items-center gap-3">
                      <Database className="h-5 w-5 text-accent" />
                      <div>
                        <div className="text-sm font-medium text-white">{src.name}</div>
                        <div className="text-xs text-slate-400">
                          {src.source_type.toUpperCase()} •{' '}
                          {src.base_url || `${src.host}:${src.port ?? ''}/${src.database_name}`}
                        </div>
                        {src.last_error && (
                          <div className="mt-0.5 text-[11px] text-rose-400">{src.last_error}</div>
                        )}
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                          src.status === 'connected'
                            ? 'bg-emerald-500/15 text-emerald-300'
                            : src.status === 'error'
                              ? 'bg-rose-500/15 text-rose-300'
                              : 'bg-slate-700 text-slate-300'
                        }`}
                      >
                        {src.status}
                      </span>
                      <button
                        onClick={() => handleTest(src.id)}
                        className="inline-flex items-center gap-1 rounded border border-surface-700 bg-surface-900 px-2.5 py-1 text-xs text-slate-200 hover:border-accent"
                      >
                        <PlugZap className="h-3.5 w-3.5" /> Test
                      </button>
                      <button
                        onClick={() => {
                          setImportTarget(src);
                          setImportName(`${src.name} Dataset`);
                        }}
                        className="inline-flex items-center gap-1 rounded bg-accent/20 px-2.5 py-1 text-xs text-accent hover:bg-accent/30"
                      >
                        <Download className="h-3.5 w-3.5" /> Import
                      </button>
                      <button
                        onClick={async () => {
                          await cognivizApi.deleteDataSource(src.id);
                          load();
                        }}
                        className="rounded p-1.5 text-slate-400 hover:text-rose-400"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {importTarget && (
            <form
              onSubmit={handleImport}
              className="rounded-xl border border-accent/40 bg-surface-900 p-5 space-y-3"
            >
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-white">
                  Import Dataset from {importTarget.name}
                </h3>
                <button
                  type="button"
                  onClick={() => setImportTarget(null)}
                  className="text-xs text-slate-400 hover:text-white"
                >
                  Cancel
                </button>
              </div>
              <input
                required
                value={importName}
                onChange={(e) => setImportName(e.target.value)}
                placeholder="Dataset name"
                className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
              />
              <input
                value={tableOrEndpoint}
                onChange={(e) => setTableOrEndpoint(e.target.value)}
                placeholder={
                  importTarget.source_type === 'rest_api'
                    ? 'Optional sub-path or full endpoint URL'
                    : 'Table name (e.g. public.orders)'
                }
                className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
              />
              {importTarget.source_type !== 'rest_api' && (
                <textarea
                  rows={3}
                  value={sqlQuery}
                  onChange={(e) => setSqlQuery(e.target.value)}
                  placeholder="Optional read-only SELECT query (overrides table name)"
                  className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 font-mono text-xs text-white"
                />
              )}
              <button
                type="submit"
                className="rounded-lg bg-accent px-4 py-2 text-xs font-semibold text-white"
              >
                Import into Workspace
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
