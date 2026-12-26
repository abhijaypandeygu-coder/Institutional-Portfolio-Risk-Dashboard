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
          fetch('/api/v1/reconciliation/m03-breaks'),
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
        <h2 className="text-xl font-semibold text-slate-900 flex items-center gap-2">
          <ShieldCheck className="w-5 h-5 text-cyan-600" />
          M03 Data Quality, Validation &amp; Reconciliation
        </h2>
        <p className="text-sm text-slate-500 mt-1">
          Rules Registry, Source-of-Truth Conflicts, Position/Cash/Trade/NAV Breaks &amp; Controlled Overrides
        </p>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-sm">
          <div className="text-xs font-medium text-slate-500">Active DQ Rules</div>
          <div className="text-2xl font-semibold text-slate-900 mt-1">{rules.length}</div>
        </div>
        <div className="bg-white border border-rose-200 rounded-xl p-4 shadow-sm">
          <div className="text-xs font-medium text-rose-700">Reconciliation Breaks</div>
          <div className="text-2xl font-semibold text-rose-600 mt-1">{breaks.length}</div>
        </div>
        <div className="bg-white border border-amber-200 rounded-xl p-4 shadow-sm">
          <div className="text-xs font-medium text-amber-700">Source Conflicts</div>
          <div className="text-2xl font-semibold text-amber-600 mt-1">{conflicts.length}</div>
        </div>
        <div className="bg-white border border-cyan-200 rounded-xl p-4 shadow-sm">
          <div className="text-xs font-medium text-cyan-700">Data Overrides</div>
          <div className="text-2xl font-semibold text-cyan-600 mt-1">{overrides.length}</div>
        </div>
      </div>

      {error && (
        <div className="bg-rose-50 border border-rose-200 text-rose-700 rounded-xl p-4 text-sm">
          {error}
        </div>
      )}

      {loading ? (
        <div className="text-sm text-slate-500 py-8 text-center">Loading data quality controls...</div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-3">
            <h3 className="font-semibold text-slate-900 flex items-center gap-2">
              <GitCompare className="w-4 h-4 text-rose-600" />
              Reconciliation Breaks (Positions, Cash, Trades, NAV, CA)
            </h3>
            {breaks.length === 0 ? (
              <p className="text-xs text-emerald-700 flex items-center gap-1.5 font-medium">
                <CheckCircle2 className="w-4 h-4" /> All reconciled runs matched within tolerance.
              </p>
            ) : (
              <div className="space-y-2 text-xs">
                {breaks.map((b) => (
                  <div key={b.run_id} className="bg-rose-50/50 border border-rose-200 rounded-lg p-3">
                    <div className="flex justify-between font-medium text-slate-900">
                      <span>{b.reconciliation_type} · {b.portfolio_id}</span>
                      <span className="text-rose-700 font-semibold">{b.break_count} break(s)</span>
                    </div>
                    <div className="text-slate-500 mt-0.5">
                      Source: {b.external_source} · Date: {b.effective_date}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-3">
            <h3 className="font-semibold text-slate-900 flex items-center gap-2">
              <FileCheck2 className="w-4 h-4 text-cyan-600" />
              Controlled Data Overrides (Source Preserved)
            </h3>
            {overrides.length === 0 ? (
              <p className="text-xs text-slate-500">No data overrides recorded.</p>
            ) : (
              <div className="space-y-2 text-xs">
                {overrides.map((o) => (
                  <div key={o.override_id} className="bg-slate-50 border border-slate-200 rounded-lg p-3 space-y-1">
                    <div className="flex justify-between">
                      <span className="font-medium text-slate-900">{o.dataset_name} · {o.field_name}</span>
                      <span className="px-2 py-0.5 rounded bg-cyan-50 text-cyan-700 border border-cyan-200 font-medium">{o.status}</span>
                    </div>
                    <div className="text-slate-500">
                      Original: <span className="text-slate-700">{o.original_value}</span> → Proposed: <span className="text-emerald-700 font-medium">{o.proposed_value}</span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-3 lg:col-span-2">
            <h3 className="font-semibold text-slate-900 flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-amber-600" />
              Source-of-Truth Conflicts
            </h3>
            {conflicts.length === 0 ? (
              <p className="text-xs text-slate-500">No cross-provider source conflicts detected.</p>
            ) : (
              <div className="space-y-2 text-xs">
                {conflicts.map((c) => (
                  <div key={c.conflict_id} className="bg-amber-50/60 border border-amber-200 rounded-lg p-3">
                    <div className="font-medium text-slate-900">
                      {c.dataset_name} · {c.field_name} {c.instrument_id ? `(${c.instrument_id})` : ''}
                    </div>
                    <div className="text-amber-700 mt-0.5">{c.conflict_reason}</div>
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
