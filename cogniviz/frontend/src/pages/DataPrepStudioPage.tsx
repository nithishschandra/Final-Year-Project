import { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { CheckCircle2, Eye, Plus, Trash2 } from 'lucide-react';
import { DatasetSelector } from '../components/common/DatasetSelector';
import { cognivizApi } from '../services/cognivizService';
import type { Dataset } from '../types';

interface StepItem {
  operation: string;
  params: Record<string, unknown>;
}

const OPERATIONS = [
  { value: 'fill_missing', label: 'Fill Missing Values' },
  { value: 'drop_missing', label: 'Drop Missing Rows' },
  { value: 'drop_duplicates', label: 'Remove Duplicates' },
  { value: 'rename_column', label: 'Rename Column' },
  { value: 'cast_type', label: 'Convert Data Type' },
  { value: 'filter_rows', label: 'Filter Rows' },
  { value: 'sort_rows', label: 'Sort Rows' },
  { value: 'normalize', label: 'Normalize Numeric Column' },
  { value: 'encode', label: 'Encode Categorical Column' },
  { value: 'drop_column', label: 'Delete Column' },
  { value: 'calculated_column', label: 'Add Calculated Column' },
];

export default function DataPrepStudioPage() {
  const { id } = useParams();
  const [datasetId, setDatasetId] = useState(id ?? '');
  const [dataset, setDataset] = useState<Dataset | undefined>();
  const [operation, setOperation] = useState('fill_missing');
  const [column, setColumn] = useState('');
  const [paramA, setParamA] = useState('mean');
  const [paramB, setParamB] = useState('');
  const [steps, setSteps] = useState<StepItem[]>([]);
  const [notes, setNotes] = useState('Cleaned & transformed dataset');
  const [preview, setPreview] = useState<{
    before_shape: { rows: number; columns: number };
    after_shape: { rows: number; columns: number };
    preview_rows: Array<Record<string, unknown>>;
    applied_steps_summary: string[];
  } | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  useEffect(() => {
    if (dataset && dataset.columns_metadata.length > 0 && !column) {
      setColumn(dataset.columns_metadata[0].name);
    }
  }, [dataset]);

  const addStep = () => {
    let params: Record<string, unknown> = {};
    if (operation === 'fill_missing') params = { column: column || '__all__', strategy: paramA || 'mean', value: paramB };
    else if (operation === 'drop_missing') params = { column: column || '__all__' };
    else if (operation === 'drop_duplicates') params = {};
    else if (operation === 'rename_column') params = { column, new_name: paramB };
    else if (operation === 'cast_type') params = { column, target_type: paramA || 'float' };
    else if (operation === 'filter_rows') params = { column, operator: paramA || 'eq', value: paramB };
    else if (operation === 'sort_rows') params = { column, ascending: paramA !== 'desc' };
    else if (operation === 'normalize') params = { column, method: paramA || 'minmax' };
    else if (operation === 'encode') params = { column, method: paramA || 'label' };
    else if (operation === 'drop_column') params = { column };
    else if (operation === 'calculated_column') params = { new_column: paramA, expression: paramB };

    setSteps((prev) => [...prev, { operation, params }]);
  };

  const handlePreview = async () => {
    if (!datasetId || steps.length === 0) return;
    setMsg(null);
    try {
      const res = await cognivizApi.previewPreparation(datasetId, steps);
      setPreview(res);
    } catch (err) {
      setMsg((err as Error).message);
    }
  };

  const handleApply = async () => {
    if (!datasetId || steps.length === 0) return;
    setMsg(null);
    try {
      const updated = await cognivizApi.applyPreparation(datasetId, steps, notes);
      setDataset(updated);
      setSteps([]);
      setPreview(null);
      setMsg(
        `Applied transformation: created Version v${updated.current_version} (${updated.row_count} rows × ${updated.column_count} cols). Original v1 preserved.`,
      );
    } catch (err) {
      setMsg((err as Error).message);
    }
  };

  const columns = dataset?.columns_metadata ?? [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Data Preparation Studio</h1>
        <p className="text-sm text-slate-400">
          Build reversible cleaning & feature-engineering pipelines with live preview. Original raw data is always preserved.
        </p>
      </div>

      {msg && (
        <div className="rounded-lg border border-accent/40 bg-accent/10 px-4 py-2.5 text-xs text-slate-200">
          {msg}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-surface-700 bg-surface-900 p-5 space-y-4">
          <DatasetSelector
            value={datasetId}
            onChange={(newId, ds) => {
              setDatasetId(newId);
              setDataset(ds);
              setColumn(ds?.columns_metadata[0]?.name ?? '');
              setPreview(null);
            }}
          />

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-400">Operation</label>
            <select
              value={operation}
              onChange={(e) => {
                const op = e.target.value;
                setOperation(op);
                if (op === 'fill_missing') setParamA('mean');
                else if (op === 'cast_type') setParamA('float');
                else if (op === 'filter_rows') setParamA('eq');
                else if (op === 'sort_rows') setParamA('asc');
                else if (op === 'normalize') setParamA('minmax');
                else if (op === 'encode') setParamA('label');
                else setParamA('');
                setParamB('');
              }}
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            >
              {OPERATIONS.map((op) => (
                <option key={op.value} value={op.value}>
                  {op.label}
                </option>
              ))}
            </select>
          </div>

          {operation !== 'drop_duplicates' && operation !== 'calculated_column' && (
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-400">Target Column</label>
              <select
                value={column}
                onChange={(e) => setColumn(e.target.value)}
                className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
              >
                {(operation === 'fill_missing' || operation === 'drop_missing') && (
                  <option value="__all__">All Columns</option>
                )}
                {columns.map((c) => (
                  <option key={c.name} value={c.name}>
                    {c.name} ({c.semantic_type})
                  </option>
                ))}
              </select>
            </div>
          )}

          {operation === 'fill_missing' && (
            <div className="space-y-2">
              <select
                value={paramA}
                onChange={(e) => setParamA(e.target.value)}
                className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
              >
                <option value="mean">Mean (numeric)</option>
                <option value="median">Median (numeric)</option>
                <option value="mode">Mode (most frequent)</option>
                <option value="zero">Zero (0)</option>
                <option value="forward_fill">Forward Fill</option>
                <option value="constant">Custom Value</option>
              </select>
              {paramA === 'constant' && (
                <input
                  value={paramB}
                  onChange={(e) => setParamB(e.target.value)}
                  placeholder="Replacement value"
                  className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
                />
              )}
            </div>
          )}

          {operation === 'rename_column' && (
            <input
              value={paramB}
              onChange={(e) => setParamB(e.target.value)}
              placeholder="New column name"
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            />
          )}

          {operation === 'cast_type' && (
            <select
              value={paramA}
              onChange={(e) => setParamA(e.target.value)}
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            >
              <option value="float">Float (Decimal)</option>
              <option value="int">Integer</option>
              <option value="string">String</option>
              <option value="datetime">Datetime</option>
              <option value="boolean">Boolean</option>
            </select>
          )}

          {operation === 'filter_rows' && (
            <div className="grid grid-cols-2 gap-2">
              <select
                value={paramA}
                onChange={(e) => setParamA(e.target.value)}
                className="rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
              >
                <option value="eq">=</option>
                <option value="neq">!=</option>
                <option value="gt">&gt;</option>
                <option value="gte">&gt;=</option>
                <option value="lt">&lt;</option>
                <option value="lte">&lt;=</option>
                <option value="contains">Contains</option>
              </select>
              <input
                value={paramB}
                onChange={(e) => setParamB(e.target.value)}
                placeholder="Value"
                className="rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
              />
            </div>
          )}

          {operation === 'sort_rows' && (
            <select
              value={paramA}
              onChange={(e) => setParamA(e.target.value)}
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            >
              <option value="asc">Ascending</option>
              <option value="desc">Descending</option>
            </select>
          )}

          {operation === 'normalize' && (
            <select
              value={paramA}
              onChange={(e) => setParamA(e.target.value)}
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            >
              <option value="minmax">Min-Max [0, 1]</option>
              <option value="zscore">Z-Score Standardization</option>
            </select>
          )}

          {operation === 'encode' && (
            <select
              value={paramA}
              onChange={(e) => setParamA(e.target.value)}
              className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
            >
              <option value="label">Label Encoding</option>
              <option value="onehot">One-Hot Encoding</option>
            </select>
          )}

          {operation === 'calculated_column' && (
            <div className="space-y-2">
              <input
                value={paramA}
                onChange={(e) => setParamA(e.target.value)}
                placeholder="New column name (e.g. profit_margin)"
                className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-white"
              />
              <input
                value={paramB}
                onChange={(e) => setParamB(e.target.value)}
                placeholder="Formula e.g. ([Profit] / [Revenue]) * 100"
                className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 font-mono text-xs text-white"
              />
            </div>
          )}

          <button
            type="button"
            onClick={addStep}
            disabled={!datasetId}
            className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-accent/40 bg-accent/15 py-2 text-xs font-semibold text-accent hover:bg-accent/25 disabled:opacity-50"
          >
            <Plus className="h-3.5 w-3.5" /> Add Step to Pipeline
          </button>
        </div>

        <div className="lg:col-span-2 space-y-4">
          <div className="rounded-xl border border-surface-700 bg-surface-900 p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-white">
                Transformation Pipeline ({steps.length} steps)
              </h2>
              <div className="flex items-center gap-2">
                <button
                  onClick={handlePreview}
                  disabled={steps.length === 0}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-surface-700 bg-surface-800 px-3 py-1.5 text-xs text-white hover:border-accent disabled:opacity-40"
                >
                  <Eye className="h-3.5 w-3.5" /> Preview Changes
                </button>
                <button
                  onClick={handleApply}
                  disabled={steps.length === 0}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-accent px-3 py-1.5 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-40"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" /> Apply as New Version
                </button>
              </div>
            </div>

            {steps.length === 0 ? (
              <p className="text-xs text-slate-500">
                Add transformation steps from the left panel, preview the impact, and apply to create a new dataset version.
              </p>
            ) : (
              <>
                <div className="space-y-2">
                  {steps.map((s, idx) => (
                    <div
                      key={idx}
                      className="flex items-center justify-between rounded-lg border border-surface-700 bg-surface-800/60 px-3 py-2 text-xs"
                    >
                      <div>
                        <span className="font-mono text-accent">{idx + 1}. {s.operation}</span>{' '}
                        <span className="text-slate-400">{JSON.stringify(s.params)}</span>
                      </div>
                      <button
                        onClick={() => setSteps((prev) => prev.filter((_, i) => i !== idx))}
                        className="text-slate-400 hover:text-rose-400"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
                <input
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Version notes"
                  className="w-full rounded-lg border border-surface-700 bg-surface-800 px-3 py-1.5 text-xs text-white"
                />
              </>
            )}
          </div>

          {preview && (
            <div className="rounded-xl border border-surface-700 bg-surface-900 p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-white">Transformation Preview</h3>
                <span className="text-xs text-emerald-400">
                  {preview.before_shape.rows}×{preview.before_shape.columns} → {preview.after_shape.rows}×{preview.after_shape.columns}
                </span>
              </div>
              <ul className="space-y-1 text-xs text-slate-300">
                {preview.applied_steps_summary.map((line, i) => (
                  <li key={i}>• {line}</li>
                ))}
              </ul>
              {preview.preview_rows.length > 0 && (
                <div className="overflow-x-auto rounded-lg border border-surface-700">
                  <table className="min-w-full divide-y divide-surface-700 text-xs">
                    <thead className="bg-surface-800">
                      <tr>
                        {Object.keys(preview.preview_rows[0]).map((col) => (
                          <th key={col} className="whitespace-nowrap px-3 py-2 text-left text-slate-300">
                            {col}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-surface-800">
                      {preview.preview_rows.slice(0, 15).map((r, i) => (
                        <tr key={i}>
                          {Object.keys(preview.preview_rows[0]).map((col) => (
                            <td key={col} className="whitespace-nowrap px-3 py-1.5 text-slate-300">
                              {r[col] == null ? 'null' : String(r[col])}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
