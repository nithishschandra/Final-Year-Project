import { ChangeEvent, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Activity, FileUp, Sparkles, Trash2, Wand2 } from 'lucide-react';
import { ChartRenderer } from '../components/charts/ChartRenderer';
import { cognivizApi } from '../services/cognivizService';
import { useAuthStore } from '../stores/authStore';
import type { Dataset, DatasetProfile, DatasetVersion } from '../types';

export default function DatasetExplorerPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const activeWorkspaceId = useAuthStore((s) => s.activeWorkspaceId);

  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [selectedId, setSelectedId] = useState(id ?? '');
  const [preview, setPreview] = useState<{
    dataset: Dataset;
    columns: Dataset['columns_metadata'];
    rows: Array<Record<string, unknown>>;
    total_rows: number;
  } | null>(null);
  const [versions, setVersions] = useState<DatasetVersion[]>([]);
  const [profile, setProfile] = useState<DatasetProfile | null>(null);
  const [search, setSearch] = useState('');
  const [tab, setTab] = useState<'preview' | 'profile' | 'versions'>('preview');
  const [uploading, setUploading] = useState(false);
  const [profiling, setProfiling] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const loadList = async () => {
    const list = await cognivizApi.listDatasets(activeWorkspaceId ?? undefined);
    setDatasets(list);
    if (!selectedId && list.length > 0) {
      setSelectedId(list[0].id);
    } else if (selectedId && !list.some((d) => d.id === selectedId)) {
      setSelectedId(list[0]?.id ?? '');
    }
  };

  useEffect(() => {
    loadList().catch(() => {});
  }, [activeWorkspaceId]);

  useEffect(() => {
    if (id) setSelectedId(id);
  }, [id]);

  useEffect(() => {
    if (!selectedId) {
      setPreview(null);
      setProfile(null);
      setVersions([]);
      return;
    }
    cognivizApi
      .previewDataset(selectedId, { limit: 50, search })
      .then(setPreview)
      .catch(() => {});
    cognivizApi.listVersions(selectedId).then(setVersions).catch(() => {});
  }, [selectedId, search]);

  const handleUpload = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setMsg(null);
    try {
      const ds = await cognivizApi.uploadDataset(file, undefined, '', activeWorkspaceId ?? undefined);
      setMsg(`Uploaded "${ds.name}" (${ds.row_count.toLocaleString()} rows).`);
      await loadList();
      setSelectedId(ds.id);
    } catch (err) {
      setMsg((err as Error).message);
    } finally {
      setUploading(false);
      e.target.value = '';
    }
  };

  const handleRunProfile = async () => {
    if (!selectedId) return;
    setProfiling(true);
    setTab('profile');
    try {
      const prof = await cognivizApi.profileDataset(selectedId, true);
      setProfile(prof);
    } catch (err) {
      setMsg((err as Error).message);
    } finally {
      setProfiling(false);
    }
  };

  const handleDelete = async (dsId: string) => {
    await cognivizApi.deleteDataset(dsId);
    setSelectedId('');
    await loadList();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold text-white">Dataset Explorer & Automated Profiling</h1>
          <p className="text-sm text-slate-400">
            Upload CSV/Excel datasets, inspect schema & versions, and compute statistical data quality profiles.
          </p>
        </div>

        <label className="inline-flex cursor-pointer items-center gap-2 rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-white hover:opacity-90">
          <FileUp className="h-4 w-4" />
          {uploading ? 'Uploading...' : 'Upload CSV / Excel'}
          <input type="file" accept=".csv,.tsv,.xlsx,.xls" className="hidden" onChange={handleUpload} />
        </label>
      </div>

      {msg && (
        <div className="rounded-lg border border-accent/40 bg-accent/10 px-4 py-2 text-xs text-slate-200">
          {msg}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-4">
        {/* Dataset Sidebar List */}
        <div className="rounded-xl border border-surface-700 bg-surface-900 p-4 space-y-2">
          <div className="text-xs font-semibold uppercase tracking-wider text-slate-400">
            Workspace Datasets ({datasets.length})
          </div>
          {datasets.length === 0 ? (
            <p className="py-4 text-xs text-slate-500">Upload a CSV or Excel file to begin.</p>
          ) : (
            <div className="space-y-2">
              {datasets.map((ds) => (
                <div
                  key={ds.id}
                  onClick={() => setSelectedId(ds.id)}
                  className={`cursor-pointer rounded-lg border p-3 transition ${
                    ds.id === selectedId
                      ? 'border-accent bg-accent/10'
                      : 'border-surface-700 bg-surface-800/50 hover:border-slate-500'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="truncate text-sm font-medium text-white">{ds.name}</div>
                      <div className="mt-0.5 text-[11px] text-slate-400">
                        {ds.row_count.toLocaleString()} rows • {ds.column_count} cols • v{ds.current_version}
                      </div>
                    </div>
                    <button
                      onClick={(ev) => {
                        ev.stopPropagation();
                        handleDelete(ds.id);
                      }}
                      className="text-slate-500 hover:text-rose-400"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Explorer Main Panel */}
        <div className="lg:col-span-3 space-y-4">
          {preview ? (
            <>
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-surface-700 bg-surface-900 p-4">
                <div className="flex items-center gap-2">
                  {(['preview', 'profile', 'versions'] as const).map((t) => (
                    <button
                      key={t}
                      onClick={() => (t === 'profile' && !profile ? handleRunProfile() : setTab(t))}
                      className={`rounded-lg px-3 py-1.5 text-xs font-medium capitalize ${
                        tab === t ? 'bg-accent text-white' : 'bg-surface-800 text-slate-300 hover:text-white'
                      }`}
                    >
                      {t}
                    </button>
                  ))}
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    onClick={handleRunProfile}
                    disabled={profiling}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-surface-700 bg-surface-800 px-3 py-1.5 text-xs text-slate-200 hover:border-accent"
                  >
                    <Activity className="h-3.5 w-3.5 text-accent" />
                    {profiling ? 'Profiling...' : 'Run Data Profile'}
                  </button>
                  <button
                    onClick={() => navigate(`/prepare/${preview.dataset.id}`)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-surface-700 bg-surface-800 px-3 py-1.5 text-xs text-slate-200 hover:border-accent"
                  >
                    <Wand2 className="h-3.5 w-3.5 text-emerald-400" /> Prepare
                  </button>
                  <button
                    onClick={async () => {
                      const dash = await cognivizApi.autoGenerateDashboard(
                        preview.dataset.id,
                        undefined,
                        activeWorkspaceId ?? undefined,
                      );
                      navigate(`/dashboards/${dash.id}`);
                    }}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-accent/20 px-3 py-1.5 text-xs font-medium text-accent hover:bg-accent/30"
                  >
                    <Sparkles className="h-3.5 w-3.5" /> Auto Dashboard
                  </button>
                </div>
              </div>

              {tab === 'preview' && (
                <div className="rounded-xl border border-surface-700 bg-surface-900 p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <input
                      value={search}
                      onChange={(e) => setSearch(e.target.value)}
                      placeholder="Filter rows..."
                      className="w-64 rounded-lg border border-surface-700 bg-surface-800 px-3 py-1.5 text-xs text-white"
                    />
                    <span className="text-xs text-slate-400">
                      Showing {preview.rows.length} of {preview.total_rows.toLocaleString()} rows
                    </span>
                  </div>

                  <div className="overflow-x-auto rounded-lg border border-surface-700">
                    <table className="min-w-full divide-y divide-surface-700 text-xs">
                      <thead className="bg-surface-800">
                        <tr>
                          {preview.columns.map((c) => (
                            <th key={c.name} className="whitespace-nowrap px-3 py-2 text-left font-medium text-slate-300">
                              <div>{c.name}</div>
                              <div className="text-[10px] font-normal text-accent">{c.semantic_type}</div>
                            </th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-surface-800 bg-surface-900">
                        {preview.rows.map((row, idx) => (
                          <tr key={idx} className="hover:bg-surface-800/50">
                            {preview.columns.map((c) => (
                              <td key={c.name} className="whitespace-nowrap px-3 py-1.5 text-slate-300">
                                {row[c.name] == null ? (
                                  <span className="italic text-slate-600">null</span>
                                ) : (
                                  String(row[c.name])
                                )}
                              </td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {tab === 'profile' && profile && (
                <div className="space-y-4">
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <div className="rounded-xl border border-surface-700 bg-surface-900 p-4">
                      <div className="text-xs text-slate-400">Quality Score</div>
                      <div className="mt-1 text-2xl font-bold text-emerald-400">
                        {profile.overview.quality_score}%
                      </div>
                    </div>
                    <div className="rounded-xl border border-surface-700 bg-surface-900 p-4">
                      <div className="text-xs text-slate-400">Missing Cells</div>
                      <div className="mt-1 text-2xl font-bold text-white">
                        {profile.overview.missing_cells} ({profile.overview.missing_pct}%)
                      </div>
                    </div>
                    <div className="rounded-xl border border-surface-700 bg-surface-900 p-4">
                      <div className="text-xs text-slate-400">Duplicate Rows</div>
                      <div className="mt-1 text-2xl font-bold text-white">
                        {profile.overview.duplicate_rows}
                      </div>
                    </div>
                    <div className="rounded-xl border border-surface-700 bg-surface-900 p-4">
                      <div className="text-xs text-slate-400">IQR Outliers</div>
                      <div className="mt-1 text-2xl font-bold text-amber-400">
                        {profile.overview.total_outliers}
                      </div>
                    </div>
                  </div>

                  {profile.correlations.columns.length >= 2 && (
                    <div className="rounded-xl border border-surface-700 bg-surface-900 p-4">
                      <h3 className="mb-2 text-sm font-semibold text-white">Correlation Heatmap</h3>
                      <ChartRenderer
                        chartType="heatmap"
                        height={280}
                        data={{
                          chart_type: 'heatmap',
                          x_categories: profile.correlations.columns,
                          y_categories: profile.correlations.columns,
                          matrix: profile.correlations.matrix,
                        }}
                      />
                    </div>
                  )}

                  <div className="rounded-xl border border-surface-700 bg-surface-900 p-4">
                    <h3 className="mb-3 text-sm font-semibold text-white">Column Statistical Profiles</h3>
                    <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                      {profile.columns.map((col) => (
                        <div key={col.name} className="rounded-lg border border-surface-700 bg-surface-800/50 p-3.5 text-xs space-y-1.5">
                          <div className="flex items-center justify-between">
                            <span className="font-semibold text-white">{col.name}</span>
                            <span className="rounded bg-surface-700 px-2 py-0.5 text-[10px] text-accent">
                              {col.semantic_type}
                            </span>
                          </div>
                          <div className="text-slate-400">
                            Unique: {col.unique_count} • Missing: {col.missing_count} ({col.missing_pct}%)
                          </div>
                          {col.stats && (
                            <div className="grid grid-cols-3 gap-1 pt-1 text-[11px] text-slate-300">
                              <span>Min: {col.stats.min}</span>
                              <span>Mean: {col.stats.mean}</span>
                              <span>Max: {col.stats.max}</span>
                              <span>Median: {col.stats.median}</span>
                              <span>Std: {col.stats.std}</span>
                              <span>Outliers: {col.outliers?.count ?? 0}</span>
                            </div>
                          )}
                          {col.top_values && col.top_values.length > 0 && (
                            <div className="flex flex-wrap gap-1.5 pt-1">
                              {col.top_values.slice(0, 4).map((tv) => (
                                <span key={tv.value} className="rounded bg-surface-900 px-2 py-0.5 text-[10px] text-slate-300">
                                  {tv.value}: {tv.count} ({tv.pct}%)
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              )}

              {tab === 'versions' && (
                <div className="rounded-xl border border-surface-700 bg-surface-900 p-4 space-y-2.5">
                  <h3 className="text-sm font-semibold text-white">Dataset Version History</h3>
                  {versions.map((v) => (
                    <div key={v.id} className="rounded-lg border border-surface-700 bg-surface-800/50 p-3 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-white">Version v{v.version_number}</span>
                        <span className="text-slate-400">{new Date(v.created_at).toLocaleString()}</span>
                      </div>
                      <div className="mt-1 text-slate-300">
                        {v.row_count.toLocaleString()} rows × {v.column_count} columns — {v.notes}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </>
          ) : (
            <div className="rounded-xl border border-dashed border-surface-700 bg-surface-900 p-12 text-center text-sm text-slate-400">
              Select or upload a dataset to explore its records, schema, and statistical profile.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
