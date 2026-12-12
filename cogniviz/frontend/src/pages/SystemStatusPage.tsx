import { useEffect, useState } from 'react';
import { StatusBadge, type BadgeTone } from '../components/common/StatusBadge';
import { fetchHealth } from '../services/systemService';
import type { HealthResponse } from '../types/system';

function toneFor(value: string): BadgeTone {
  if (value === 'ok' || value === 'connected') return 'success';
  if (value === 'degraded') return 'warning';
  return 'danger';
}

export default function SystemStatusPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchHealth()
      .then(setHealth)
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <main className="mx-auto max-w-2xl p-8">
      <h1 className="text-2xl font-semibold text-white">Cogniviz</h1>
      <p className="mt-1 text-sm text-slate-400">Phase 1 – Foundation check</p>

      <section className="mt-8 rounded-xl border border-surface-700 bg-surface-900 p-6">
        <h2 className="text-sm font-medium uppercase tracking-wide text-slate-400">
          Backend connection
        </h2>

        {loading && <p className="mt-4 text-slate-400">Checking backend…</p>}

        {error && (
          <div className="mt-4 space-y-2">
            <StatusBadge label="Backend unreachable" tone="danger" />
            <p className="text-sm text-slate-400">{error}</p>
            <p className="text-sm text-slate-500">
              Make sure the FastAPI server is running on port 8000.
            </p>
          </div>
        )}

        {health && (
          <dl className="mt-4 grid grid-cols-2 gap-4 text-sm">
            <dt className="text-slate-400">API status</dt>
            <dd>
              <StatusBadge label={health.status} tone={toneFor(health.status)} />
            </dd>

            <dt className="text-slate-400">Database</dt>
            <dd>
              <StatusBadge label={health.database} tone={toneFor(health.database)} />
            </dd>

            <dt className="text-slate-400">Application</dt>
            <dd className="text-slate-200">{health.app}</dd>

            <dt className="text-slate-400">Environment</dt>
            <dd className="text-slate-200">{health.environment}</dd>
          </dl>
        )}
      </section>
    </main>
  );
}
