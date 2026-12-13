import React, { useEffect, useState } from 'react';
import {
  Compass,
  ChevronDown,
  ChevronRight,
  Clock,
  Layers,
  AlertTriangle,
  Download,
} from 'lucide-react';
import {
  ValueState,
  ValidationBadgeState,
  ValueStateBadge,
  ValidationStatusBadge,
  formatFinancialValue,
} from '../../components/ValueStateBadge';

interface ExplainableMetric {
  metric_id: string;
  metric_name: string;
  owning_module: string;
  value: number | null;
  unit: string;
  currency: string | null;
  sign_convention: string;
  value_state: ValueState;
  status_reason: string | null;
  freshness_state: string;
  exchange_timezone: string;
  market_timestamp: string | null;
  ingestion_timestamp: string | null;
  valuation_timestamp: string | null;
  calculation_timestamp: string | null;
  model_id: string;
  model_version: string;
  methodology: string;
  confidence_level: number | null;
  horizon_days: number | null;
  lookback_days: number | null;
  validation_status: ValidationBadgeState;
  warning_count: number;
  is_additive_decomposition: boolean;
  definition: string;
  limitations: string[];
}

interface DrilldownNode {
  level: string;
  node_id: string;
  label: string;
  parent_id: string | null;
  currency: string;
  market_value: number | null;
  weight_pct: number | null;
  risk_contribution: number | null;
  value_state: ValueState;
  validation_status: ValidationBadgeState;
  is_additive: boolean;
}

interface ScenarioRow {
  scenario_id: string;
  scenario_name: string;
  scenario_category: string;
  valuation_timestamp: string;
  model_version: string;
  baseline_nav: number;
  scenario_nav: number | null;
  pnl_delta: number | null;
  var_99_delta: number | null;
  comparable: boolean;
  comparability_warning: string | null;
  value_state: ValueState;
}

