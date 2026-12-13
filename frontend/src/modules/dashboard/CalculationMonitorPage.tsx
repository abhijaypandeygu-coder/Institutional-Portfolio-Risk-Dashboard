import React, { useEffect, useState } from 'react';
import { Cpu, CheckCircle2, AlertTriangle, XCircle, Clock, Layers } from 'lucide-react';

export const CalculationMonitorPage: React.FC = () => {
  const [runs, setRuns] = useState<any[]>([]);
  const [definitions, setDefinitions] = useState<any[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const [runsRes, defsRes] = await Promise.all([
          fetch('/api/v1/calculations'),
          fetch('/api/v1/calculations/definitions'),
        ]);
        if (!runsRes.ok || !defsRes.ok) {
          throw new Error('Failed to load M20 calculation monitor data');
        }
        if (active) {
          setRuns(await runsRes.json());
          setDefinitions(await defsRes.json());
        }
      } catch (err: any) {
        if (active) setError(err?.message || 'Unable to load calculation runs');
      } finally {
        if (active) setLoading(false);
      }
    };
    load();
    return () => {
      active = false;
    };
  }, []);

  const completed = runs.filter((r) => r.status === 'COMPLETED').length;
  const warnings = runs.filter((r) => r.status === 'COMPLETED_WITH_WARNINGS').length;
  const failed = runs.filter((r) => r.status === 'FAILED').length;
  const stale = runs.filter((r) => r.status === 'STALE').length;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-white flex items-center gap-2">
          <Cpu className="w-5 h-5 text-cyan-400" />
          M20 Calculation Engine & Reproducibility Monitor
        </h2>
        <p className="text-sm text-slate-400 mt-1">
          Batch & Intraday Orchestration, DAG Dependencies, Immutable Snapshots & Walk-Forward Backtesting
        </p>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
        <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-3">
          <div className="text-xs text-slate-400">Total Runs</div>
          <div className="text-2xl font-semibold text-white mt-1">{runs.length}</div>
        </div>
        <div className="bg-slate-900/70 border border-emerald-500/20 rounded-xl p-3">
          <div className="text-xs text-emerald-400 flex items-center gap-1"><CheckCircle2 className="w-3.5 h-3.5" /> Completed</div>
          <div className="text-2xl font-semibold text-emerald-300 mt-1">{completed}</div>
        </div>
        <div className="bg-slate-900/70 border border-amber-500/20 rounded-xl p-3">
          <div className="text-xs text-amber-400 flex items-center gap-1"><AlertTriangle className="w-3.5 h-3.5" /> Warnings</div>
          <div className="text-2xl font-semibold text-amber-300 mt-1">{warnings}</div>
        </div>
        <div className="bg-slate-900/70 border border-orange-500/20 rounded-xl p-3">
          <div className="text-xs text-orange-400 flex items-center gap-1"><Clock className="w-3.5 h-3.5" /> Stale</div>
          <div className="text-2xl font-semibold text-orange-300 mt-1">{stale}</div>
        </div>
        <div className="bg-slate-900/70 border border-rose-500/20 rounded-xl p-3">
          <div className="text-xs text-rose-400 flex items-center gap-1"><XCircle className="w-3.5 h-3.5" /> Failed</div>
          <div className="text-2xl font-semibold text-rose-300 mt-1">{failed}</div>
        </div>
      </div>

      {error && (
        <div className="bg-rose-500/10 border border-rose-500/30 text-rose-300 rounded-xl p-4 text-sm">
          {error}
        </div>
      )}

      {loading ? (
        <div className="text-sm text-slate-400 py-8 text-center">Loading calculation runs...</div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 bg-slate-900/70 border border-slate-800 rounded-xl p-5 space-y-3">
            <h3 className="font-semibold text-white">Recent Calculation Jobs</h3>
            {runs.length === 0 ? (
              <p className="text-xs text-slate-400">No calculation runs recorded yet.</p>
            ) : (
              <div className="space-y-2 text-xs">
                {runs.map((r) => (
                  <div key={r.run_id} className="bg-slate-950/60 border border-slate-800 rounded-lg p-3 flex justify-between items-center">
                    <div>
                      <div className="font-medium text-white">{r.run_id} · {r.calculation_type}</div>
                      <div className="text-slate-400 mt-0.5">
                        Mode: {r.execution_mode} · Model: v{r.model_version} · Attempt #{r.attempt_number}
                        {r.duration_ms != null ? ` · ${r.duration_ms}ms` : ''}
                      </div>
                    </div>
                    <span className="px-2 py-0.5 rounded bg-slate-800 text-cyan-300 font-mono">
                      {r.status}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-5 space-y-3">
            <h3 className="font-semibold text-white flex items-center gap-2">
              <Layers className="w-4 h-4 text-cyan-400" />
              M20.01 Calculation Registry
            </h3>
            {definitions.length === 0 ? (
              <p className="text-xs text-slate-400">No calculation contracts registered yet.</p>
            ) : (
              <div className="space-y-2 text-xs">
                {definitions.map((d) => (
                  <div key={d.calculation_type} className="bg-slate-950/60 border border-slate-800 rounded-lg p-3">
                    <div className="font-medium text-white">{d.calculation_type} ({d.owner_module})</div>
                    <div className="text-slate-400 mt-0.5">{d.description}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
