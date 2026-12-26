import React, { useEffect, useMemo, useState } from 'react';
import { Scale, AlertTriangle, RefreshCw } from 'lucide-react';
import {
  fmtMoney,
  IntegratedRiskPayload,
  RISK_TABS,
  RiskAlertEvent,
  RiskConfigItem,
  RiskContextData,
  RiskHolding,
  RiskMethodologyItem,
  RiskTabId,
} from './risk-framework/types';
import {
  BacktestingPanel,
  CreditCounterpartyPanel,
  DerivativesMarginPanel,
  PortfolioAnalyticsPanel,
  RiskOverviewPanel,
  VarEsPanel,
} from './risk-framework/RiskPanelsA';
import {
  FactorSystematicPanel,
  LimitsBreachesPanel,
  MethodologiesPanel,
  ParameterConfigsPanel,
  ReportingAuditPanel,
  ScenariosStressPanel,
} from './risk-framework/RiskPanelsB';

interface RiskMethodologyPageProps {
  portfolioId: string;
}

export const RiskMethodologyPage: React.FC<RiskMethodologyPageProps> = ({ portfolioId }) => {
  const [activeTab, setActiveTab] = useState<RiskTabId>('overview');
  const [integrated, setIntegrated] = useState<IntegratedRiskPayload | null>(null);
  const [methodologies, setMethodologies] = useState<RiskMethodologyItem[]>([]);
  const [configs, setConfigs] = useState<RiskConfigItem[]>([]);
  const [overview, setOverview] = useState<{ portfolio?: { base_currency?: string }; total_nav?: { value?: string | number } } | null>(null);
  const [liquidity, setLiquidity] = useState<{
    holdings?: RiskHolding[];
    total_nav?: string | number;
    weighted_composite_score?: string | number | null;
    weighted_spread_bps?: string | number | null;
    total_full_liquidation_cost_usd?: string | number | null;
  } | null>(null);
  const [alerts, setAlerts] = useState<RiskAlertEvent[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const [intRes, methRes, cfgRes, ovRes, liqRes, evtRes] = await Promise.all([
        fetch(`/api/v1/risk/integrated/${encodeURIComponent(portfolioId)}`),
        fetch('/api/v1/risk/methodologies'),
        fetch(`/api/v1/risk/configurations?portfolio_scope=${encodeURIComponent(portfolioId)}`),
        fetch(`/api/v1/dashboard/portfolios/${encodeURIComponent(portfolioId)}/overview`),
        fetch(`/api/v1/dashboard/liquidity/portfolio/${encodeURIComponent(portfolioId)}`),
        fetch('/api/v1/dashboard/history/events?page_size=20'),
      ]);
      if (!intRes.ok || !methRes.ok || !cfgRes.ok) {
        throw new Error('Failed to load quantitative risk framework data');
      }
      setIntegrated(await intRes.json());
      setMethodologies(await methRes.json());
      setConfigs(await cfgRes.json());
      setOverview(ovRes.ok ? await ovRes.json() : null);
      setLiquidity(liqRes.ok ? await liqRes.json() : null);

      if (evtRes.ok) {
        const rawEvt = await evtRes.json();
        const items: Array<Record<string, unknown>> = Array.isArray(rawEvt) ? rawEvt : rawEvt?.events || rawEvt?.items || [];
        setAlerts(
          items.map((e) => ({
            event_id: typeof e.event_id === 'string' ? e.event_id : typeof e.id === 'string' ? e.id : undefined,
            title: typeof e.event_title === 'string' ? e.event_title : typeof e.title === 'string' ? e.title : 'Risk Event',
            severity: typeof e.severity === 'string' ? e.severity : 'HIGH',
            category: typeof e.event_category === 'string' ? e.event_category : typeof e.category === 'string' ? e.category : undefined,
            timestamp: typeof e.occurrence_time === 'string' ? e.occurrence_time : typeof e.created_at === 'string' ? e.created_at : undefined,
          })),
        );
      } else {
        setAlerts([]);
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Unable to load risk framework');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, [portfolioId]);

  const ctx: RiskContextData = useMemo(() => {
    const holdings: RiskHolding[] = Array.isArray(liquidity?.holdings) ? liquidity.holdings : [];
    const currency: string = overview?.portfolio?.base_currency || integrated?.currency || 'USD';
    const rawNav = Number(liquidity?.total_nav ?? overview?.total_nav?.value);
    const totalNav = Number.isFinite(rawNav) ? rawNav : null;

    // Conventional HHI strictly over nonnegative normalized weights
    const posNotional = holdings.map((h) => Math.max(0, Number(h.position_notional) || 0));
    const sumPos = posNotional.reduce((a, b) => a + b, 0);
    const hhi = sumPos > 0 ? posNotional.reduce((s, v) => s + Math.pow((v / sumPos) * 100, 2), 0) : null;

    const wLiq = liquidity?.weighted_composite_score != null ? Number(liquidity.weighted_composite_score) : null;
    const wSpread = liquidity?.weighted_spread_bps != null ? Number(liquidity.weighted_spread_bps) : null;
    const liqCost = liquidity?.total_full_liquidation_cost_usd != null ? Number(liquidity.total_full_liquidation_cost_usd) : null;

    return {
      portfolioId,
      currency,
      totalNav,
      holdings,
      hhi,
      weightedLiquidityScore: Number.isFinite(wLiq) ? wLiq : null,
      weightedSpreadBps: Number.isFinite(wSpread) ? wSpread : null,
      fullLiquidationCost: Number.isFinite(liqCost) ? liqCost : null,
      activeAlerts: alerts,
      integrated,
      configs,
      methodologies,
      onRefresh: loadAll,
      onNotice: (m) => setNotice(m),
      onError: (m) => setError(m),
    };
  }, [portfolioId, overview, liquidity, alerts, integrated, configs, methodologies]);

  const pendingApprovals =
    configs.filter((c) => String(c.approval_status).toUpperCase().includes('PENDING')).length +
    methodologies.filter((m) => String(m.approval_status).toUpperCase().includes('PENDING')).length;

  const kpis: { label: string; value: string; tab: RiskTabId; tone: string }[] = [
    { label: 'Total Portfolio Risk', value: 'Not Computed', tab: 'overview', tone: 'text-slate-600' },
    { label: 'Value at Risk (VaR)', value: 'Not Computed', tab: 'var_es', tone: 'text-slate-600' },
    { label: 'Expected Shortfall (ES)', value: 'Not Computed', tab: 'var_es', tone: 'text-slate-600' },
    { label: 'Portfolio Volatility', value: 'Not Computed', tab: 'portfolio_analytics', tone: 'text-slate-600' },
    { label: 'Maximum Drawdown', value: 'Not Computed', tab: 'portfolio_analytics', tone: 'text-slate-600' },
    { label: 'Total Risk Exposure', value: fmtMoney(ctx.totalNav, ctx.currency), tab: 'portfolio_analytics', tone: 'text-slate-900' },
    { label: 'Concentration (HHI)', value: ctx.hhi !== null ? ctx.hhi.toFixed(0) : 'No positions', tab: 'portfolio_analytics', tone: ctx.hhi !== null && ctx.hhi > 2500 ? 'text-amber-700' : 'text-slate-900' },
    { label: 'Liquidity Risk Score', value: ctx.weightedLiquidityScore !== null ? `${ctx.weightedLiquidityScore.toFixed(1)}/100` : 'Not Computed', tab: 'overview', tone: 'text-emerald-700' },
    { label: 'Credit Exposure', value: (integrated?.credit_and_counterparty?.counterparty_count ?? 0) > 0 ? String(integrated?.credit_and_counterparty?.total_net_collateralized_exposure ?? '0') : '0 (No Cpty)', tab: 'credit_counterparty', tone: 'text-slate-700' },
    { label: 'Active Risk Alerts', value: String(alerts.length), tab: 'limits_breaches', tone: alerts.length > 0 ? 'text-rose-600' : 'text-slate-700' },
    { label: 'Active Risk Models', value: String(configs.length), tab: 'parameters_m20', tone: 'text-cyan-700' },
    { label: 'Pending Approvals', value: String(pendingApprovals), tab: 'methodologies_m21', tone: pendingApprovals > 0 ? 'text-amber-700' : 'text-slate-700' },
  ];

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold text-slate-900 flex items-center gap-2">
            <Scale className="w-5 h-5 text-cyan-600" />
            Quantitative Risk Framework &amp; Methodology Governance
          </h2>
          <p className="text-sm text-slate-500 mt-1">
            M11–M24 Integrated Risk, VaR/ES, Backtesting, Greeks &amp; Margin, Credit, Factors, Stress Testing, Limits &amp; Governance
          </p>
        </div>
        <button
          type="button"
          onClick={loadAll}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 shadow-sm"
        >
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {/* Risk Non-Additivity Disclosure */}
      <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 flex items-start gap-3 text-xs text-amber-900">
        <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
        <div>
          <span className="font-semibold">Risk Non-Additivity Disclosure:</span>{' '}
          {integrated?.non_additivity_disclosure ||
            'VaR, Expected Shortfall, Margin Requirement, Liquidation Cost, and Credit/Counterparty Exposure measure distinct economic concepts and are never blindly summed into a single scalar.'}
        </div>
      </div>

      {/* 1. 12-KPI Risk Overview Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-2.5">
        {kpis.map((k) => (
          <button
            key={k.label}
            type="button"
            onClick={() => setActiveTab(k.tab)}
            className="text-left bg-white border border-slate-200 rounded-xl p-3 shadow-sm hover:border-cyan-400 hover:shadow transition-all"
          >
            <div className="text-[11px] font-medium text-slate-500 truncate">{k.label}</div>
            <div className={`text-sm font-bold tabular-nums mt-1 truncate ${k.tone}`}>{k.value}</div>
          </button>
        ))}
      </div>

      {error && <div className="bg-rose-50 border border-rose-200 text-rose-700 rounded-xl p-3.5 text-xs">{error}</div>}
      {notice && (
        <div className="bg-emerald-50 border border-emerald-200 text-emerald-800 rounded-xl px-4 py-2 text-xs font-medium flex justify-between items-center">
          <span>{notice}</span>
          <button type="button" onClick={() => setNotice(null)} className="underline">Dismiss</button>
        </div>
      )}

      {/* 12-Tab Workspace Navigation */}
      <div className="flex flex-wrap gap-1.5 border-b border-slate-200 pb-2">
        {RISK_TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setActiveTab(t.id)}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition-colors border ${
              activeTab === t.id
                ? 'bg-cyan-600 text-white border-cyan-600 shadow-sm'
                : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
            }`}
          >
            {t.label}{' '}
            <span className={`text-[10px] font-normal ml-0.5 ${activeTab === t.id ? 'text-cyan-100' : 'text-slate-400'}`}>
              {t.moduleTag}
            </span>
          </button>
        ))}
      </div>

      {loading ? (
        <div className="text-sm text-slate-500 py-10 text-center">Loading quantitative risk framework...</div>
      ) : (
        <div>
          {activeTab === 'overview' && <RiskOverviewPanel ctx={ctx} />}
          {activeTab === 'var_es' && <VarEsPanel ctx={ctx} />}
          {activeTab === 'backtesting' && <BacktestingPanel ctx={ctx} />}
          {activeTab === 'portfolio_analytics' && <PortfolioAnalyticsPanel ctx={ctx} />}
          {activeTab === 'derivatives_margin' && <DerivativesMarginPanel ctx={ctx} />}
          {activeTab === 'credit_counterparty' && <CreditCounterpartyPanel ctx={ctx} />}
          {activeTab === 'factor_systematic' && <FactorSystematicPanel ctx={ctx} />}
          {activeTab === 'scenarios_stress' && <ScenariosStressPanel ctx={ctx} />}
          {activeTab === 'parameters_m20' && <ParameterConfigsPanel ctx={ctx} />}
          {activeTab === 'methodologies_m21' && <MethodologiesPanel ctx={ctx} />}
          {activeTab === 'limits_breaches' && <LimitsBreachesPanel ctx={ctx} />}
          {activeTab === 'reporting_audit' && <ReportingAuditPanel ctx={ctx} />}
        </div>
      )}
    </div>
  );
};
