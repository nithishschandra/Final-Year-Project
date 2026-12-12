import { useEffect, useState } from 'react';
import { cognivizApi } from '../../services/cognivizService';
import { useAuthStore } from '../../stores/authStore';
import type { Dataset } from '../../types';

interface DatasetSelectorProps {
  value: string;
  onChange: (datasetId: string, dataset?: Dataset) => void;
  onDatasetsLoaded?: (datasets: Dataset[]) => void;
  label?: string;
}

export function DatasetSelector({
  value,
  onChange,
  onDatasetsLoaded,
  label = 'Dataset',
}: DatasetSelectorProps) {
  const activeWorkspaceId = useAuthStore((s) => s.activeWorkspaceId);
  const [datasets, setDatasets] = useState<Dataset[]>([]);

  useEffect(() => {
    let active = true;
    cognivizApi
      .listDatasets(activeWorkspaceId ?? undefined)
      .then((list) => {
        if (!active) return;
        setDatasets(list);
        onDatasetsLoaded?.(list);
        if (!value && list.length > 0) {
          onChange(list[0].id, list[0]);
        } else if (value) {
          const found = list.find((d) => d.id === value);
          if (found) onChange(found.id, found);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [activeWorkspaceId]);

  return (
    <div className="flex flex-col gap-1">
      {label && <label className="text-xs font-medium text-slate-400">{label}</label>}
      <select
        value={value}
        onChange={(e) => {
          const id = e.target.value;
          const ds = datasets.find((d) => d.id === id);
          onChange(id, ds);
        }}
        className="rounded-lg border border-surface-700 bg-surface-800 px-3 py-2 text-sm text-slate-100 focus:border-accent focus:outline-none"
      >
        {datasets.length === 0 ? (
          <option value="">No datasets uploaded yet</option>
        ) : (
          datasets.map((ds) => (
            <option key={ds.id} value={ds.id}>
              {ds.name} ({ds.row_count.toLocaleString()} rows × {ds.column_count} cols)
            </option>
          ))
        )}
      </select>
    </div>
  );
}
