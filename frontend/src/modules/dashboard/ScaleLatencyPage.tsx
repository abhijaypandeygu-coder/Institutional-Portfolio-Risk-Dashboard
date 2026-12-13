import React, { useEffect, useState } from 'react';
import { Gauge, Layers, Clock, Zap, AlertTriangle } from 'lucide-react';

interface CapacityOverview {
  workload_profiles: number;
  capacity_targets: number;
  targets_warning_or_critical: number;
  freshness_policies: number;
  benchmarks_executed: number;
  performance_regressions: number;
}

interface CapacityTargetItem {
  target_id: string;
  target_name: string;
  dimension: string;
  configured_target: number;
  tested_capacity: number | null;
  current_utilization: number;
  unit: string;
  status: string;
}

interface BenchmarkItem {
  benchmark_id: string;
  workflow_name: string;
  workload_profile: string;
  iterations: number;
  ops_per_sec: number;
  p50_ms: number;
  p95_ms: number;
  p99_ms: number;
  regression_detected: boolean;
}

export const ScaleLatencyPage: React.FC = () => {
  const [overview, setOverview] = useState<CapacityOverview | null>(null);
  const [targets, setTargets] = useState<CapacityTargetItem[]>([]);
  const [benchmarks, setBenchmarks] = useState<BenchmarkItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const loadScale = async () => {
      setLoading(true);
      setError(null);
      try {
        const [ovRes, tgtRes, bmkRes] = await Promise.all([
          fetch('/api/v1/capacity/overview'),
          fetch('/api/v1/capacity/targets'),
          fetch('/api/v1/performance/benchmarks'),
        ]);
        if (!ovRes.ok || !tgtRes.ok || !bmkRes.ok) {
          throw new Error('Failed to load scale and latency telemetry');
        }
        const [ovData, tgtData, bmkData] = await Promise.all([
          ovRes.json(),
          tgtRes.json(),
          bmkRes.json(),
        ]);
        if (active) {
          setOverview(ovData);
          setTargets(Array.isArray(tgtData) ? tgtData : []);
          setBenchmarks(Array.isArray(bmkData) ? bmkData : []);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to fetch scale telemetry');
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };
    loadScale();
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-100 flex items-center gap-2">
          <Gauge className="h-6 w-6 text-sky-400" aria-hidden="true" />
          Scale, Capacity &amp; Latency Management (M30 / M28 / M29)
        </h1>
        <p className="text-sm text-slate-400">
          Configured targets vs tested capacity vs live utilization, per-category freshness policies, concurrency back-pressure, and p50/p95/p99 benchmark regression tracking.
        </p>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-8 text-center text-sm text-slate-400">
          Loading scale and latency workspace...
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Capacity Targets / Profiles</span>
                <Layers className="h-4 w-4 text-sky-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.capacity_targets ?? 0} / {overview?.workload_profiles ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Configured scale dimensions</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Warning / Critical Targets</span>
                <AlertTriangle className="h-4 w-4 text-amber-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.targets_warning_or_critical ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Approaching capacity thresholds</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Freshness Policies</span>
                <Clock className="h-4 w-4 text-emerald-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.freshness_policies ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Per-category staleness rules</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Benchmarks / Regressions</span>
                <Zap className="h-4 w-4 text-violet-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.benchmarks_executed ?? 0} / {overview?.performance_regressions ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Measured p50/p95/p99 runs</p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
                <h2 className="text-sm font-semibold text-slate-100">Configured Target vs Tested Capacity</h2>
                <span className="text-xs text-slate-400">{targets.length} targets</span>
              </div>
              {targets.length === 0 ? (
                <div className="p-6 text-center text-sm text-slate-500">No capacity targets configured yet.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                      <tr>
                        <th className="px-4 py-3">Dimension</th>
                        <th className="px-4 py-3">Target</th>
                        <th className="px-4 py-3">Tested</th>
                        <th className="px-4 py-3">Current</th>
                        <th className="px-4 py-3">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {targets.map((t) => (
                        <tr key={t.target_id} className="hover:bg-slate-800/30">
                          <td className="px-4 py-3 font-medium text-slate-200">{t.target_name}</td>
                          <td className="px-4 py-3 tabular-nums text-slate-300">{t.configured_target}</td>
                          <td className="px-4 py-3 tabular-nums text-slate-400">
                            {t.tested_capacity ?? 'Not benchmarked'}
                          </td>
                          <td className="px-4 py-3 tabular-nums text-slate-200">{t.current_utilization}</td>
                          <td className="px-4 py-3 text-slate-300">{t.status}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
                <h2 className="text-sm font-semibold text-slate-100">Measured Benchmark Runs</h2>
                <span className="text-xs text-slate-400">{benchmarks.length} runs</span>
              </div>
              {benchmarks.length === 0 ? (
                <div className="p-6 text-center text-sm text-slate-500">No benchmark runs recorded yet.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                      <tr>
                        <th className="px-4 py-3">Workflow</th>
                        <th className="px-4 py-3">Ops/sec</th>
                        <th className="px-4 py-3">p95 / p99 (ms)</th>
                        <th className="px-4 py-3">Regression</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {benchmarks.map((b) => (
                        <tr key={b.benchmark_id} className="hover:bg-slate-800/30">
                          <td className="px-4 py-3 font-medium text-slate-200">{b.workflow_name}</td>
                          <td className="px-4 py-3 tabular-nums text-slate-300">{b.ops_per_sec}</td>
                          <td className="px-4 py-3 tabular-nums text-slate-400">
                            {b.p95_ms} / {b.p99_ms}
                          </td>
                          <td className="px-4 py-3 text-slate-300">
                            {b.regression_detected ? 'REGRESSION' : 'OK'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
};
