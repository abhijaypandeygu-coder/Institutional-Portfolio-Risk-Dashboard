import React, { useState } from 'react';
import {
  FileText, ShieldCheck, Plus, Download, AlertTriangle, BarChart3, CheckCircle2,
} from 'lucide-react';
import {
  LIMIT_CATEGORIES,
  REPORT_CATALOG,
  RiskContextData,
  SCENARIO_CATALOG,
} from './types';

const card = 'bg-white border border-slate-200 rounded-xl p-5 shadow-sm';
const tile = 'bg-slate-50 border border-slate-200 rounded-lg p-3';

export const FactorSystematicPanel: React.FC<{ ctx: RiskContextData }> = ({ ctx }) => (
  <div className="space-y-5">
    <div className={card + ' space-y-4'}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
          <BarChart3 className="w-4 h-4 text-cyan-600" />
          M13 Factor &amp; Systematic Risk Analytics
        </h3>
        <span className="text-[11px] font-mono text-slate-500">
          {ctx.integrated?.factor_and_residual_risk?.systematic_endpoint || '/api/v1/systematic-risk'}
        </span>
      </div>
      <p className="text-xs text-slate-600 bg-slate-50 border border-slate-200 rounded-lg p-3">
        Decomposition Rule: <strong>{ctx.integrated?.factor_and_residual_risk?.decomposition_rule || 'Total Variance = Systematic Variance + Residual Variance'}</strong>
      </p>
      <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 gap-3 text-xs">
        {[
          ['Market Risk Exposure', 'Not Computed'],
          ['Systematic Risk', 'Not Computed'],
          ['Idiosyncratic Risk', 'Not Computed'],
          ['Market Beta', 'Not Computed'],
          ['Sector Beta', 'Not Computed'],
          ['Value Factor', 'Not Computed'],
          ['Momentum Factor', 'Not Computed'],
          ['Size Factor', 'Not Computed'],
          ['Quality Factor', 'Not Computed'],
          ['Volatility Factor', 'Not Computed'],
          ['Factor Covariance Matrix', 'Not Computed'],
          ['Factor Correlation Matrix', 'Not Computed'],
        ].map(([k, v]) => (
          <div key={k} className={tile}>
            <div className="text-slate-500">{k}</div>
            <div className="font-semibold text-slate-800 mt-1">{v}</div>
          </div>
        ))}
      </div>
      <div className="text-xs text-slate-500">
        Connect to <strong>Factors &amp; Attribution</strong> in the sidebar to run M13 regressions, factor exposures, and sensitivity analyses.
      </div>
    </div>
  </div>
);

