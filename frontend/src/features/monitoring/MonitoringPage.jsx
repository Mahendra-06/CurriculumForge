import { useQuery } from "@tanstack/react-query";
import { Activity, Cpu, ExternalLink, RefreshCw, Zap } from "lucide-react";
import { apiFetch } from "../../api/client";

export function MonitoringPage() {
  const { data, isLoading, refetch, isFetching } = useQuery({
    queryKey: ["monitoring-summary"],
    queryFn: () => apiFetch("/monitoring/summary"),
    refetchInterval: 10000,
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Monitoring &amp; Experiment Tracking</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Live generation telemetry, Prometheus metrics, and MLflow experiment tracking.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <a
            href="http://127.0.0.1:5000"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            MLflow UI
          </a>
          <a
            href="http://127.0.0.1:8000/metrics"
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            Prometheus /metrics
          </a>
          <button
            type="button"
            onClick={() => refetch()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isFetching ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </div>

      {isLoading || !data ? (
        <div className="grid gap-4 sm:grid-cols-4">
          {[1, 2, 3, 4].map((n) => (
            <div key={n} className="h-28 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800" />
          ))}
        </div>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center justify-between text-xs text-slate-500">
                <span>Total Generation Runs</span>
                <Activity className="h-4 w-4 text-indigo-600" />
              </div>
              <div className="mt-2 text-2xl font-bold">{data.total_runs}</div>
              <div className="mt-1 text-xs text-slate-500">
                {data.completed_runs} completed · {data.failed_runs} failed
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center justify-between text-xs text-slate-500">
                <span>Success Rate</span>
                <Zap className="h-4 w-4 text-emerald-600" />
              </div>
              <div className="mt-2 text-2xl font-bold">{data.success_rate_pct}%</div>
              <div className="mt-1 text-xs text-slate-500">
                Avg latency: {(data.avg_latency_ms / 1000).toFixed(1)}s
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center justify-between text-xs text-slate-500">
                <span>Groq Tokens Used</span>
                <Cpu className="h-4 w-4 text-amber-600" />
              </div>
              <div className="mt-2 text-2xl font-bold">
                {(data.total_tokens_in + data.total_tokens_out).toLocaleString()}
              </div>
              <div className="mt-1 text-xs text-slate-500">
                {data.total_tokens_in.toLocaleString()} in · {data.total_tokens_out.toLocaleString()} out
              </div>
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <div className="text-xs text-slate-500">MLflow Experiment</div>
              <div className="mt-2 text-lg font-bold truncate">{data.mlflow_experiment}</div>
              <div className="mt-1 text-xs text-slate-500 truncate">{data.mlflow_tracking_uri}</div>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="font-semibold mb-3">Recent Generation Runs</h2>
            {data.recent_runs.length === 0 ? (
              <p className="text-sm text-slate-500">No generation runs recorded yet.</p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 text-slate-500 dark:border-slate-800">
                    <tr>
                      <th className="py-2 pr-4">Run ID</th>
                      <th className="py-2 pr-4">Stage</th>
                      <th className="py-2 pr-4">Status</th>
                      <th className="py-2 pr-4">Tokens (In / Out)</th>
                      <th className="py-2 pr-4">Latency</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {data.recent_runs.map((r) => (
                      <tr key={r.id}>
                        <td className="py-2 pr-4 font-mono">{r.id.slice(0, 8)}</td>
                        <td className="py-2 pr-4">{r.stage}</td>
                        <td className="py-2 pr-4 capitalize">{r.status}</td>
                        <td className="py-2 pr-4">
                          {r.tokens_in} / {r.tokens_out}
                        </td>
                        <td className="py-2 pr-4">{(r.latency_ms / 1000).toFixed(1)}s</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
