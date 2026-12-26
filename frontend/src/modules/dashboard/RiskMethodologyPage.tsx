import React, { useEffect, useState } from 'react';
import { ShieldCheck, Activity, Layers, FileText, AlertTriangle, Scale } from 'lucide-react';

interface RiskMethodologyPageProps {
  portfolioId: string;
}

export const RiskMethodologyPage: React.FC<RiskMethodologyPageProps> = ({ portfolioId }) => {
  const [integrated, setIntegrated] = useState<any>(null);
  const [methodologies, setMethodologies] = useState<any[]>([]);
  const [configs, setConfigs] = useState<any[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const [intRes, methRes, cfgRes] = await Promise.all([
          fetch(`/api/v1/risk/integrated/${encodeURIComponent(portfolioId)}`),
          fetch('/api/v1/risk/methodologies'),
          fetch(`/api/v1/risk/configurations?portfolio_scope=${encodeURIComponent(portfolioId)}`),
        ]);
        if (!intRes.ok || !methRes.ok || !cfgRes.ok) {
          throw new Error('Failed to load quantitative risk framework data');
        }
        if (active) {
          setIntegrated(await intRes.json());
          setMethodologies(await methRes.json());
          setConfigs(await cfgRes.json());
        }
      } catch (err: any) {
        if (active) setError(err?.message || 'Unable to load risk framework');
      } finally {
        if (active) setLoading(false);
      }
    };
    load();
    return () => {
      active = false;
    };
  }, [portfolioId]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold text-slate-900 flex items-center gap-2">
            <Scale className="w-5 h-5 text-cyan-600" />
            Quantitative Risk Framework &amp; Methodology Governance
          </h2>
          <p className="text-sm text-slate-500 mt-1">
            M11–M21 Integrated Risk, Derivatives Greeks &amp; Margin, Credit/Counterparty, VaR Backtesting &amp; Governance
          </p>
        </div>
      </div>

      {integrated?.non_additivity_disclosure && (
        <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 flex items-start gap-3 text-sm text-amber-900">
          <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
          <div>
            <span className="font-semibold">Risk Non-Additivity Disclosure:</span>{' '}
            {integrated.non_additivity_disclosure}
          </div>
        </div>
      )}

      {error && (
        <div className="bg-rose-50 border border-rose-200 text-rose-700 rounded-xl p-4 text-sm">
          {error}
        </div>
      )}

      {loading ? (
        <div className="text-sm text-slate-500 py-8 text-center">Loading risk framework...</div>
      ) : (
        integrated && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Derivatives Greeks & Margin */}
            <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="font-semibold text-slate-900 flex items-center gap-2">
                  <Activity className="w-4 h-4 text-cyan-600" />
                  M14 Derivatives Greeks &amp; Margin
                </h3>
                <span className="text-xs font-medium text-slate-500">
                  Positions: {integrated.derivatives_and_margin?.portfolio_greeks?.positions_count ?? 0}
                </span>
              </div>
              <div className="grid grid-cols-3 sm:grid-cols-5 gap-3 text-xs">
                {(['delta', 'gamma', 'vega', 'theta_daily', 'rho'] as const).map((g) => (
                  <div key={g} className="bg-slate-50 border border-slate-200 rounded-lg p-2.5">
                    <div className="text-slate-500 font-medium uppercase">{g.replace('_daily', '')}</div>
                    <div className="text-slate-900 font-semibold font-mono mt-1">
                      {integrated.derivatives_and_margin?.portfolio_greeks?.[g] ?? '0'}
                    </div>
                  </div>
                ))}
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                <div className="bg-emerald-50/60 border border-emerald-200 rounded-lg p-3">
                  <div className="text-emerald-700 font-semibold">Actual External Margin</div>
                  <div className="text-slate-700 mt-1">
                    {integrated.derivatives_and_margin?.actual_external_margin
                      ? `${integrated.derivatives_and_margin.actual_external_margin.initial_margin} (${integrated.derivatives_and_margin.actual_external_margin.source})`
                      : 'Unavailable / Not Reported'}
                  </div>
                </div>
                <div className="bg-amber-50/60 border border-amber-200 rounded-lg p-3">
                  <div className="text-amber-700 font-semibold">Internal Estimated Margin</div>
                  <div className="text-slate-700 mt-1">
                    {integrated.derivatives_and_margin?.internal_estimated_margin
                      ? `${integrated.derivatives_and_margin.internal_estimated_margin.initial_margin} (Simulated)`
                      : 'Not Computed'}
                  </div>
                </div>
              </div>
            </div>

            {/* Credit & Counterparty Risk */}
            <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-4">
              <h3 className="font-semibold text-slate-900 flex items-center gap-2">
                <Layers className="w-4 h-4 text-purple-600" />
                M16 Credit &amp; Counterparty Risk
              </h3>
              <div className="grid grid-cols-2 gap-3 text-xs">
                <div className="bg-slate-50 border border-slate-200 rounded-lg p-3">
                  <div className="text-slate-500 font-medium">Net Collateralized Exposure</div>
                  <div className="text-lg font-semibold font-mono text-slate-900 mt-1">
                    {integrated.credit_and_counterparty?.total_net_collateralized_exposure ?? '0'}
                  </div>
                </div>
                <div className="bg-slate-50 border border-slate-200 rounded-lg p-3">
                  <div className="text-slate-500 font-medium">Potential Future Exposure (PFE)</div>
                  <div className="text-lg font-semibold font-mono text-slate-900 mt-1">
                    {integrated.credit_and_counterparty?.total_potential_future_exposure ?? '0'}
                  </div>
                </div>
                <div className="bg-slate-50 border border-slate-200 rounded-lg p-3">
                  <div className="text-slate-500 font-medium">Simplified ECL (PD×LGD×EAD)</div>
                  <div className="text-lg font-semibold font-mono text-slate-900 mt-1">
                    {integrated.credit_and_counterparty?.total_simplified_ecl ?? '0'}
                  </div>
                </div>
                <div className="bg-slate-50 border border-slate-200 rounded-lg p-3">
                  <div className="text-slate-500 font-medium">Counterparties Monitored</div>
                  <div className="text-lg font-semibold font-mono text-slate-900 mt-1">
                    {integrated.credit_and_counterparty?.counterparty_count ?? 0}
                  </div>
                </div>
              </div>
            </div>

            {/* M20 Parameter Configurations */}
            <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-3">
              <h3 className="font-semibold text-slate-900 flex items-center gap-2">
                <ShieldCheck className="w-4 h-4 text-emerald-600" />
                M20 Active Risk Parameter Configurations
              </h3>
              {configs.length === 0 ? (
                <p className="text-xs text-slate-500">No active parameter configurations for this portfolio.</p>
              ) : (
                <div className="space-y-2 text-xs">
                  {configs.map((c) => (
                    <div key={c.config_id} className="bg-slate-50 border border-slate-200 rounded-lg p-3 flex justify-between items-center">
                      <div>
                        <span className="font-semibold text-slate-900">{c.methodology}</span>
                        <span className="text-slate-600 ml-2">
                          Conf: {(Number(c.confidence_level) * 100).toFixed(1)}% · Horizon: {c.holding_horizon_days}d · Lookback: {c.lookback_observations}
                        </span>
                      </div>
                      <span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 font-medium">
                        v{c.version} ({c.approval_status})
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* M21 Methodology Governance */}
            <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-sm space-y-3">
              <h3 className="font-semibold text-slate-900 flex items-center gap-2">
                <FileText className="w-4 h-4 text-cyan-600" />
                M21 Registered Risk Methodologies
              </h3>
              {methodologies.length === 0 ? (
                <p className="text-xs text-slate-500">No versioned methodology documents published yet.</p>
              ) : (
                <div className="space-y-2 text-xs">
                  {methodologies.map((m) => (
                    <div key={m.methodology_id} className="bg-slate-50 border border-slate-200 rounded-lg p-3 flex justify-between items-center">
                      <div>
                        <span className="font-semibold text-slate-900">{m.methodology_code}</span>
                        <span className="text-slate-600 ml-2">{m.methodology_name}</span>
                      </div>
                      <span className="px-2 py-0.5 rounded bg-cyan-50 text-cyan-700 border border-cyan-200 font-medium">
                        v{m.current_version} ({m.approval_status})
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )
      )}
    </div>
  );
};
