import { useEffect, useState } from 'react';
import { AlertTriangle, CheckCircle2, Sparkles, TrendingDown, TrendingUp } from 'lucide-react';
import { DatasetSelector } from '../components/common/DatasetSelector';
import { cognivizApi } from '../services/cognivizService';
import type { DatasetInsights } from '../types';

export default function AIInsightsPage() {
  const [datasetId, setDatasetId] = useState('');
  const [insights, setInsights] = useState<DatasetInsights | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!datasetId) return;
    setLoading(true);
    cognivizApi
      .getInsights(datasetId)
      .then(setInsights)
      .catch(() => setInsights(null))
      .finally(() => setLoading(false));
  }, [datasetId]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">AI Insights Engine</h1>
        <p className="text-sm text-slate-400">
          Automated statistical findings, growth/decline trends, correlations, anomalies, and grounded business recommendations.
        </p>
      </div>

      <div className="rounded-xl border border-surface-700 bg-surface-900 p-5">
        <div className="max-w-md">
          <DatasetSelector value={datasetId} onChange={(id) => setDatasetId(id)} />
        </div>
      </div>

      {loading && <div className="text-sm text-slate-400">Computing analytical insights...</div>}

      {insights && !loading && (
        <div className="space-y-6">
          <div className="rounded-xl border border-accent/30 bg-accent/10 p-5">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-accent">
              <Sparkles className="h-4 w-4" /> Executive Analytical Summary
            </div>
            <p className="mt-2 text-sm leading-relaxed text-slate-100">
              {insights.executive_summary}
            </p>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {insights.findings.map((f, idx) => (
              <div
                key={idx}
                className="rounded-xl border border-surface-700 bg-surface-900 p-4 space-y-1.5"
              >
                <div className="flex items-center gap-2">
                  {f.category === 'growth_trend' ? (
                    <TrendingUp className="h-4 w-4 text-emerald-400" />
                  ) : f.category === 'declining_trend' ? (
                    <TrendingDown className="h-4 w-4 text-rose-400" />
                  ) : f.severity === 'warning' ? (
                    <AlertTriangle className="h-4 w-4 text-amber-400" />
                  ) : (
                    <CheckCircle2 className="h-4 w-4 text-accent" />
                  )}
                  <span className="text-sm font-semibold text-white">{f.title}</span>
                </div>
                <p className="text-xs text-slate-400">{f.detail}</p>
              </div>
            ))}
          </div>

          {insights.anomalies.length > 0 && (
            <section className="rounded-xl border border-surface-700 bg-surface-900 p-5 space-y-3">
              <h2 className="text-sm font-semibold text-white">Anomaly Observations</h2>
              <div className="space-y-2">
                {insights.anomalies.map((anom, i) => (
                  <div key={i} className="rounded-lg border border-surface-700 bg-surface-800/50 p-3 text-xs text-slate-300">
                    {String(anom.explanation)}
                  </div>
                ))}
              </div>
            </section>
          )}

          <section className="rounded-xl border border-surface-700 bg-surface-900 p-5 space-y-2.5">
            <h2 className="text-sm font-semibold text-white">Actionable Recommendations</h2>
            <ul className="space-y-2 text-sm text-slate-300">
              {insights.recommendations.map((rec, i) => (
                <li key={i} className="flex items-start gap-2">
                  <span className="mt-1 h-1.5 w-1.5 rounded-full bg-accent shrink-0" />
                  <span>{rec}</span>
                </li>
              ))}
            </ul>
          </section>
        </div>
      )}
    </div>
  );
}
