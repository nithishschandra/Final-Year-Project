import { FormEvent, useEffect, useState } from 'react';
import { Bot, Send } from 'lucide-react';
import { ChartRenderer } from '../components/charts/ChartRenderer';
import { DatasetSelector } from '../components/common/DatasetSelector';
import { cognivizApi } from '../services/cognivizService';
import { useAuthStore } from '../stores/authStore';
import type { NLQueryResult } from '../types';

const EXAMPLE_PROMPTS = [
  'Show monthly revenue trends.',
  'Which region has the highest sales?',
  'Find the top five products.',
  'Compare revenue across different categories.',
  'Identify unusual patterns.',
  "Predict next month's sales.",
];

export default function AIAnalyticsChatPage() {
  const activeWorkspaceId = useAuthStore((s) => s.activeWorkspaceId);
  const [datasetId, setDatasetId] = useState('');
  const [question, setQuestion] = useState('');
  const [history, setHistory] = useState<NLQueryResult[]>([]);
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!activeWorkspaceId) return;
    cognivizApi
      .listNLHistory(activeWorkspaceId, datasetId || undefined)
      .then(setHistory)
      .catch(() => {});
  }, [activeWorkspaceId, datasetId]);

  const submitQuestion = async (q: string) => {
    if (!datasetId || !q.trim()) return;
    setAsking(true);
    setError(null);
    try {
      const res = await cognivizApi.askNaturalLanguage(
        datasetId,
        q,
        activeWorkspaceId ?? undefined,
      );
      setHistory((prev) => [res, ...prev]);
      setQuestion('');
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setAsking(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    submitQuestion(question);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">AI Natural Language Analytics</h1>
        <p className="text-sm text-slate-400">
          Ask business questions in plain English. Executed via validated read-only analytical plans with deterministic or LLM intelligence.
        </p>
      </div>

      <div className="rounded-xl border border-surface-700 bg-surface-900 p-5 space-y-4">
        <div className="max-w-md">
          <DatasetSelector value={datasetId} onChange={(id) => setDatasetId(id)} />
        </div>

        <div className="flex flex-wrap gap-2">
          {EXAMPLE_PROMPTS.map((prompt) => (
            <button
              key={prompt}
              type="button"
              onClick={() => submitQuestion(prompt)}
              disabled={!datasetId || asking}
              className="rounded-full border border-surface-700 bg-surface-800 px-3 py-1 text-xs text-slate-300 hover:border-accent hover:text-white disabled:opacity-40"
            >
              {prompt}
            </button>
          ))}
        </div>

        <form onSubmit={handleSubmit} className="flex gap-2">
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a question about your dataset..."
            className="flex-1 rounded-lg border border-surface-700 bg-surface-800 px-4 py-2.5 text-sm text-white focus:border-accent focus:outline-none"
          />
          <button
            type="submit"
            disabled={!datasetId || asking || !question.trim()}
            className="inline-flex items-center gap-2 rounded-lg bg-accent px-5 py-2.5 text-sm font-semibold text-white hover:opacity-90 disabled:opacity-40"
          >
            <Send className="h-4 w-4" />
            {asking ? 'Analyzing...' : 'Ask'}
          </button>
        </form>
        {error && <p className="text-xs text-rose-400">{error}</p>}
      </div>

      <div className="space-y-4">
        {history.map((item) => (
          <div key={item.id} className="rounded-xl border border-surface-700 bg-surface-900 p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Bot className="h-4 w-4 text-accent" />
                <span className="font-medium text-white">{item.question}</span>
              </div>
              <div className="flex items-center gap-2 text-[11px]">
                <span className="rounded bg-surface-800 px-2 py-0.5 text-accent">
                  intent: {item.intent}
                </span>
                <span className="rounded bg-surface-800 px-2 py-0.5 text-slate-400">
                  engine: {item.provider_used}
                </span>
              </div>
            </div>

            <p className="rounded-lg bg-surface-800/70 p-3.5 text-sm text-slate-200">
              {item.answer_summary}
            </p>

            {item.chart_spec?.data && item.chart_spec.chart_type && (
              <div className="rounded-lg border border-surface-700 bg-surface-950/60 p-3">
                <ChartRenderer
                  chartType={item.chart_spec.chart_type}
                  data={item.chart_spec.data}
                  height={280}
                  title={item.chart_spec.title}
                />
              </div>
            )}

            {item.result_payload.rows && item.result_payload.rows.length > 0 && (
              <div className="overflow-x-auto rounded-lg border border-surface-700">
                <table className="min-w-full divide-y divide-surface-700 text-xs">
                  <thead className="bg-surface-800">
                    <tr>
                      {Object.keys(item.result_payload.rows[0]).map((k) => (
                        <th key={k} className="px-3 py-2 text-left text-slate-300">
                          {k}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-surface-800">
                    {item.result_payload.rows.slice(0, 10).map((row, rIdx) => (
                      <tr key={rIdx}>
                        {Object.keys(item.result_payload.rows![0]).map((k) => (
                          <td key={k} className="px-3 py-1.5 text-slate-300">
                            {row[k] == null ? 'null' : String(row[k])}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
