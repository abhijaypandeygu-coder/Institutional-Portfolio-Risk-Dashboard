import React, { useEffect, useState } from 'react';
import { GitMerge, AlertTriangle, CheckCircle2, FileCheck2, ShieldAlert } from 'lucide-react';

interface ReconOverview {
  total_control_total_runs: number;
  runs_with_breaks: number;
  open_exceptions: number;
  signed_off_runs: number;
}

interface ControlTotalItem {
  run_id: string;
  category: string;
  portfolio_id: string;
  currency: string;
  expected_value: number | null;
  actual_value: number | null;
  difference: number | null;
  status: string;
}

interface ReconExceptionItem {
  exception_id: string;
  run_id: string;
  category: string;
  severity: string;
  routed_module: string;
  assigned_owner: string;
  status: string;
}

export const ReconciliationTotalsPage: React.FC = () => {
  const [overview, setOverview] = useState<ReconOverview | null>(null);
  const [totals, setTotals] = useState<ControlTotalItem[]>([]);
  const [exceptions, setExceptions] = useState<ReconExceptionItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const loadRecon = async () => {
      setLoading(true);
      setError(null);
      try {
        const [ovRes, totRes, excRes] = await Promise.all([
          fetch('/api/v1/reconciliations/overview'),
          fetch('/api/v1/reconciliations/financial-totals'),
          fetch('/api/v1/reconciliations/exceptions'),
        ]);
        if (!ovRes.ok || !totRes.ok || !excRes.ok) {
          throw new Error('Failed to load reconciliation and control totals');
        }
        const [ovData, totData, excData] = await Promise.all([
          ovRes.json(),
          totRes.json(),
          excRes.json(),
        ]);
        if (active) {
          setOverview(ovData);
          setTotals(Array.isArray(totData) ? totData : []);
          setExceptions(Array.isArray(excData) ? excData : []);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to fetch reconciliation data');
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };
    loadRecon();
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-100 flex items-center gap-2">
          <GitMerge className="h-6 w-6 text-sky-400" aria-hidden="true" />
          Reconciliation &amp; Control Totals (M03)
        </h1>
        <p className="text-sm text-slate-400">
          Position &amp; cash roll-forwards, NAV &amp; P&amp;L bridges, source-to-calculation totals, automated exception routing, and SOD-governed sign-offs.
        </p>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-8 text-center text-sm text-slate-400">
          Loading reconciliation control totals...
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Control Total Runs</span>
                <FileCheck2 className="h-4 w-4 text-sky-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.total_control_total_runs ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Roll-forwards &amp; bridges</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Runs with Breaks</span>
                <AlertTriangle className="h-4 w-4 text-amber-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.runs_with_breaks ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Unexplained discrepancies</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Open Exceptions</span>
                <ShieldAlert className="h-4 w-4 text-rose-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.open_exceptions ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Routed to owning modules</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Signed-Off Runs</span>
                <CheckCircle2 className="h-4 w-4 text-emerald-400" aria-hidden="true" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.signed_off_runs ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">SOD-certified closures</p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
                <h2 className="text-sm font-semibold text-slate-100">Expected vs Actual Control Totals</h2>
                <span className="text-xs text-slate-400">{totals.length} runs</span>
              </div>
              {totals.length === 0 ? (
                <div className="p-6 text-center text-sm text-slate-500">No control totals recorded yet.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                      <tr>
                        <th className="px-4 py-3">Category</th>
                        <th className="px-4 py-3">Expected</th>
                        <th className="px-4 py-3">Actual</th>
                        <th className="px-4 py-3">Diff</th>
                        <th className="px-4 py-3">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {totals.map((t) => (
                        <tr key={t.run_id} className="hover:bg-slate-800/30">
                          <td className="px-4 py-3 font-medium text-slate-200">{t.category}</td>
                          <td className="px-4 py-3 tabular-nums text-slate-300">
                            {t.expected_value !== null ? t.expected_value.toLocaleString() : 'Missing'}
                          </td>
                          <td className="px-4 py-3 tabular-nums text-slate-300">
                            {t.actual_value !== null ? t.actual_value.toLocaleString() : 'Missing'}
                          </td>
                          <td className="px-4 py-3 tabular-nums text-amber-300">
                            {t.difference !== null ? t.difference.toLocaleString() : '—'}
                          </td>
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
                <h2 className="text-sm font-semibold text-slate-100">Routed Reconciliation Exceptions</h2>
                <span className="text-xs text-slate-400">{exceptions.length} exceptions</span>
              </div>
              {exceptions.length === 0 ? (
                <div className="p-6 text-center text-sm text-slate-500">No reconciliation exceptions open.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                      <tr>
                        <th className="px-4 py-3">Category</th>
                        <th className="px-4 py-3">Routed Module</th>
                        <th className="px-4 py-3">Severity</th>
                        <th className="px-4 py-3">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {exceptions.map((e) => (
                        <tr key={e.exception_id} className="hover:bg-slate-800/30">
                          <td className="px-4 py-3 font-medium text-slate-200">{e.category}</td>
                          <td className="px-4 py-3 font-mono text-xs text-sky-300">{e.routed_module}</td>
                          <td className="px-4 py-3 text-rose-300">{e.severity}</td>
                          <td className="px-4 py-3 text-slate-300">{e.status}</td>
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
