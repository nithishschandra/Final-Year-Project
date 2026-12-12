import { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import GridLayout, { type Layout, type LayoutItem } from 'react-grid-layout';
import 'react-grid-layout/css/styles.css';
import 'react-resizable/css/styles.css';
import { Copy, Download, Filter, Plus, Save, Trash2 } from 'lucide-react';
import { ChartRenderer } from '../components/charts/ChartRenderer';
import { cognivizApi } from '../services/cognivizService';
import type { ChartDataPayload, ChartType, Dashboard, DashboardWidget } from '../types';

export default function DashboardEditorPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [rendered, setRendered] = useState<
    Array<{ widget: DashboardWidget; data: ChartDataPayload }>
  >([]);
  const [availableFilters, setAvailableFilters] = useState<
    Array<{ name: string; type: string; options?: string[] }>
  >([]);
  const [filterCol, setFilterCol] = useState('');
  const [filterVal, setFilterVal] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [layout, setLayout] = useState<Layout>([]);
  const [containerWidth, setContainerWidth] = useState(1100);
  const [showAddWidget, setShowAddWidget] = useState(false);
  const [newWidgetTitle, setNewWidgetTitle] = useState('New Chart');
  const [newWidgetType, setNewWidgetType] = useState<ChartType>('bar');
  const [newXCol, setNewXCol] = useState('');
  const [newYCol, setNewYCol] = useState('');
  const [msg, setMsg] = useState<string | null>(null);

  const loadRendered = async (overrideFilters?: Record<string, unknown>) => {
    if (!id) return;
    const res = await cognivizApi.renderDashboard(id, overrideFilters);
    setDashboard(res.dashboard);
    setRendered(res.rendered_widgets);
    setAvailableFilters(res.available_filters);
    setLayout(
      res.rendered_widgets.map((rw): LayoutItem => ({
        i: rw.widget.id,
        x: rw.widget.grid_x,
        y: rw.widget.grid_y,
        w: rw.widget.grid_w,
        h: rw.widget.grid_h,
        minW: 2,
        minH: 2,
      })),
    );
  };

  useEffect(() => {
    loadRendered().catch((err: Error) => setMsg(err.message));
  }, [id]);

  useEffect(() => {
    const updateWidth = () => {
      const el = document.getElementById('dashboard-grid-container');
      if (el) setContainerWidth(Math.max(480, el.clientWidth - 16));
    };
    updateWidth();
    window.addEventListener('resize', updateWidth);
    return () => window.removeEventListener('resize', updateWidth);
  }, []);

  const applyFilters = () => {
    const dtCol = availableFilters.find((f) => f.type === 'datetime')?.name;
    const gf: Record<string, unknown> = {
      date_column: dtCol ?? null,
      date_from: dateFrom || null,
      date_to: dateTo || null,
      filters: filterCol && filterVal ? [{ column: filterCol, operator: 'eq', value: filterVal }] : [],
    };
    loadRendered(gf);
  };

  const handleSaveLayout = async () => {
    if (!dashboard) return;
    await cognivizApi.updateDashboard(dashboard.id, {
      title: dashboard.title,
      widgets: layout.map((l: LayoutItem) => ({
        id: l.i,
        grid_x: l.x,
        grid_y: l.y,
        grid_w: l.w,
        grid_h: l.h,
      })),
    });
    setMsg('Dashboard layout saved to PostgreSQL.');
  };

  const handleAddWidget = async () => {
    if (!dashboard) return;
    await cognivizApi.addDashboardWidget(dashboard.id, {
      dataset_id: dashboard.dataset_id ?? undefined,
      widget_type: newWidgetType === 'kpi' ? 'kpi' : 'chart',
      title: newWidgetTitle,
      chart_type: newWidgetType,
      config: {
        x_column: newXCol || null,
        y_column: newYCol || null,
        aggregation: 'sum',
        sort_order: 'desc',
        limit: 15,
      },
      grid_w: newWidgetType === 'kpi' ? 3 : 6,
      grid_h: newWidgetType === 'kpi' ? 2 : 5,
    });
    setShowAddWidget(false);
    await loadRendered();
  };

  if (!dashboard) {
    return <div className="p-8 text-sm text-slate-400">{msg ?? 'Loading dashboard...'}</div>;
  }

  const catFilters = availableFilters.filter((f) => f.type === 'categorical');
  const activeCatOptions = catFilters.find((f) => f.name === filterCol)?.options ?? [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <input
            value={dashboard.title}
            onChange={(e) => setDashboard({ ...dashboard, title: e.target.value })}
            className="bg-transparent text-2xl font-semibold text-white focus:outline-none border-b border-transparent focus:border-accent"
          />
          <p className="mt-1 text-xs text-slate-400">{dashboard.summary}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => setShowAddWidget((v) => !v)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-surface-700 bg-surface-800 px-3 py-1.5 text-xs text-white hover:border-accent"
          >
            <Plus className="h-3.5 w-3.5" /> Add Widget
          </button>
          <button
            onClick={handleSaveLayout}
            className="inline-flex items-center gap-1.5 rounded-lg bg-accent px-3 py-1.5 text-xs font-semibold text-white"
          >
            <Save className="h-3.5 w-3.5" /> Save Layout
          </button>
          <button
            onClick={async () => {
              const dup = await cognivizApi.duplicateDashboard(dashboard.id);
              navigate(`/dashboards/${dup.id}`);
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-surface-700 bg-surface-800 px-3 py-1.5 text-xs text-slate-200"
          >
            <Copy className="h-3.5 w-3.5" /> Duplicate
          </button>
          <button
            onClick={() => cognivizApi.exportDashboardPdf(dashboard.id, dashboard.title)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-surface-700 bg-surface-800 px-3 py-1.5 text-xs text-slate-200"
          >
            <Download className="h-3.5 w-3.5" /> Export PDF
          </button>
        </div>
      </div>

      {msg && (
        <div className="rounded-lg border border-accent/40 bg-accent/10 px-4 py-2 text-xs text-slate-200">
          {msg}
        </div>
      )}

      {/* Interactive Dashboard Filter Bar */}
      <div className="flex flex-wrap items-center gap-2 rounded-xl border border-surface-700 bg-surface-900 p-3 text-xs">
        <Filter className="h-4 w-4 text-accent" />
        <select
          value={filterCol}
          onChange={(e) => {
            setFilterCol(e.target.value);
            setFilterVal('');
          }}
          className="rounded border border-surface-700 bg-surface-800 px-2.5 py-1.5 text-white"
        >
          <option value="">All Segments</option>
          {catFilters.map((f) => (
            <option key={f.name} value={f.name}>
              {f.name}
            </option>
          ))}
        </select>

        {filterCol && (
          <select
            value={filterVal}
            onChange={(e) => setFilterVal(e.target.value)}
            className="rounded border border-surface-700 bg-surface-800 px-2.5 py-1.5 text-white"
          >
            <option value="">Select value...</option>
            {activeCatOptions.map((opt) => (
              <option key={opt} value={opt}>
                {opt}
              </option>
            ))}
          </select>
        )}

        <input
          type="date"
          value={dateFrom}
          onChange={(e) => setDateFrom(e.target.value)}
          aria-label="Date from"
          className="rounded border border-surface-700 bg-surface-800 px-2 py-1.5 text-white"
        />
        <span className="text-slate-500">to</span>
        <input
          type="date"
          value={dateTo}
          onChange={(e) => setDateTo(e.target.value)}
          aria-label="Date to"
          className="rounded border border-surface-700 bg-surface-800 px-2 py-1.5 text-white"
        />
        <button
          onClick={applyFilters}
          className="rounded bg-accent/20 px-3 py-1.5 font-medium text-accent hover:bg-accent/30"
        >
          Apply Filters
        </button>
      </div>

      {showAddWidget && (
        <div className="rounded-xl border border-accent/40 bg-surface-900 p-4 grid grid-cols-1 gap-3 sm:grid-cols-5 items-end">
          <input
            value={newWidgetTitle}
            onChange={(e) => setNewWidgetTitle(e.target.value)}
            placeholder="Widget Title"
            className="rounded border border-surface-700 bg-surface-800 px-3 py-2 text-xs text-white"
          />
          <select
            value={newWidgetType}
            onChange={(e) => setNewWidgetType(e.target.value as ChartType)}
            className="rounded border border-surface-700 bg-surface-800 px-3 py-2 text-xs text-white"
          >
            <option value="bar">Bar</option>
            <option value="line">Line</option>
            <option value="area">Area</option>
            <option value="pie">Pie</option>
            <option value="doughnut">Doughnut</option>
            <option value="scatter">Scatter</option>
            <option value="histogram">Histogram</option>
            <option value="kpi">KPI</option>
          </select>
          <input
            value={newXCol}
            onChange={(e) => setNewXCol(e.target.value)}
            placeholder="X column"
            className="rounded border border-surface-700 bg-surface-800 px-3 py-2 text-xs text-white"
          />
          <input
            value={newYCol}
            onChange={(e) => setNewYCol(e.target.value)}
            placeholder="Y metric column"
            className="rounded border border-surface-700 bg-surface-800 px-3 py-2 text-xs text-white"
          />
          <button
            onClick={handleAddWidget}
            className="rounded bg-accent py-2 text-xs font-semibold text-white"
          >
            Add to Grid
          </button>
        </div>
      )}

      {/* Drag & Drop Resizable React Grid Layout */}
      <div id="dashboard-grid-container" className="rounded-xl border border-surface-800 bg-surface-950/60 p-2">
        <GridLayout
          className="layout"
          layout={layout}
          gridConfig={{ cols: 12, rowHeight: 68 }}
          width={containerWidth}
          dragConfig={{ handle: '.widget-drag-handle' }}
          onLayoutChange={(newLayout) => setLayout(newLayout)}
        >
          {rendered.map(({ widget, data }) => (
            <div
              key={widget.id}
              className="flex flex-col overflow-hidden rounded-xl border border-surface-700 bg-surface-900 p-3 shadow-lg"
            >
              <div className="widget-drag-handle mb-2 flex cursor-move items-center justify-between border-b border-surface-800 pb-1.5">
                <span className="truncate text-xs font-semibold text-white">{widget.title}</span>
                <button
                  onClick={async () => {
                    await cognivizApi.removeDashboardWidget(dashboard.id, widget.id);
                    loadRendered();
                  }}
                  className="text-slate-500 hover:text-rose-400"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
              <div className="min-h-0 flex-1">
                <ChartRenderer
                  chartType={widget.chart_type}
                  data={data}
                  height="100%"
                  title={widget.title}
                />
              </div>
            </div>
          ))}
        </GridLayout>
      </div>
    </div>
  );
}
