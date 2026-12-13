import React, { useEffect, useState } from 'react';
import { ShieldCheck, AlertTriangle, GitCompare, FileCheck2, CheckCircle2 } from 'lucide-react';

export const DataQualityPage: React.FC = () => {
  const [rules, setRules] = useState<any[]>([]);
  const [breaks, setBreaks] = useState<any[]>([]);
  const [conflicts, setConflicts] = useState<any[]>([]);
  const [overrides, setOverrides] = useState<any[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const [rRes, bRes, cRes, oRes] = await Promise.all([
          fetch('/api/v1/data-quality/rules'),
          fetch('/api/v1/reconciliation/breaks'),
          fetch('/api/v1/data-quality/source-conflicts'),
          fetch('/api/v1/data-quality/overrides'),
        ]);
        if (!rRes.ok || !bRes.ok || !cRes.ok || !oRes.ok) {
          throw new Error('Failed to load M03 data quality & reconciliation status');
        }
        if (active) {
          setRules(await rRes.json());
          setBreaks(await bRes.json());
          setConflicts(await cRes.json());
          setOverrides(await oRes.json());
        }
      } catch (err: any) {
        if (active) setError(err?.message || 'Unable to load data quality dashboard');
      } finally {
        if (active) setLoading(false);
      }
    };
    load();
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-white flex items-center gap-2">
          <ShieldCheck className="w-5 h-5 text-cyan-400" />
          M03 Data Quality, Validation & Reconciliation
        </h2>
        <p className="text-sm text-slate-400 mt-1">
          Rules Registry, Source-of-Truth Conflicts, Position/Cash/Trade/NAV Breaks & Controlled Overrides
        </p>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-3">
          <div className="text-xs text-slate-400">Active DQ Rules</div>
          <div className="text-2xl font-semibold text-white mt-1">{rules.length}</div>
        </div>
        <div className="bg-slate-900/70 border border-rose-500/20 rounded-xl p-3">
          <div className="text-xs text-rose-400">Reconciliation Breaks</div>
          <div className="text-2xl font-semibold text-rose-300 mt-1">{breaks.length}</div>
        </div>
        <div className="bg-slate-900/70 border border-amber-500/20 rounded-xl p-3">
          <div className="text-xs text-amber-400">Source Conflicts</div>
          <div className="text-2xl font-semibold text-amber-300 mt-1">{conflicts.length}</div>
        </div>
        <div className="bg-slate-900/70 border border-cyan-500/20 rounded-xl p-3">
          <div className="text-xs text-cyan-400">Data Overrides</div>
          <div className="text-2xl font-semibold text-cyan-300 mt-1">{overrides.length}</div>
        </div>
      </div>

      {error && (
        <div className="bg-rose-500/10 border border-rose-500/30 text-rose-300 rounded-xl p-4 text-sm">
          {error}
        </div>
      )}

      {loading ? (
        <div className="text-sm text-slate-400 py-8 text-center">Loading data quality controls...</div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-5 space-y-3">
            <h3 className="font-semibold text-white flex items-center gap-2">
              <GitCompare className="w-4 h-4 text-rose-400" />
              Reconciliation Breaks (Positions, Cash, Trades, NAV, CA)
            </h3>
            {breaks.length === 0 ? (
              <p className="text-xs text-emerald-300 flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4" /> All reconciled runs matched within tolerance.
              </p>
            ) : (
              <div className="space-y-2 text-xs">
                {breaks.map((b) => (
                  <div key={b.run_id} className="bg-slate-950/60 border border-rose-500/30 rounded-lg p-3">
                    <div className="flex justify-between font-medium text-white">
                      <span>{b.reconciliation_type} · {b.portfolio_id}</span>
                      <span className="text-rose-400">{b.break_count} break(s)</span>
                    </div>
                    <div className="text-slate-400 mt-0.5">
                      Source: {b.external_source} · Date: {b.effective_date}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-5 space-y-3">
            <h3 className="font-semibold text-white flex items-center gap-2">
              <FileCheck2 className="w-4 h-4 text-cyan-400" />
              Controlled Data Overrides (Source Preserved)
            </h3>
            {overrides.length === 0 ? (
              <p className="text-xs text-slate-400">No data overrides recorded.</p>
            ) : (
              <div className="space-y-2 text-xs">
                {overrides.map((o) => (
                  <div key={o.override_id} className="bg-slate-950/60 border border-slate-800 rounded-lg p-3 space-y-1">
                    <div className="flex justify-between">
                      <span className="font-medium text-white">{o.dataset_name} · {o.field_name}</span>
                      <span className="px-2 py-0.5 rounded bg-cyan-500/15 text-cyan-300">{o.status}</span>
                    </div>
                    <div className="text-slate-400">
                      Original: <span className="text-slate-300">{o.original_value}</span> → Proposed: <span className="text-emerald-300">{o.proposed_value}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-slate-900/70 border border-slate-800 rounded-xl p-5 space-y-3 lg:col-span-2">
            <h3 className="font-semibold text-white flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-amber-400" />
              Source-of-Truth Conflicts
            </h3>
            {conflicts.length === 0 ? (
              <p className="text-xs text-slate-400">No cross-provider source conflicts detected.</p>
            ) : (
              <div className="space-y-2 text-xs">
                {conflicts.map((c) => (
                  <div key={c.conflict_id} className="bg-slate-950/60 border border-amber-500/30 rounded-lg p-3">
                    <div className="font-medium text-white">
                      {c.dataset_name} · {c.field_name} {c.instrument_id ? `(${c.instrument_id})` : ''}
                    </div>
                    <div className="text-amber-300 mt-0.5">{c.conflict_reason}</div>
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
