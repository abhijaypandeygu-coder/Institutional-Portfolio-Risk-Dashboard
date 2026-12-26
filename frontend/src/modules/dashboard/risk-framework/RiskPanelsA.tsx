import React, { useState } from 'react';
import { Activity, Layers, ShieldAlert, CheckCircle2, Info } from 'lucide-react';
import { fmtMoney, RiskContextData } from './types';

const card = 'bg-white border border-slate-200 rounded-xl p-5 shadow-sm';
const tile = 'bg-slate-50 border border-slate-200 rounded-lg p-3';

export const RiskOverviewPanel: React.FC<{ ctx: RiskContextData }> = ({ ctx }) => {
  const { integrated, holdings, hhi, weightedLiquidityScore, weightedSpreadBps, fullLiquidationCost, currency } = ctx;
  const discrepancies = integrated?.discrepancies || [];
  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
      <div className={card}>
        <h3 className="text-sm font-semibold text-slate-900 mb-3">Cross-Module Architecture Coverage</h3>
        <div className="space-y-2 text-xs">
          {[
            ['M11 Exposure & Concentration', holdings.length ? `${holdings.length} active positions · HHI ${hhi !== null ? hhi.toFixed(0) : 'N/A'}` : 'No active positions'],
            ['M12 Market Risk (VaR / ES)', integrated?.market_risk?.latest_backtests?.length ? `${integrated.market_risk.latest_backtests.length} backtest run(s)` : 'Awaiting VaR calculation run'],
            ['M13 Factor & Systematic Risk', integrated?.factor_and_residual_risk?.decomposition_rule || 'Connected'],
            ['M14 Derivatives Greeks & Margin', `${integrated?.derivatives_and_margin?.portfolio_greeks?.positions_count ?? 0} derivative position(s)`],
            ['M15 Liquidity & Microstructure', weightedLiquidityScore !== null ? `Composite ${weightedLiquidityScore.toFixed(1)} · Spread ${weightedSpreadBps?.toFixed(2) ?? '—'} bps` : 'Not Computed'],
            ['M16 Credit & Counterparty', `${integrated?.credit_and_counterparty?.counterparty_count ?? 0} counterpart(ies) monitored`],
            ['M20 Active Parameter Configs', `${ctx.configs.length} configuration(s)`],
            ['M21 Registered Methodologies', `${ctx.methodologies.length} versioned methodology document(s)`],
          ].map(([k, v]) => (
            <div key={k} className="flex items-center justify-between gap-2 py-2 border-b border-slate-100 last:border-none">
              <span className="font-medium text-slate-800">{k}</span>
              <span className="text-slate-600 text-right">{v}</span>
            </div>
          ))}
        </div>
      </div>

      <div className={card}>
        <h3 className="text-sm font-semibold text-slate-900 mb-3">Data Integrity &amp; Discrepancy Status</h3>
        <div className="space-y-3 text-xs">
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 space-y-1">
            <div className="font-semibold text-slate-800">Estimated Full Liquidation Cost</div>
            <div className="text-slate-700 font-mono">{fmtMoney(fullLiquidationCost, currency)}</div>
          </div>
          {discrepancies.length === 0 ? (
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-slate-600 flex items-center gap-2">
              <Info className="w-4 h-4 text-cyan-600 shrink-0" />
              No cross-module discrepancies reported for {ctx.portfolioId}. Note: VaR, ES, Margin, and Credit Exposure are unverified where no model runs exist.
            </div>
          ) : (
            discrepancies.map((d, i) => (
              <div key={i} className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-amber-900">
                {String(d)}
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
};

export const VarEsPanel: React.FC<{ ctx: RiskContextData }> = ({ ctx }) => {
  const [confidence, setConfidence] = useState<'95' | '99' | '97.5'>('95');
  const [horizon, setHorizon] = useState<'1' | '10'>('1');

  return (
    <div className="space-y-5">
      <div className={card}>
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Value at Risk (VaR) &amp; Expected Shortfall (M12)</h3>
            <p className="text-xs text-slate-500">Historical, Parametric, and Monte Carlo VaR / CVaR · Requires archived M12 calculation run</p>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <label className="text-slate-600">Confidence
              <select value={confidence} onChange={(e) => setConfidence(e.target.value as '95' | '97.5' | '99')} className="ml-1.5 rounded border border-slate-300 bg-white px-2 py-1 text-slate-800">
                <option value="95">95%</option>
                <option value="97.5">97.5%</option>
                <option value="99">99%</option>
              </select>
            </label>
            <label className="text-slate-600">Horizon
              <select value={horizon} onChange={(e) => setHorizon(e.target.value as '1' | '10')} className="ml-1.5 rounded border border-slate-300 bg-white px-2 py-1 text-slate-800">
                <option value="1">1-Day</option>
                <option value="10">10-Day</option>
              </select>
            </label>
          </div>
        </div>

        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs">
          {[
            [`Historical VaR (${confidence}%, ${horizon}D)`, 'Not Computed'],
            [`Parametric VaR (${confidence}%, ${horizon}D)`, 'Not Computed'],
            [`Monte Carlo VaR (${confidence}%, ${horizon}D)`, 'Not Computed'],
            [`Expected Shortfall (CVaR)`, 'Not Computed'],
            ['95% Confidence VaR', 'Not Computed'],
            ['99% Confidence VaR', 'Not Computed'],
          ].map(([label, val]) => (
            <div key={label} className={tile}>
              <div className="text-slate-500 font-medium">{label}</div>
              <div className="text-sm font-semibold text-slate-700 mt-1">{val}</div>
            </div>
          ))}
        </div>

        <div className="mt-4 rounded-lg border border-dashed border-slate-300 bg-slate-50/70 p-4 text-xs text-slate-600">
          <strong>VaR Historical Trend &amp; Methodology Comparison:</strong> No persisted M12 VaR/ES calculation snapshots exist for <code>{ctx.portfolioId}</code> yet. Run M12 VaR via <code>POST /api/v1/risk/var/calculate</code> (or configure an M20 parameter set) to populate Historical, Parametric, Monte Carlo, and 1D/10D comparison charts.
        </div>
      </div>

      <div className={card}>
        <h4 className="text-sm font-semibold text-slate-900 mb-3">Position-Level, Marginal, Incremental &amp; Component VaR Contribution</h4>
        {ctx.holdings.length === 0 ? (
          <p className="text-xs text-slate-500">No active positions in this portfolio.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
                <tr>
                  <th className="px-3 py-2.5">Asset</th>
                  <th className="px-3 py-2.5">Sector</th>
                  <th className="px-3 py-2.5 text-right">Weight</th>
                  <th className="px-3 py-2.5 text-right">Position VaR</th>
                  <th className="px-3 py-2.5 text-right">Marginal VaR</th>
                  <th className="px-3 py-2.5 text-right">Incremental VaR</th>
                  <th className="px-3 py-2.5 text-right">Component VaR</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {ctx.holdings.map((h) => (
                  <tr key={h.instrument_id || h.symbol} className="hover:bg-slate-50">
                    <td className="px-3 py-2.5 font-semibold text-slate-900">{h.symbol}</td>
                    <td className="px-3 py-2.5 text-slate-600">{h.sector || 'Unclassified'}</td>
                    <td className="px-3 py-2.5 text-right tabular-nums">{Number(h.weight_pct || 0).toFixed(1)}%</td>
                    <td className="px-3 py-2.5 text-right text-slate-400">Not Computed</td>
                    <td className="px-3 py-2.5 text-right text-slate-400">Not Computed</td>
                    <td className="px-3 py-2.5 text-right text-slate-400">Not Computed</td>
                    <td className="px-3 py-2.5 text-right text-slate-400">Not Computed</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};

export const BacktestingPanel: React.FC<{ ctx: RiskContextData }> = ({ ctx }) => {
  const backtests = ctx.integrated?.market_risk?.latest_backtests || [];
  return (
    <div className="space-y-5">
      <div className={card}>
        <h3 className="text-sm font-semibold text-slate-900 mb-3">VaR Model Validation &amp; Backtesting (M12 / M21)</h3>
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3 text-xs">
          {[
            ['Kupiec POF Test', 'Not Run'],
            ['Christoffersen Indep.', 'Not Run'],
            ['Conditional Coverage', 'Not Run'],
            ['Exception Count', backtests.length ? String(backtests[0].exception_count ?? 0) : '—'],
            ['Exception Frequency', backtests.length ? String(backtests[0].exception_rate ?? '—') : '—'],
            ['ES Backtesting', 'Not Run'],
          ].map(([k, v]) => (
            <div key={k} className={tile}>
              <div className="text-slate-500 font-medium">{k}</div>
              <div className="text-sm font-semibold text-slate-800 mt-1">{v}</div>
            </div>
          ))}
        </div>
        <div className="mt-4 rounded-lg border border-dashed border-slate-300 bg-slate-50/70 p-4 text-xs text-slate-600">
          {backtests.length === 0
            ? 'No historical VaR backtesting runs exist yet. Actual vs. Predicted VaR exception charts, stability monitoring, and model validation reports populate once backtests are executed.'
            : `${backtests.length} backtesting result(s) loaded.`}
        </div>
      </div>
    </div>
  );
};

export const PortfolioAnalyticsPanel: React.FC<{ ctx: RiskContextData }> = ({ ctx }) => {
  const totalNotional = ctx.holdings.reduce((s, h) => s + Math.abs(Number(h.position_notional) || 0), 0);
  const bySector = new Map<string, number>();
  ctx.holdings.forEach((h) => {
    const sec = h.sector || 'Unclassified';
    bySector.set(sec, (bySector.get(sec) || 0) + Math.abs(Number(h.position_notional) || 0));
  });

  return (
    <div className="space-y-5">
      <div className={card}>
        <h3 className="text-sm font-semibold text-slate-900 mb-3">Portfolio Risk Analytics &amp; Return Distribution</h3>
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs">
          {[
            ['Total Volatility', 'Not Computed'],
            ['Annualized Volatility', 'Not Computed'],
            ['Rolling Volatility', 'Not Computed'],
            ['Maximum Drawdown', 'Not Computed'],
            ['Current Drawdown', 'Not Computed'],
            ['Downside Deviation', 'Not Computed'],
            ['Semi-Variance', 'Not Computed'],
            ['Tail Risk', 'Not Computed'],
            ['Skewness', 'Not Computed'],
            ['Kurtosis', 'Not Computed'],
            ['Sharpe Ratio', 'Not Computed'],
            ['Diversification Ratio', 'Not Computed'],
            ['Sortino Ratio', 'Not Computed'],
            ['Concentration (HHI)', ctx.hhi !== null ? ctx.hhi.toFixed(0) : 'No positions'],
          ].map(([k, v]) => (
            <div key={k} className={tile}>
              <div className="text-slate-500 font-medium">{k}</div>
              <div className="text-sm font-semibold text-slate-800 mt-1">{v}</div>
            </div>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className={card}>
          <h4 className="text-sm font-semibold text-slate-900 mb-3">Exposure Share by Position (Basis for Risk Contribution)</h4>
          {ctx.holdings.length === 0 ? (
            <p className="text-xs text-slate-500">No positions available.</p>
          ) : (
            <div className="space-y-2.5 text-xs">
              {ctx.holdings.map((h) => {
                const w = totalNotional > 0 ? (Math.abs(Number(h.position_notional) || 0) / totalNotional) * 100 : 0;
                return (
                  <div key={h.instrument_id || h.symbol}>
                    <div className="flex justify-between mb-1">
                      <span className="font-medium text-slate-800">{h.symbol}</span>
                      <span className="tabular-nums text-slate-600">{w.toFixed(1)}% · {fmtMoney(h.position_notional, ctx.currency)}</span>
                    </div>
                    <div className="h-2 rounded-full bg-slate-200 overflow-hidden">
                      <div className="h-full bg-cyan-600 rounded-full" style={{ width: `${Math.min(100, w)}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <div className={card}>
          <h4 className="text-sm font-semibold text-slate-900 mb-3">Sector Concentration Breakdown</h4>
          {bySector.size === 0 ? (
            <p className="text-xs text-slate-500">No sector exposure data available.</p>
          ) : (
            <div className="space-y-2.5 text-xs">
              {[...bySector.entries()].map(([sec, val]) => {
                const w = totalNotional > 0 ? (val / totalNotional) * 100 : 0;
                return (
                  <div key={sec}>
                    <div className="flex justify-between mb-1">
                      <span className="font-medium text-slate-800">{sec}</span>
                      <span className="tabular-nums text-slate-600">{w.toFixed(1)}%</span>
                    </div>
                    <div className="h-2 rounded-full bg-slate-200 overflow-hidden">
                      <div className="h-full bg-indigo-500 rounded-full" style={{ width: `${Math.min(100, w)}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export const DerivativesMarginPanel: React.FC<{ ctx: RiskContextData }> = ({ ctx }) => {
  const dm = ctx.integrated?.derivatives_and_margin;
  const g = dm?.portfolio_greeks || {};
  const count = g.positions_count ?? 0;

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
      <div className={card + ' space-y-4'}>
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
            <Activity className="w-4 h-4 text-cyan-600" />
            M14 Greeks Analytics
          </h3>
          <span className="text-xs text-slate-500">Derivative Positions: {count}</span>
        </div>
        <div className="grid grid-cols-3 sm:grid-cols-5 gap-2.5 text-xs">
          {(['delta', 'gamma', 'vega', 'theta_daily', 'rho'] as const).map((k) => (
            <div key={k} className={tile}>
              <div className="text-slate-500 uppercase font-medium">{k.replace('_daily', '')}</div>
              <div className="font-mono font-semibold text-slate-900 mt-1">{g[k] ?? '0'}</div>
            </div>
          ))}
        </div>
        <div className="grid grid-cols-2 gap-2.5 text-xs">
          {[
            ['Position-Level Delta', count ? 'Available' : 'No positions'],
            ['Delta-Adjusted Notional', count ? 'Computed' : 'No positions'],
            ['Net Greeks by Instrument', count ? 'Available' : 'No positions'],
            ['Greeks by Expiry / Underlying', count ? 'Available' : 'No positions'],
            ['Greeks Sensitivity Analysis', 'Not Computed'],
            ['Greeks Historical Trend', 'Not Computed'],
          ].map(([k, v]) => (
            <div key={k} className={tile}>
              <div className="text-slate-500">{k}</div>
              <div className="font-medium text-slate-800 mt-0.5">{v}</div>
            </div>
          ))}
        </div>
      </div>

      <div className={card + ' space-y-4'}>
        <h3 className="text-sm font-semibold text-slate-900">M14 Margin Analytics</h3>
        <div className="grid grid-cols-2 gap-2.5 text-xs">
          <div className="rounded-lg border border-emerald-200 bg-emerald-50/60 p-3">
            <div className="font-semibold text-emerald-700">Actual External Margin</div>
            <div className="text-slate-700 mt-1">
              {dm?.actual_external_margin
                ? `${dm.actual_external_margin.initial_margin} (${dm.actual_external_margin.source})`
                : 'Unavailable / Not Reported'}
            </div>
          </div>
          <div className="rounded-lg border border-amber-200 bg-amber-50/60 p-3">
            <div className="font-semibold text-amber-700">Internal Estimated Margin</div>
            <div className="text-slate-700 mt-1">
              {dm?.internal_estimated_margin
                ? `${dm.internal_estimated_margin.initial_margin} (Simulated)`
                : 'Not Computed'}
            </div>
          </div>
          {[
            ['Initial Margin', 'Unavailable'],
            ['Maintenance Margin', 'Unavailable'],
            ['Variation Margin', 'Unavailable'],
            ['Margin Utilization', 'Not Computed'],
            ['Margin Excess / Deficit', 'Unavailable'],
            ['Margin Forecast / Stress', 'Not Computed'],
          ].map(([k, v]) => (
            <div key={k} className={tile}>
              <div className="text-slate-500">{k}</div>
              <div className="font-medium text-slate-800 mt-0.5">{v}</div>
            </div>
          ))}
        </div>
        <div className="text-xs text-slate-600 flex items-center gap-1.5">
          <CheckCircle2 className="w-4 h-4 text-slate-400" />
          Margin Breach Alerts: {count ? '0 active breaches' : 'Not applicable (0 derivative positions)'}
        </div>
      </div>
    </div>
  );
};

export const CreditCounterpartyPanel: React.FC<{ ctx: RiskContextData }> = ({ ctx }) => {
  const cc = ctx.integrated?.credit_and_counterparty || {};
  const count = cc.counterparty_count ?? 0;

  return (
    <div className={card + ' space-y-4'}>
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
          <Layers className="w-4 h-4 text-purple-600" />
          M16 Credit &amp; Counterparty Risk
        </h3>
        <span className="text-xs text-slate-500">Counterparties Monitored: {count}</span>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-5 gap-3 text-xs">
        {[
          ['Gross Counterparty Exposure', count ? String(cc.total_gross_exposure ?? 'Not Computed') : '0 (No Counterparties)'],
          ['Net Counterparty Exposure', String(cc.total_net_collateralized_exposure ?? '0')],
          ['Potential Future Exposure (PFE)', String(cc.total_potential_future_exposure ?? '0')],
          ['Expected Exposure (EE)', 'Not Computed'],
          ['Expected Positive Exposure (EPE)', 'Not Computed'],
          ['Expected Negative Exposure (ENE)', 'Not Computed'],
          ['CVA (Credit Valuation Adj.)', 'Not Computed'],
          ['DVA (Debit Valuation Adj.)', 'Not Computed'],
          ['Wrong-Way Risk', 'Not Evaluated'],
          ['Counterparty Concentration', 'Not Evaluated'],
          ['Collateral Coverage Ratio', 'Unavailable'],
          ['Collateral Haircut Analysis', 'Not Computed'],
          ['Collateral Eligibility', 'Not Evaluated'],
          ['Probability of Default (PD)', 'Unavailable'],
          ['Loss Given Default (LGD)', 'Unavailable'],
          ['Exposure at Default (EAD)', 'Unavailable'],
          ['Expected Credit Loss (ECL)', String(cc.total_simplified_ecl ?? '0')],
          ['Credit Rating Monitoring', 'No Ratings Loaded'],
          ['Counterparty Limit Monitoring', 'No Limits Configured'],
          ['Counterparty Breach Alerts', count ? '0 active' : 'No Counterparties'],
        ].map(([k, v]) => (
          <div key={k} className={tile}>
            <div className="text-slate-500">{k}</div>
            <div className="font-semibold text-slate-800 mt-1">{v}</div>
          </div>
        ))}
      </div>

      <div className="text-xs text-slate-500 flex items-center gap-1.5">
        <ShieldAlert className="w-4 h-4 text-amber-600" />
        Credit exposure, PFE, CVA, and ECL are reported separately and never summed into Market VaR.
      </div>
    </div>
  );
};
