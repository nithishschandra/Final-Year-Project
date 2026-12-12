import { FormEvent, useEffect, useState } from 'react';
import { Download, FileSpreadsheet, FileText, Trash2 } from 'lucide-react';
import { DatasetSelector } from '../components/common/DatasetSelector';
import { cognivizApi } from '../services/cognivizService';
import { useAuthStore } from '../stores/authStore';
import type { Dashboard, ReportItem } from '../types';

export default function ReportCenterPage() {
  const activeWorkspaceId = useAuthStore((s) => s.activeWorkspaceId);
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [dashboards, setDashboards] = useState<Dashboard[]>([]);
  const [datasetId, setDatasetId] = useState('');
  const [dashboardId, setDashboardId] = useState('');
  const [title, setTitle] = useState('Executive Analytics Report');
  const [format, setFormat] = useState<'pdf' | 'xlsx'>('pdf');
  const [reportType, setReportType] = useState('executive');
  const [generating, setGenerating] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  const load = () => {
    cognivizApi.listReports(activeWorkspaceId ?? undefined).then(setReports).catch(() => {});
    cognivizApi.listDashboards(activeWorkspaceId ?? undefined).then(setDashboards).catch(() => {});
  };

  useEffect(load, [activeWorkspaceId]);

  const handleGenerate = async (e: FormEvent) => {
    e.preventDefault();
    setGenerating(true);
    setMsg(null);
    try {
      const report = await cognivizApi.generateReport({
        workspace_id: activeWorkspaceId ?? undefined,
        dataset_id: datasetId || undefined,
        dashboard_id: dashboardId || undefined,
        title,
        report_format: format,
        report_type: reportType,
      });
      setMsg(`Generated ${report.report_format.toUpperCase()} report "${report.title}".`);
      load();
    } catch (err) {
      setMsg((err as Error).message);
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Report Center</h1>
        <p className="text-sm text-slate-400">
          Generate downloadable PDF executive reports and multi-sheet Excel workbooks backed by live analytics.
        </p>
      </div>

      {msg && (
        <div className="rounded-lg border border-accent/40 bg-accent/10 px-4 py-2 text-xs text-slate-200">
          {msg}
        </div>
      )}

      <form
        onSubmit={handleGenerate}
        className="rounded-xl border border-surface-700 bg-surface-900 p-5 grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-5 items-end"
      >
        <div className="lg:col-span-1">
          <label className="mb-1 block text-xs text-slate-400">Report Title</label>
          <input
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
          />
        </div>

        <DatasetSelector value={datasetId} onChange={(id) => setDatasetId(id)} />

        <div>
          <label className="mb-1 block text-xs text-slate-400">Dashboard (optional)</label>
          <select
            value={dashboardId}
            onChange={(e) => setDashboardId(e.target.value)}
            className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
          >
            <option value="">None</option>
            {dashboards.map((d) => (
              <option key={d.id} value={d.id}>
                {d.title}
              </option>
            ))}
          </select>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <div>
            <label className="mb-1 block text-xs text-slate-400">Format</label>
            <select
              value={format}
              onChange={(e) => setFormat(e.target.value as 'pdf' | 'xlsx')}
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-2 py-2 text-sm text-white"
            >
              <option value="pdf">PDF</option>
              <option value="xlsx">Excel (.xlsx)</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Type</label>
            <select
              value={reportType}
              onChange={(e) => setReportType(e.target.value)}
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-2 py-2 text-sm text-white"
            >
              <option value="executive">Executive</option>
              <option value="profiling">Profiling</option>
              <option value="dashboard">Dashboard</option>
              <option value="dataset">Dataset</option>
            </select>
          </div>
        </div>

        <button
          type="submit"
          disabled={generating || (!datasetId && !dashboardId)}
          className="rounded-lg bg-accent py-2.5 text-sm font-semibold text-white hover:opacity-90 disabled:opacity-40"
        >
          {generating ? 'Generating...' : 'Generate Report'}
        </button>
      </form>

      <div className="rounded-xl border border-surface-700 bg-surface-900 p-5 space-y-3">
        <h2 className="text-sm font-semibold text-white">Generated Reports ({reports.length})</h2>
        {reports.length === 0 ? (
          <p className="text-xs text-slate-500">No reports generated yet.</p>
        ) : (
          <div className="space-y-2.5">
            {reports.map((rep) => (
              <div
                key={rep.id}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-surface-700 bg-surface-800/50 p-4"
              >
                <div className="flex items-start gap-3 max-w-2xl">
                  {rep.report_format === 'pdf' ? (
                    <FileText className="mt-0.5 h-5 w-5 text-rose-400 shrink-0" />
                  ) : (
                    <FileSpreadsheet className="mt-0.5 h-5 w-5 text-emerald-400 shrink-0" />
                  )}
                  <div>
                    <div className="text-sm font-semibold text-white">{rep.title}</div>
                    <p className="mt-0.5 text-xs text-slate-400 line-clamp-2">
                      {rep.executive_summary}
                    </p>
                    <div className="mt-1 text-[11px] text-slate-500">
                      {rep.report_format.toUpperCase()} • {(rep.file_size_bytes / 1024).toFixed(1)} KB •{' '}
                      {new Date(rep.created_at).toLocaleString()}
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    onClick={() => cognivizApi.downloadReport(rep)}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-accent/20 px-3 py-1.5 text-xs font-semibold text-accent hover:bg-accent/30"
                  >
                    <Download className="h-3.5 w-3.5" /> Download
                  </button>
                  <button
                    onClick={async () => {
                      await cognivizApi.deleteReport(rep.id);
                      load();
                    }}
                    className="rounded p-1.5 text-slate-500 hover:text-rose-400"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