export const ScenariosStressPanel: React.FC<{ ctx: RiskContextData }> = ({ ctx }) => {
  const [catFilter, setCatFilter] = useState<'All' | 'Historical' | 'Hypothetical' | 'Reverse Stress'>('All');
  const shown = SCENARIO_CATALOG.filter((s) => catFilter === 'All' || s.category === catFilter);

  return (
    <div className={card + ' space-y-4'}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">M17 Scenario Analysis &amp; Stress Testing Library</h3>
          <p className="text-xs text-slate-500">Historical, hypothetical, multi-factor, and reverse stress definitions for {ctx.portfolioId}</p>
        </div>
        <div className="flex flex-wrap gap-1.5 text-xs">
          {(['All', 'Historical', 'Hypothetical', 'Reverse Stress'] as const).map((c) => (
            <button
              key={c}
              type="button"
              onClick={() => setCatFilter(c)}
              className={`px-2.5 py-1 rounded-md border ${
                catFilter === c ? 'bg-cyan-600 text-white border-cyan-600' : 'bg-white text-slate-600 border-slate-200'
              }`}
            >
              {c}
            </button>
          ))}
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
            <tr>
              <th className="px-3 py-2.5">Scenario ID</th>
              <th className="px-3 py-2.5">Name</th>
              <th className="px-3 py-2.5">Category</th>
              <th className="px-3 py-2.5">Shock Specification</th>
              <th className="px-3 py-2.5">Portfolio P&amp;L</th>
              <th className="px-3 py-2.5">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {shown.map((s) => (
              <tr key={s.id} className="hover:bg-slate-50">
                <td className="px-3 py-2.5 font-mono text-slate-700">{s.id}</td>
                <td className="px-3 py-2.5 font-medium text-slate-900">{s.name}</td>
                <td className="px-3 py-2.5 text-slate-600">{s.category}</td>
                <td className="px-3 py-2.5 text-slate-600">{s.shock}</td>
                <td className="px-3 py-2.5 text-slate-400">Not Run</td>
                <td className="px-3 py-2.5"><span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700">{s.status}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export const ParameterConfigsPanel: React.FC<{ ctx: RiskContextData }> = ({ ctx }) => {
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({
    methodology: 'HISTORICAL_VAR',
    confidence_level: '0.95',
    holding_horizon_days: '1',
    lookback_observations: '252',
    weighting_scheme: 'EQUAL',
    distribution_assumption: 'EMPIRICAL',
    change_reason: 'Standard institutional VaR parameter set',
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await fetch('/api/v1/risk/configurations', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          portfolio_scope: ctx.portfolioId,
          methodology: form.methodology,
          confidence_level: Number(form.confidence_level),
          holding_horizon_days: Number(form.holding_horizon_days),
          lookback_observations: Number(form.lookback_observations),
          weighting_scheme: form.weighting_scheme,
          distribution_assumption: form.distribution_assumption,
          effective_date: new Date().toISOString().slice(0, 10),
          change_reason: form.change_reason,
        }),
      });
      if (!res.ok) throw new Error(await res.text());
      setShowForm(false);
      ctx.onNotice('M20 risk parameter configuration created.');
      await ctx.onRefresh();
    } catch (err: unknown) {
      ctx.onError(err instanceof Error ? err.message : 'Failed to create parameter configuration');
    }
  };

  return (
    <div className={card + ' space-y-4'}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-emerald-600" />
            M20 Risk Parameter Configurations &amp; Versioning
          </h3>
          <p className="text-xs text-slate-500">Confidence levels, horizons, lookbacks, volatility/covariance estimators, MC seeds, versioning &amp; approval workflow</p>
        </div>
        <button
          type="button"
          onClick={() => setShowForm(!showForm)}
          className="inline-flex items-center gap-1 rounded-lg bg-cyan-600 hover:bg-cyan-700 px-3 py-1.5 text-xs font-semibold text-white"
        >
          <Plus className="w-3.5 h-3.5" />
          New Configuration
        </button>
      </div>

      {showForm && (
        <form onSubmit={handleSubmit} className="rounded-lg border border-slate-200 bg-slate-50 p-4 grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
          <select value={form.methodology} onChange={(e) => setForm({ ...form, methodology: e.target.value })} className="rounded border border-slate-300 bg-white px-2.5 py-1.5">
            <option value="HISTORICAL_VAR">HISTORICAL_VAR</option>
            <option value="PARAMETRIC_VAR">PARAMETRIC_VAR</option>
            <option value="MONTE_CARLO_VAR">MONTE_CARLO_VAR</option>
            <option value="EXPECTED_SHORTFALL">EXPECTED_SHORTFALL</option>
          </select>
          <input type="number" step="0.005" min="0.5" max="0.999" value={form.confidence_level} onChange={(e) => setForm({ ...form, confidence_level: e.target.value })} placeholder="Confidence (e.g. 0.95)" className="rounded border border-slate-300 bg-white px-2.5 py-1.5" />
          <input type="number" min="1" max="252" value={form.holding_horizon_days} onChange={(e) => setForm({ ...form, holding_horizon_days: e.target.value })} placeholder="Horizon (days)" className="rounded border border-slate-300 bg-white px-2.5 py-1.5" />
          <input type="number" min="10" max="5000" value={form.lookback_observations} onChange={(e) => setForm({ ...form, lookback_observations: e.target.value })} placeholder="Lookback obs" className="rounded border border-slate-300 bg-white px-2.5 py-1.5" />
          <select value={form.weighting_scheme} onChange={(e) => setForm({ ...form, weighting_scheme: e.target.value })} className="rounded border border-slate-300 bg-white px-2.5 py-1.5">
            <option value="EQUAL">EQUAL</option>
            <option value="EWMA">EWMA</option>
          </select>
          <select value={form.distribution_assumption} onChange={(e) => setForm({ ...form, distribution_assumption: e.target.value })} className="rounded border border-slate-300 bg-white px-2.5 py-1.5">
            <option value="EMPIRICAL">EMPIRICAL</option>
            <option value="NORMAL">NORMAL</option>
            <option value="STUDENT_T">STUDENT_T</option>
          </select>
          <input value={form.change_reason} onChange={(e) => setForm({ ...form, change_reason: e.target.value })} placeholder="Change justification" className="sm:col-span-2 rounded border border-slate-300 bg-white px-2.5 py-1.5" />
          <button type="submit" className="rounded bg-cyan-600 text-white font-semibold px-3 py-1.5 hover:bg-cyan-700">Save Configuration</button>
        </form>
      )}

      {ctx.configs.length === 0 ? (
        <p className="text-xs text-slate-500">No active parameter configurations for this portfolio. Click &ldquo;New Configuration&rdquo; to create a versioned M20 parameter set.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
              <tr>
                <th className="px-3 py-2.5">Methodology</th>
                <th className="px-3 py-2.5">Confidence</th>
                <th className="px-3 py-2.5">Horizon</th>
                <th className="px-3 py-2.5">Lookback</th>
                <th className="px-3 py-2.5">Weighting / Dist.</th>
                <th className="px-3 py-2.5">Version</th>
                <th className="px-3 py-2.5">Approval Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {ctx.configs.map((c) => (
                <tr key={c.config_id} className="hover:bg-slate-50">
                  <td className="px-3 py-2.5 font-semibold text-slate-900">{c.methodology}</td>
                  <td className="px-3 py-2.5 tabular-nums">{(Number(c.confidence_level) * 100).toFixed(1)}%</td>
                  <td className="px-3 py-2.5 tabular-nums">{c.holding_horizon_days}d</td>
                  <td className="px-3 py-2.5 tabular-nums">{c.lookback_observations}</td>
                  <td className="px-3 py-2.5 text-slate-600">{c.weighting_scheme} / {c.distribution_assumption}</td>
                  <td className="px-3 py-2.5 font-mono">v{c.version}</td>
                  <td className="px-3 py-2.5"><span className="px-2 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 font-medium">{c.approval_status}</span></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};

export const MethodologiesPanel: React.FC<{ ctx: RiskContextData }> = ({ ctx }) => (
  <div className={card + ' space-y-4'}>
    <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
      <FileText className="w-4 h-4 text-cyan-600" />
      M21 Registered Risk Methodologies &amp; Model Governance
    </h3>
    {ctx.methodologies.length === 0 ? (
      <p className="text-xs text-slate-500">No versioned methodology documents published yet. Model registry tracks ID, Name, Owner, Version, Classification, Asset Classes, Mathematical Docs, Assumptions/Limitations, Validation Status, Approval Workflow, Review Schedule, Deprecation, and Risk Rating.</p>
    ) : (
      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase">
            <tr>
              <th className="px-3 py-2.5">Code / ID</th>
              <th className="px-3 py-2.5">Name</th>
              <th className="px-3 py-2.5">Owner</th>
              <th className="px-3 py-2.5">Version</th>
              <th className="px-3 py-2.5">Approval</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {ctx.methodologies.map((m) => (
              <tr key={m.methodology_id} className="hover:bg-slate-50">
                <td className="px-3 py-2.5 font-mono text-slate-700">{m.methodology_code}</td>
                <td className="px-3 py-2.5 font-semibold text-slate-900">{m.methodology_name}</td>
                <td className="px-3 py-2.5 text-slate-600">{m.owner || 'model_governance'}</td>
                <td className="px-3 py-2.5 font-mono">v{m.current_version}</td>
                <td className="px-3 py-2.5"><span className="px-2 py-0.5 rounded bg-cyan-50 text-cyan-700 border border-cyan-200 font-medium">{m.approval_status}</span></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    )}
  </div>
);

export const LimitsBreachesPanel: React.FC<{ ctx: RiskContextData }> = ({ ctx }) => (
  <div className="space-y-5">
    <div className={card + ' space-y-4'}>
      <h3 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
        <AlertTriangle className="w-4 h-4 text-rose-600" />
        M18 / M19 Risk Limits &amp; Breach Management
      </h3>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
        {LIMIT_CATEGORIES.map((name) => {
          const isConc = name.includes('Concentration') && ctx.hhi !== null;
          return (
            <div key={name} className={tile}>
              <div className="font-medium text-slate-800">{name}</div>
              <div className="text-slate-600 mt-1">
                {isConc ? `Observed HHI: ${ctx.hhi!.toFixed(0)} · Threshold: Not Configured` : 'Limit Threshold: Not Configured'}
              </div>
            </div>
          );
        })}
      </div>
    </div>

    <div className={card + ' space-y-3'}>
      <h4 className="text-sm font-semibold text-slate-900">Active Risk &amp; Governance Alert Events ({ctx.activeAlerts.length})</h4>
      {ctx.activeAlerts.length === 0 ? (
        <p className="text-xs text-slate-500 flex items-center gap-1.5">
          <CheckCircle2 className="w-4 h-4 text-slate-400" /> No active risk limit breaches or alerts recorded.
        </p>
      ) : (
        <div className="space-y-2 text-xs">
          {ctx.activeAlerts.slice(0, 10).map((a, i) => (
            <div key={a.event_id || i} className="rounded-lg border border-slate-200 bg-slate-50 p-3 flex items-center justify-between gap-3">
              <div>
                <div className="font-semibold text-slate-900">{a.title}</div>
                <div className="text-slate-500">{a.category || 'RISK_EVENT'} {a.timestamp ? `· ${new Date(a.timestamp).toLocaleString()}` : ''}</div>
              </div>
              <span className="px-2 py-0.5 rounded bg-rose-50 text-rose-700 border border-rose-200 font-semibold">{a.severity || 'HIGH'}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  </div>
);

export const ReportingAuditPanel: React.FC<{ ctx: RiskContextData }> = ({ ctx }) => {
  const exportJson = (reportId: string) => {
    const payload = {
      report_id: reportId,
      portfolio_id: ctx.portfolioId,
      generated_at: new Date().toISOString(),
      currency: ctx.currency,
      total_nav: ctx.totalNav,
      holdings_count: ctx.holdings.length,
      hhi: ctx.hhi,
      liquidity_score: ctx.weightedLiquidityScore,
      active_alerts_count: ctx.activeAlerts.length,
      integrated_risk: ctx.integrated,
      non_additivity_disclosure: ctx.integrated?.non_additivity_disclosure,
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${reportId.toLowerCase()}-${ctx.portfolioId}.json`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    ctx.onNotice(`Exported ${reportId} JSON snapshot.`);
  };

  return (
    <div className={card + ' space-y-4'}>
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">M22 / M24 Risk Reporting, Audit Trail &amp; Snapshots</h3>
          <p className="text-xs text-slate-500">Institutional risk reports, historical snapshots, and JSON/CSV/PDF exports</p>
        </div>
      </div>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-xs">
        {REPORT_CATALOG.map((rep) => (
          <div key={rep.id} className={tile + ' flex items-center justify-between gap-2'}>
            <div>
              <div className="font-semibold text-slate-900">{rep.name}</div>
              <div className="text-slate-500">{rep.module} · {rep.format}</div>
            </div>
            <button
              type="button"
              onClick={() => exportJson(rep.id)}
              className="inline-flex items-center gap-1 rounded border border-slate-300 bg-white px-2.5 py-1 text-slate-700 hover:bg-slate-100 shrink-0"
            >
              <Download className="w-3 h-3" />
              Export
            </button>
          </div>
        ))}
      </div>
    </div>
  );
};
