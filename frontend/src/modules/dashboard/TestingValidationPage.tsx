import React, { useEffect, useState } from 'react';
import { CheckCircle2, FileCheck2, GitCompare, FlaskConical, ShieldCheck, Layers } from 'lucide-react';

interface ValidationOverview {
  registered_test_cases: number;
  passed_test_cases: number;
  reference_portfolios: number;
  material_valuation_discrepancies: number;
  unresolved_reconciliation_breaks: number;
  mutation_runs_completed: number;
  shadow_runs_completed: number;
  timestamp: string;
}

interface ShadowRunItem {
  shadow_id: string;
  mode: string;
  candidate_version: string;
  production_version: string;
  discrepancy_class: string;
  is_non_production: boolean;
  approved_for_promotion: boolean;
}

interface ValuationVerificationItem {
  check_id: string;
  instrument_id: string;
  production_model: string;
  reference_method: string;
  production_value: number;
  reference_value: number;
  relative_diff: number;
  classification: string;
}

export const TestingValidationPage: React.FC = () => {
  const [overview, setOverview] = useState<ValidationOverview | null>(null);
  const [shadowRuns, setShadowRuns] = useState<ShadowRunItem[]>([]);
  const [valuations, setValuations] = useState<ValuationVerificationItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const loadValidation = async () => {
      setLoading(true);
      setError(null);
      try {
        const [ovRes, shRes, valRes] = await Promise.all([
          fetch('/api/v1/validation/overview'),
          fetch('/api/v1/validation/shadow-runs'),
          fetch('/api/v1/validation/valuation-verifications'),
        ]);
        if (!ovRes.ok || !shRes.ok || !valRes.ok) {
          throw new Error('Failed to load testing and validation telemetry');
        }
        const [ovData, shData, valData] = await Promise.all([
          ovRes.json(),
          shRes.json(),
          valRes.json(),
        ]);
        if (active) {
          setOverview(ovData);
          setShadowRuns(Array.isArray(shData) ? shData : []);
          setValuations(Array.isArray(valData) ? valData : []);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to fetch validation data');
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };
    loadValidation();
    return () => {
      active = false;
    };
  }, []);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-100 flex items-center gap-2">
          <CheckCircle2 className="h-6 w-6 text-emerald-400" />
          Testing, Quantitative Validation &amp; Shadow Runs (M29)
        </h1>
        <p className="text-sm text-slate-400">
          Calculation traceability, immutable golden reference portfolios, independent valuation checks, reconciliation, mutation scoring, and non-production shadow runs.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-8 text-center text-sm text-slate-400">
          Loading quantitative validation workspace...
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Registered / Passed Tests</span>
                <FileCheck2 className="h-4 w-4 text-emerald-400" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.registered_test_cases ?? 0} / {overview?.passed_test_cases ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">
                Reference portfolios: {overview?.reference_portfolios ?? 0}
              </p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Valuation Discrepancies</span>
                <GitCompare className="h-4 w-4 text-amber-400" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.material_valuation_discrepancies ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">
                Unresolved recon breaks: {overview?.unresolved_reconciliation_breaks ?? 0}
              </p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Mutation Test Runs</span>
                <FlaskConical className="h-4 w-4 text-violet-400" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.mutation_runs_completed ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Calculation defect detection</p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <div className="flex items-center justify-between text-xs font-medium text-slate-400">
                <span>Shadow-Run Executions</span>
                <Layers className="h-4 w-4 text-sky-400" />
              </div>
              <div className="mt-2 text-2xl font-semibold text-slate-100">
                {overview?.shadow_runs_completed ?? 0}
              </div>
              <p className="mt-1 text-xs text-slate-500">Strictly non-production isolated</p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="h-4 w-4 text-emerald-400" />
                  <h2 className="text-sm font-semibold text-slate-100">Independent Valuation Checks</h2>
                </div>
                <span className="text-xs text-slate-400">{valuations.length} checks</span>
              </div>
              {valuations.length === 0 ? (
                <div className="p-6 text-center text-sm text-slate-500">
                  No independent valuation checks recorded yet.
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                      <tr>
                        <th className="px-4 py-3">Instrument</th>
                        <th className="px-4 py-3">Reference Method</th>
                        <th className="px-4 py-3">Rel Diff</th>
                        <th className="px-4 py-3">Status</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {valuations.map((v) => (
                        <tr key={v.check_id} className="hover:bg-slate-800/30">
                          <td className="px-4 py-3 text-slate-200 font-medium">{v.instrument_id}</td>
                          <td className="px-4 py-3 text-slate-300">{v.reference_method}</td>
                          <td className="px-4 py-3 font-mono text-xs text-slate-400">
                            {v.relative_diff.toExponential(2)}
                          </td>
                          <td className="px-4 py-3 text-slate-300">{v.classification}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
                <h2 className="text-sm font-semibold text-slate-100">Production Shadow Runs (Non-Production)</h2>
                <span className="text-xs text-slate-400">{shadowRuns.length} runs</span>
              </div>
              {shadowRuns.length === 0 ? (
                <div className="p-6 text-center text-sm text-slate-500">
                  No shadow runs recorded yet.
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                      <tr>
                        <th className="px-4 py-3">Shadow ID</th>
                        <th className="px-4 py-3">Mode</th>
                        <th className="px-4 py-3">Candidate vs Prod</th>
                        <th className="px-4 py-3">Discrepancy</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/70">
                      {shadowRuns.map((s) => (
                        <tr key={s.shadow_id} className="hover:bg-slate-800/30">
                          <td className="px-4 py-3 font-mono text-xs text-slate-200">
                            {s.shadow_id}{' '}
                            <span className="ml-1 rounded bg-sky-500/20 px-1.5 py-0.5 text-[10px] text-sky-300">
                              NON-PROD
                            </span>
                          </td>
                          <td className="px-4 py-3 text-slate-300">{s.mode}</td>
                          <td className="px-4 py-3 text-slate-400">
                            {s.candidate_version} vs {s.production_version}
                          </td>
                          <td className="px-4 py-3 text-slate-300">{s.discrepancy_class}</td>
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