export const ExplainableRiskPage: React.FC<{ portfolioId: string }> = ({ portfolioId }) => {
  const [metrics, setMetrics] = useState<ExplainableMetric[]>([]);
  const [drilldown, setDrilldown] = useState<DrilldownNode[]>([]);
  const [drilldownNote, setDrilldownNote] = useState<string>('');
  const [valuationTs, setValuationTs] = useState<string>('');
  const [scenarios, setScenarios] = useState<ScenarioRow[]>([]);
  const [expandedMetric, setExpandedMetric] = useState<string | null>('var_99_1d');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const loadUxData = async () => {
      setLoading(true);
      setError(null);
      const pid = portfolioId || 'PORT_INST_01';
      try {
        const [mRes, dRes, sRes] = await Promise.all([
          fetch(`/api/v1/dashboard/ux/metrics/${encodeURIComponent(pid)}/explain`),
          fetch(`/api/v1/dashboard/ux/portfolios/${encodeURIComponent(pid)}/drilldown`),
          fetch(`/api/v1/dashboard/ux/scenarios/${encodeURIComponent(pid)}/compare`),
        ]);
        if (!mRes.ok || !dRes.ok || !sRes.ok) {
          throw new Error('Failed to load explainable risk & drill-down telemetry');
        }
        const [mData, dData, sData] = await Promise.all([
          mRes.json(),
          dRes.json(),
          sRes.json(),
        ]);
        if (active) {
          setMetrics(Array.isArray(mData) ? mData : []);
          setDrilldown(Array.isArray(dData?.nodes) ? dData.nodes : []);
          setDrilldownNote(dData?.decomposition_note ?? '');
          setValuationTs(dData?.valuation_timestamp ?? '');
          setScenarios(Array.isArray(sData?.comparisons) ? sData.comparisons : []);
        }
      } catch (err) {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to load UX analytics');
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };
    loadUxData();
    return () => {
      active = false;
    };
  }, [portfolioId]);

  const exportCsv = () => {
    const header = ['metric_id', 'metric_name', 'value', 'currency', 'value_state', 'validation_status', 'model_version', 'valuation_timestamp'];
    const rows = metrics.map((m) => [
      m.metric_id,
      `"${m.metric_name}"`,
      m.value ?? 'MISSING',
      m.currency ?? '',
      m.value_state,
      m.validation_status,
      m.model_version,
      m.valuation_timestamp ?? '',
    ]);
    const csv = [header.join(','), ...rows.map((r) => r.join(','))].join('\n');
    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `explainable-risk-${portfolioId || 'PORT_INST_01'}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-100 flex items-center gap-2">
            <Compass className="h-6 w-6 text-sky-400" aria-hidden="true" />
            Explainable Risk &amp; Drill-Down Workspace (M25)
          </h1>
          <p className="text-sm text-slate-400">
            Transparent methodology, distinct market/ingestion/valuation/calculation timestamps, explicit value states, and Portfolio → Security → Factor drill-down.
          </p>
        </div>
        <button
          type="button"
          onClick={exportCsv}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-800 px-3.5 py-2 text-xs font-medium text-slate-200 hover:bg-slate-700 focus:outline-none focus:ring-2 focus:ring-sky-400"
        >
          <Download className="h-4 w-4" aria-hidden="true" />
          Export Context CSV
        </button>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-4 text-sm text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="rounded-lg border border-slate-800 bg-slate-900/60 p-8 text-center text-sm text-slate-400">
          Loading explainable risk metrics...
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            {metrics.map((m) => {
              const isOpen = expandedMetric === m.metric_id;
              return (
                <section
                  key={m.metric_id}
                  aria-label={m.metric_name}
                  className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 flex flex-col justify-between space-y-3"
                >
                  <div className="space-y-2">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <span className="text-[11px] font-mono uppercase text-slate-400">
                          {m.owning_module} · {m.model_id} v{m.model_version}
                        </span>
                        <h2 className="text-sm font-semibold text-slate-100">{m.metric_name}</h2>
                      </div>
                      <ValueStateBadge state={m.value_state} reason={m.status_reason} />
                    </div>

                    <div className="text-2xl font-semibold tabular-nums text-slate-100">
                      {formatFinancialValue(m.value, m.value_state, m.currency)}
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <ValidationStatusBadge status={m.validation_status} warnings={m.warning_count} />
                      <span className="inline-flex items-center gap-1 text-xs text-slate-400">
                        <Clock className="h-3 w-3" aria-hidden="true" />
                        {m.freshness_state} ({m.exchange_timezone})
                      </span>
                    </div>
                  </div>

                  <div className="border-t border-slate-800 pt-2">
                    <button
                      type="button"
                      aria-expanded={isOpen}
                      onClick={() => setExpandedMetric(isOpen ? null : m.metric_id)}
                      className="flex w-full items-center justify-between text-xs font-medium text-sky-400 hover:text-sky-300 focus:outline-none focus:ring-2 focus:ring-sky-400 rounded px-1 py-0.5"
                    >
                      <span>Methodology, Timestamps &amp; Limitations</span>
                      {isOpen ? (
                        <ChevronDown className="h-4 w-4" aria-hidden="true" />
                      ) : (
                        <ChevronRight className="h-4 w-4" aria-hidden="true" />
                      )}
                    </button>

                    {isOpen && (
                      <div className="mt-2 space-y-2 text-xs text-slate-300">
                        <p className="text-slate-400">{m.definition}</p>
                        <p>
                          <strong className="text-slate-200">Methodology:</strong> {m.methodology}
                        </p>
                        <div className="rounded bg-slate-950/60 p-2 font-mono text-[11px] text-slate-400 space-y-0.5">
                          <div>Market TS: {m.market_timestamp ?? 'N/A'}</div>
                          <div>Ingestion TS: {m.ingestion_timestamp ?? 'N/A'}</div>
                          <div>Valuation TS: {m.valuation_timestamp ?? 'N/A'}</div>
                          <div>Calculation TS: {m.calculation_timestamp ?? 'N/A'}</div>
                        </div>
                        {m.limitations.length > 0 && (
                          <ul className="list-disc pl-4 text-amber-300/90 space-y-0.5">
                            {m.limitations.map((lim, idx) => (
                              <li key={idx}>{lim}</li>
                            ))}
                          </ul>
                        )}
                      </div>
                    )}
                  </div>
                </section>
              );
            })}
          </div>

          <section className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
            <div className="flex flex-col gap-1 border-b border-slate-800 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-center gap-2">
                <Layers className="h-4 w-4 text-sky-400" aria-hidden="true" />
                <h2 className="text-sm font-semibold text-slate-100">
                  Portfolio → Asset Class → Security → Factor Drill-Down
                </h2>
              </div>
              <span className="text-xs text-slate-400">Valuation Context: {valuationTs}</span>
            </div>
            {drilldownNote && (
              <div className="border-b border-slate-800 bg-slate-950/40 px-5 py-2 text-xs text-amber-300/90">
                {drilldownNote}
              </div>
            )}
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                  <tr>
                    <th className="px-4 py-3">Level</th>
                    <th className="px-4 py-3">Entity</th>
                    <th className="px-4 py-3">Market Value</th>
                    <th className="px-4 py-3">Weight</th>
                    <th className="px-4 py-3">Risk Contribution</th>
                    <th className="px-4 py-3">State / Validation</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {drilldown.map((node) => (
                    <tr key={node.node_id} className="hover:bg-slate-800/30">
                      <td className="px-4 py-3 font-mono text-xs text-sky-300">{node.level}</td>
                      <td className="px-4 py-3 font-medium text-slate-200">{node.label}</td>
                      <td className="px-4 py-3 tabular-nums text-slate-300">
                        {node.market_value !== null
                          ? formatFinancialValue(node.market_value, node.value_state, node.currency)
                          : 'N/A (Factor)'}
                      </td>
                      <td className="px-4 py-3 tabular-nums text-slate-400">
                        {node.weight_pct !== null ? `${node.weight_pct.toFixed(1)}%` : '—'}
                      </td>
                      <td className="px-4 py-3 tabular-nums text-slate-200">
                        {formatFinancialValue(node.risk_contribution, node.value_state, node.currency)}
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex flex-wrap gap-1.5">
                          <ValueStateBadge state={node.value_state} />
                          <ValidationStatusBadge status={node.validation_status} />
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
            <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
              <h2 className="text-sm font-semibold text-slate-100">
                Scenario Comparison &amp; Comparability Guardrails (M17 / M25)
              </h2>
              <span className="text-xs text-slate-400">{scenarios.length} scenarios</span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-800 bg-slate-950/50 text-xs uppercase text-slate-400">
                  <tr>
                    <th className="px-4 py-3">Scenario</th>
                    <th className="px-4 py-3">Model Ver</th>
                    <th className="px-4 py-3">Hypothetical P&amp;L</th>
                    <th className="px-4 py-3">VaR 99% Delta</th>
                    <th className="px-4 py-3">Comparability</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {scenarios.map((sc) => (
                    <tr key={sc.scenario_id} className="hover:bg-slate-800/30">
                      <td className="px-4 py-3 font-medium text-slate-200">
                        {sc.scenario_name}{' '}
                        <ValueStateBadge state={sc.value_state} />
                      </td>
                      <td className="px-4 py-3 font-mono text-xs text-slate-400">{sc.model_version}</td>
                      <td className="px-4 py-3 tabular-nums text-rose-300">
                        {formatFinancialValue(sc.pnl_delta, sc.value_state, 'USD')}
                      </td>
                      <td className="px-4 py-3 tabular-nums text-amber-300">
                        {formatFinancialValue(sc.var_99_delta, sc.value_state, 'USD')}
                      </td>
                      <td className="px-4 py-3 text-xs">
                        {sc.comparable ? (
                          <span className="text-emerald-300">Comparable</span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-amber-300">
                            <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                            {sc.comparability_warning}
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
};
