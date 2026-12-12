import { useEffect, useState } from 'react';
import { Save, Sparkles } from 'lucide-react';
import { ChartRenderer } from '../components/charts/ChartRenderer';
import { DatasetSelector } from '../components/common/DatasetSelector';
import { cognivizApi } from '../services/cognivizService';
import { useAuthStore } from '../stores/authStore';
import type {
  ChartConfig,
  ChartDataPayload,
  ChartRecommendation,
  ChartType,
  Dataset,
} from '../types';

const CHART_TYPES: Array<{ value: ChartType; label: string }> = [
  { value: 'bar', label: 'Bar Chart' },
  { value: 'line', label: 'Line Chart' },
  { value: 'area', label: 'Area Chart' },
  { value: 'pie', label: 'Pie Chart' },
  { value: 'doughnut', label: 'Doughnut Chart' },
  { value: 'scatter', label: 'Scatter Plot' },
  { value: 'histogram', label: 'Histogram' },
  { value: 'heatmap', label: 'Heatmap' },
  { value: 'box', label: 'Box Plot' },
  { value: 'kpi', label: 'KPI Card' },
  { value: 'geo', label: 'Geographic Map' },
];

export default function VisualizationStudioPage() {
  const activeWorkspaceId = useAuthStore((s) => s.activeWorkspaceId);
  const [datasetId, setDatasetId] = useState('');
  const [dataset, setDataset] = useState<Dataset | undefined>();
  const [chartType, setChartType] = useState<ChartType>('bar');
  const [title, setTitle] = useState('Custom Visualization');
  const [xCol, setXCol] = useState('');
  const [yCol, setYCol] = useState('');
  const [agg, setAgg] = useState<ChartConfig['aggregation']>('sum');
  const [limit, setLimit] = useState(20);
  const [filterCol, setFilterCol] = useState('');
  const [filterVal, setFilterVal] = useState('');
  const [chartData, setChartData] = useState<ChartDataPayload | null>(null);
  const [recommendations, setRecommendations] = useState<ChartRecommendation[]>([]);
  const [msg, setMsg] = useState<string | null>(null);

  const loadRecommendations = (dsId: string) => {
    cognivizApi.recommendCharts(dsId).then(setRecommendations).catch(() => {});
  };

  useEffect(() => {
    if (!dataset) return;
    const cols = dataset.columns_metadata;
    const catOrDt = cols.find((c) => c.semantic_type !== 'numeric');
    const num = cols.find((c) => c.semantic_type === 'numeric');
    if (catOrDt) setXCol(catOrDt.name);
    else if (cols[0]) setXCol(cols[0].name);
    if (num) setYCol(num.name);
    loadRecommendations(dataset.id);
  }, [dataset?.id]);

  const buildConfig = (): ChartConfig => ({
    x_column: xCol || null,
    y_column: yCol || null,
    aggregation: agg,
    sort_order: 'desc',
    limit,
    filters: filterCol && filterVal ? [{ column: filterCol, operator: 'eq', value: filterVal }] : [],
  });

  const handleRender = async () => {
    if (!datasetId) return;
    setMsg(null);
    try {
      const data = await cognivizApi.renderChart(datasetId, chartType, buildConfig());
      setChartData(data);
    } catch (err) {
      setMsg((err as Error).message);
    }
  };

  const handleSave = async () => {
    if (!datasetId) return;
    await cognivizApi.saveVisualization({
      workspace_id: activeWorkspaceId ?? undefined,
      dataset_id: datasetId,
      title,
      chart_type: chartType,
      config: buildConfig(),
    });
    setMsg(`Saved visualization "${title}" to PostgreSQL.`);
  };

  const applyRecommendation = (rec: ChartRecommendation) => {
    setChartType(rec.chart_type);
    setTitle(rec.title);
    setXCol(rec.config.x_column ?? '');
    setYCol(rec.config.y_column ?? '');
    setAgg(rec.config.aggregation);
    setChartData(rec.preview_data);
  };

  const cols = dataset?.columns_metadata ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Visualization Studio</h1>
        <p className="text-sm text-slate-400">
          Build interactive charts across 11 visualization types or apply intelligent chart recommendations.
        </p>
      </div>

      {msg && (
        <div className="rounded-lg border border-accent/40 bg-accent/10 px-4 py-2 text-xs text-slate-200">
          {msg}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-4">
        {/* Configuration Panel */}
        <div className="rounded-xl border border-surface-700 bg-surface-900 p-5 space-y-3.5">
          <DatasetSelector
            value={datasetId}
            onChange={(id, ds) => {
              setDatasetId(id);
              setDataset(ds);
              setChartData(null);
            }}
          />

          <div>
            <label className="mb-1 block text-xs text-slate-400">Chart Title</label>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs text-slate-400">Chart Type</label>
            <select
              value={chartType}
              onChange={(e) => setChartType(e.target.value as ChartType)}
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            >
              {CHART_TYPES.map((ct) => (
                <option key={ct.value} value={ct.value}>
                  {ct.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs text-slate-400">X / Category / Dimension</label>
            <select
              value={xCol}
              onChange={(e) => setXCol(e.target.value)}
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            >
              <option value="">(Optional)</option>
              {cols.map((c) => (
                <option key={c.name} value={c.name}>
                  {c.name} ({c.semantic_type})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs text-slate-400">Y / Metric Column</label>
            <select
              value={yCol}
              onChange={(e) => setYCol(e.target.value)}
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            >
              <option value="">(Count / Auto)</option>
              {cols.map((c) => (
                <option key={c.name} value={c.name}>
                  {c.name} ({c.semantic_type})
                </option>
              ))}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="mb-1 block text-xs text-slate-400">Aggregation</label>
              <select
                value={agg}
                onChange={(e) => setAgg(e.target.value as ChartConfig['aggregation'])}
                className="w-full rounded-lg border border-surface-700 bg-surface-800 px-2 py-2 text-xs text-white"
              >
                <option value="sum">Sum</option>
                <option value="avg">Average</option>
                <option value="count">Count</option>
                <option value="min">Min</option>
                <option value="max">Max</option>
                <option value="median">Median</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Limit</label>
              <input
                type="number"
                min={3}
                max={200}
                value={limit}
                onChange={(e) => setLimit(Number(e.target.value))}
                className="w-full rounded-lg border border-surface-700 bg-surface-800 px-2 py-2 text-xs text-white"
              />
            </div>
          </div>

          <div className="border-t border-surface-700 pt-3 space-y-2">
            <div className="text-[11px] font-medium text-slate-400">Optional Filter</div>
            <select
              value={filterCol}
              onChange={(e) => setFilterCol(e.target.value)}
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-2 py-1.5 text-xs text-white"
            >
              <option value="">No filter</option>
              {cols.map((c) => (
                <option key={c.name} value={c.name}>
                  {c.name}
                </option>
              ))}
            </select>
            {filterCol && (
              <input
                value={filterVal}
                onChange={(e) => setFilterVal(e.target.value)}
                placeholder="Exact match value"
                className="w-full rounded-lg border border-surface-700 bg-surface-800 px-2 py-1.5 text-xs text-white"
              />
            )}
          </div>

          <div className="flex gap-2 pt-1">
            <button
              onClick={handleRender}
              disabled={!datasetId}
              className="flex-1 rounded-lg bg-accent py-2 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-40"
            >
              Render Chart
            </button>
            <button
              onClick={handleSave}
              disabled={!datasetId}
              className="inline-flex items-center gap-1 rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-xs text-white hover:border-accent disabled:opacity-40"
            >
              <Save className="h-3.5 w-3.5" /> Save
            </button>
          </div>
        </div>

        {/* Canvas + Intelligent Recommendations */}
        <div className="lg:col-span-3 space-y-6">
          <div className="rounded-xl border border-surface-700 bg-surface-900 p-5">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-base font-semibold text-white">{title}</h2>
              <span className="rounded bg-surface-800 px-2.5 py-0.5 text-xs uppercase text-accent">
                {chartType}
              </span>
            </div>
            <ChartRenderer chartType={chartType} data={chartData} height={360} title={title} />
          </div>

          <div className="rounded-xl border border-surface-700 bg-surface-900 p-5">
            <div className="mb-3 flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-accent" />
              <h2 className="text-sm font-semibold text-white">
                Intelligent Chart Recommendations
              </h2>
            </div>
            {recommendations.length === 0 ? (
              <p className="text-xs text-slate-500">
                Select a dataset to generate automatic chart recommendations.
              </p>
            ) : (
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                {recommendations.map((rec, idx) => (
                  <div
                    key={idx}
                    onClick={() => applyRecommendation(rec)}
                    className="cursor-pointer rounded-xl border border-surface-700 bg-surface-800/40 p-4 transition hover:border-accent"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="text-sm font-medium text-white">{rec.title}</div>
                      <span className="rounded bg-accent/20 px-2 py-0.5 text-[10px] uppercase text-accent">
                        {rec.chart_type} • {Math.round(rec.score * 100)}%
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-slate-400">{rec.reason}</p>
                    <div className="mt-3">
                      <ChartRenderer chartType={rec.chart_type} data={rec.preview_data} height={180} />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
