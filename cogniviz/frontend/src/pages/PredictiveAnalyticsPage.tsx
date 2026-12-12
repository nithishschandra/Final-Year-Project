import { FormEvent, useEffect, useState } from 'react';
import { Cpu, Play, Trash2 } from 'lucide-react';
import { ChartRenderer } from '../components/charts/ChartRenderer';
import { DatasetSelector } from '../components/common/DatasetSelector';
import { cognivizApi } from '../services/cognivizService';
import { useAuthStore } from '../stores/authStore';
import type { Dataset, ModelRun } from '../types';

export default function PredictiveAnalyticsPage() {
  const activeWorkspaceId = useAuthStore((s) => s.activeWorkspaceId);
  const [datasetId, setDatasetId] = useState('');
  const [dataset, setDataset] = useState<Dataset | undefined>();
  const [taskType, setTaskType] = useState<ModelRun['task_type']>('regression');
  const [algorithm, setAlgorithm] = useState('auto');
  const [targetColumn, setTargetColumn] = useState('');
  const [dateColumn, setDateColumn] = useState('');
  const [selectedFeatures, setSelectedFeatures] = useState<string[]>([]);
  const [nClusters, setNClusters] = useState(3);
  const [forecastPeriods, setForecastPeriods] = useState(6);
  const [runs, setRuns] = useState<ModelRun[]>([]);
  const [activeRun, setActiveRun] = useState<ModelRun | null>(null);
  const [training, setTraining] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [predInputs, setPredInputs] = useState<Record<string, string>>({});
  const [predOutput, setPredOutput] = useState<string | null>(null);

  const loadRuns = () => {
    cognivizApi
      .listModelRuns(activeWorkspaceId ?? undefined)
      .then((list) => {
        setRuns(list);
        if (!activeRun && list.length > 0) setActiveRun(list[0]);
      })
      .catch(() => {});
  };

  useEffect(loadRuns, [activeWorkspaceId]);

  useEffect(() => {
    if (!dataset) return;
    const numCols = dataset.columns_metadata.filter((c) => c.semantic_type === 'numeric');
    const dtCols = dataset.columns_metadata.filter((c) => c.semantic_type === 'datetime');
    if (numCols.length > 0) setTargetColumn(numCols[0].name);
    if (dtCols.length > 0) setDateColumn(dtCols[0].name);
    setSelectedFeatures(
      dataset.columns_metadata
        .filter((c) => c.name !== numCols[0]?.name)
        .slice(0, 6)
        .map((c) => c.name),
    );
  }, [dataset?.id]);

  const handleTrain = async (e: FormEvent) => {
    e.preventDefault();
    if (!datasetId) return;
    setTraining(true);
    setError(null);
    try {
      const run = await cognivizApi.trainModel({
        workspace_id: activeWorkspaceId,
        dataset_id: datasetId,
        task_type: taskType,
        algorithm,
        target_column: targetColumn,
        feature_columns: selectedFeatures,
        date_column: dateColumn,
        n_clusters: nClusters,
        forecast_periods: forecastPeriods,
      });
      setActiveRun(run);
      setPredOutput(null);
      loadRuns();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setTraining(false);
    }
  };

  const handlePredict = async () => {
    if (!activeRun) return;
    const payload: Record<string, unknown> = {};
    for (const f of activeRun.feature_columns) {
      const raw = predInputs[f] ?? '';
      const num = Number(raw);
      payload[f] = raw !== '' && !Number.isNaN(num) ? num : raw;
    }
    try {
      const res = await cognivizApi.predictSingle(activeRun.id, payload);
      setPredOutput(`Predicted ${res.target}: ${String(res.prediction)}`);
    } catch (err) {
      setPredOutput((err as Error).message);
    }
  };

  const cols = dataset?.columns_metadata ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Predictive Analytics & ML Studio</h1>
        <p className="text-sm text-slate-400">
          Train Regression, Classification, Clustering, Anomaly Detection, and Time-Series Forecasting models on your datasets.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <form
          onSubmit={handleTrain}
          className="rounded-xl border border-surface-700 bg-surface-900 p-5 space-y-3.5"
        >
          <DatasetSelector
            value={datasetId}
            onChange={(id, ds) => {
              setDatasetId(id);
              setDataset(ds);
            }}
          />

          <div>
            <label className="mb-1 block text-xs text-slate-400">ML Task</label>
            <select
              value={taskType}
              onChange={(e) => {
                setTaskType(e.target.value as ModelRun['task_type']);
                setAlgorithm('auto');
              }}
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            >
              <option value="regression">Regression (Numeric Prediction)</option>
              <option value="classification">Classification (Category Prediction)</option>
              <option value="clustering">Clustering (KMeans Segmentation)</option>
              <option value="anomaly_detection">Anomaly Detection (IsolationForest)</option>
              <option value="forecasting">Time-Series Forecasting</option>
            </select>
          </div>

          {(taskType === 'regression' || taskType === 'classification') && (
            <div>
              <label className="mb-1 block text-xs text-slate-400">Algorithm</label>
              <select
                value={algorithm}
                onChange={(e) => setAlgorithm(e.target.value)}
                className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
              >
                <option value="auto">Auto (Random Forest)</option>
                {taskType === 'regression' ? (
                  <>
                    <option value="linear_regression">Linear Regression</option>
                    <option value="ridge">Ridge Regression</option>
                  </>
                ) : (
                  <option value="logistic_regression">Logistic Regression</option>
                )}
              </select>
            </div>
          )}

          {(taskType === 'regression' || taskType === 'classification' || taskType === 'forecasting') && (
            <div>
              <label className="mb-1 block text-xs text-slate-400">Target Column</label>
              <select
                value={targetColumn}
                onChange={(e) => setTargetColumn(e.target.value)}
                className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
              >
                {cols.map((c) => (
                  <option key={c.name} value={c.name}>
                    {c.name} ({c.semantic_type})
                  </option>
                ))}
              </select>
            </div>
          )}

          {taskType === 'forecasting' && (
            <div className="grid grid-cols-2 gap-2">
              <div>
                <label className="mb-1 block text-xs text-slate-400">Date Column</label>
                <select
                  value={dateColumn}
                  onChange={(e) => setDateColumn(e.target.value)}
                  className="w-full rounded-lg border border-surface-700 bg-surface-800 px-2 py-2 text-xs text-white"
                >
                  <option value="">Index Order</option>
                  {cols.map((c) => (
                    <option key={c.name} value={c.name}>
                      {c.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1 block text-xs text-slate-400">Horizon Periods</label>
                <input
                  type="number"
                  min={2}
                  max={24}
                  value={forecastPeriods}
                  onChange={(e) => setForecastPeriods(Number(e.target.value))}
                  className="w-full rounded-lg border border-surface-700 bg-surface-800 px-2 py-2 text-xs text-white"
                />
              </div>
            </div>
          )}

          {taskType === 'clustering' && (
            <div>
              <label className="mb-1 block text-xs text-slate-400">Clusters (K)</label>
              <input
                type="number"
                min={2}
                max={10}
                value={nClusters}
                onChange={(e) => setNClusters(Number(e.target.value))}
                className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
              />
            </div>
          )}

          {taskType !== 'forecasting' && (
            <div>
              <label className="mb-1 block text-xs text-slate-400">Feature Columns</label>
              <div className="max-h-36 space-y-1 overflow-y-auto rounded-lg border border-surface-700 bg-surface-800 p-2 text-xs">
                {cols
                  .filter((c) => c.name !== targetColumn)
                  .map((c) => (
                    <label key={c.name} className="flex items-center gap-2 text-slate-200">
                      <input
                        type="checkbox"
                        checked={selectedFeatures.includes(c.name)}
                        onChange={(e) =>
                          setSelectedFeatures((prev) =>
                            e.target.checked
                              ? [...prev, c.name]
                              : prev.filter((item) => item !== c.name),
                          )
                        }
                      />
                      <span>
                        {c.name} <span className="text-slate-500">({c.semantic_type})</span>
                      </span>
                    </label>
                  ))}
              </div>
            </div>
          )}

          {error && <p className="text-xs text-rose-400">{error}</p>}

          <button
            type="submit"
            disabled={!datasetId || training}
            className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-accent py-2.5 text-sm font-semibold text-white hover:opacity-90 disabled:opacity-40"
          >
            <Play className="h-4 w-4" />
            {training ? 'Training Model...' : 'Train & Evaluate'}
          </button>
        </form>

        <div className="lg:col-span-2 space-y-4">
          {activeRun ? (
            <div className="rounded-xl border border-surface-700 bg-surface-900 p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Cpu className="h-5 w-5 text-accent" />
                  <h2 className="text-base font-semibold text-white">
                    {activeRun.algorithm} ({activeRun.task_type.replace('_', ' ')})
                  </h2>
                </div>
                <span className="rounded bg-emerald-500/15 px-3 py-1 text-xs font-semibold text-emerald-300">
                  {activeRun.primary_metric_name}: {activeRun.primary_metric_value}
                </span>
              </div>

              <p className="rounded-lg bg-surface-800/70 p-3 text-xs text-slate-200">
                {activeRun.summary}
              </p>

              <ChartRenderer
                chartType={activeRun.chart_data.chart_type ?? 'line'}
                data={activeRun.chart_data}
                height={300}
              />

              {(activeRun.task_type === 'regression' || activeRun.task_type === 'classification') && (
                <div className="rounded-lg border border-surface-700 bg-surface-800/50 p-4 space-y-3">
                  <div className="text-xs font-semibold text-white">
                    Interactive What-If Prediction ({activeRun.target_column})
                  </div>
                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                    {activeRun.feature_columns.slice(0, 6).map((f) => (
                      <input
                        key={f}
                        value={predInputs[f] ?? ''}
                        onChange={(e) => setPredInputs((p) => ({ ...p, [f]: e.target.value }))}
                        placeholder={f}
                        className="rounded border border-surface-700 bg-surface-900 px-2.5 py-1.5 text-xs text-white"
                      />
                    ))}
                  </div>
                  <div className="flex items-center gap-3">
                    <button
                      type="button"
                      onClick={handlePredict}
                      className="rounded bg-accent px-3 py-1.5 text-xs font-semibold text-white"
                    >
                      Predict
                    </button>
                    {predOutput && <span className="text-xs font-medium text-emerald-300">{predOutput}</span>}
                  </div>
                </div>
              )}

              {activeRun.predictions_preview.length > 0 && (
                <div className="overflow-x-auto rounded-lg border border-surface-700">
                  <table className="min-w-full divide-y divide-surface-700 text-xs">
                    <thead className="bg-surface-800">
                      <tr>
                        {Object.keys(activeRun.predictions_preview[0]).map((k) => (
                          <th key={k} className="px-3 py-2 text-left text-slate-300">
                            {k}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-surface-800">
                      {activeRun.predictions_preview.slice(0, 10).map((row, idx) => (
                        <tr key={idx}>
                          {Object.keys(activeRun.predictions_preview[0]).map((k) => (
                            <td key={k} className="px-3 py-1.5 text-slate-300">
                              {String(row[k])}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          ) : (
            <div className="rounded-xl border border-dashed border-surface-700 bg-surface-900 p-10 text-center text-sm text-slate-400">
              Select a dataset and train a predictive model to inspect evaluation metrics and prediction charts.
            </div>
          )}

          {/* Run History */}
          <div className="rounded-xl border border-surface-700 bg-surface-900 p-5">
            <h3 className="mb-3 text-sm font-semibold text-white">Model Training History</h3>
            <div className="space-y-2">
              {runs.map((r) => (
                <div
                  key={r.id}
                  onClick={() => setActiveRun(r)}
                  className={`flex cursor-pointer items-center justify-between rounded-lg border p-3 text-xs ${
                    activeRun?.id === r.id
                      ? 'border-accent bg-accent/10'
                      : 'border-surface-700 bg-surface-800/50 hover:border-slate-500'
                  }`}
                >
                  <div>
                    <div className="font-medium text-white">
                      {r.algorithm} • {r.task_type}
                    </div>
                    <div className="text-slate-400">{r.summary}</div>
                  </div>
                  <button
                    onClick={async (e) => {
                      e.stopPropagation();
                      await cognivizApi.deleteModelRun(r.id);
                      if (activeRun?.id === r.id) setActiveRun(null);
                      loadRuns();
                    }}
                    className="p-1 text-slate-500 hover:text-rose-400"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
