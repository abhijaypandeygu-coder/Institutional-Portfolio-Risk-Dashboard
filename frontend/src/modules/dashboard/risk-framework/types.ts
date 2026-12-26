export type RiskTabId =
  | 'overview'
  | 'var_es'
  | 'backtesting'
  | 'portfolio_analytics'
  | 'derivatives_margin'
  | 'credit_counterparty'
  | 'factor_systematic'
  | 'scenarios_stress'
  | 'parameters_m20'
  | 'methodologies_m21'
  | 'limits_breaches'
  | 'reporting_audit';

export interface RiskTabDef {
  id: RiskTabId;
  label: string;
  moduleTag: string;
}

export const RISK_TABS: readonly RiskTabDef[] = [
  { id: 'overview', label: 'Overview', moduleTag: 'M11–M21' },
  { id: 'var_es', label: 'VaR & ES', moduleTag: 'M12' },
  { id: 'backtesting', label: 'Validation & Backtesting', moduleTag: 'M12/M21' },
  { id: 'portfolio_analytics', label: 'Portfolio Analytics', moduleTag: 'M11/M12' },
  { id: 'derivatives_margin', label: 'Greeks & Margin', moduleTag: 'M14' },
  { id: 'credit_counterparty', label: 'Credit & Counterparty', moduleTag: 'M16' },
  { id: 'factor_systematic', label: 'Factor & Systematic', moduleTag: 'M13' },
  { id: 'scenarios_stress', label: 'Scenarios & Stress', moduleTag: 'M17' },
  { id: 'parameters_m20', label: 'Parameter Configs', moduleTag: 'M20' },
  { id: 'methodologies_m21', label: 'Methodologies', moduleTag: 'M21' },
  { id: 'limits_breaches', label: 'Limits & Breaches', moduleTag: 'M18/M19' },
  { id: 'reporting_audit', label: 'Reporting & Audit', moduleTag: 'M22/M24' },
] as const;

export interface RiskHolding {
  instrument_id: string;
  symbol: string;
  sector?: string;
  position_notional: number;
  weight_pct: number;
  liquidity_score?: number | null;
}

export interface RiskAlertEvent {
  event_id?: string;
  title: string;
  severity?: string;
  category?: string;
  timestamp?: string;
}

export interface BacktestItem {
  exception_count?: number;
  exception_rate?: number | string;
}

export interface IntegratedRiskPayload {
  currency?: string;
  non_additivity_disclosure?: string;
  discrepancies?: unknown[];
  market_risk?: {
    latest_backtests?: BacktestItem[];
    var_es_endpoint?: string;
  };
  factor_and_residual_risk?: {
    systematic_endpoint?: string;
    idiosyncratic_endpoint?: string;
    decomposition_rule?: string;
  };
  derivatives_and_margin?: {
    portfolio_greeks?: {
      positions_count?: number;
      delta?: string | number;
      gamma?: string | number;
      vega?: string | number;
      theta_daily?: string | number;
      rho?: string | number;
    };
    actual_external_margin?: { initial_margin?: string | number; source?: string } | null;
    internal_estimated_margin?: { initial_margin?: string | number } | null;
  };
  credit_and_counterparty?: {
    counterparty_count?: number;
    total_gross_exposure?: string | number;
    total_net_collateralized_exposure?: string | number;
    total_potential_future_exposure?: string | number;
    total_simplified_ecl?: string | number;
  };
}

export interface RiskConfigItem {
  config_id: string;
  methodology: string;
  confidence_level: string | number;
  holding_horizon_days: number;
  lookback_observations: number;
  weighting_scheme: string;
  distribution_assumption: string;
  version: number;
  approval_status: string;
}

export interface RiskMethodologyItem {
  methodology_id: string;
  methodology_code: string;
  methodology_name: string;
  owner?: string;
  current_version: number;
  approval_status: string;
}

export interface RiskContextData {
  portfolioId: string;
  currency: string;
  totalNav: number | null;
  holdings: RiskHolding[];
  hhi: number | null;
  weightedLiquidityScore: number | null;
  weightedSpreadBps: number | null;
  fullLiquidationCost: number | null;
  activeAlerts: RiskAlertEvent[];
  integrated: IntegratedRiskPayload | null;
  configs: RiskConfigItem[];
  methodologies: RiskMethodologyItem[];
  onRefresh: () => Promise<void>;
  onNotice: (msg: string) => void;
  onError: (msg: string) => void;
}

export const SCENARIO_CATALOG = [
  { id: 'HIST-2008', name: '2008 Global Financial Crisis', category: 'Historical', shock: 'Equity -45%, Credit +350 bps, Vol +180%', status: 'Ready' },
  { id: 'HIST-2020', name: '2020 COVID Liquidity Shock', category: 'Historical', shock: 'Equity -34%, Spreads +220 bps, VIX 82', status: 'Ready' },
  { id: 'HYP-CRASH', name: 'Market Crash Scenario', category: 'Hypothetical', shock: 'Broad Equity -25%, Beta-weighted', status: 'Ready' },
  { id: 'HYP-RATE', name: 'Interest Rate Shock (+200 bps)', category: 'Hypothetical', shock: 'Parallel yield curve +200 bps', status: 'Ready' },
  { id: 'HYP-FX', name: 'Currency Shock (USD/INR +8%)', category: 'Hypothetical', shock: 'FX spot +8%, EM outflow', status: 'Ready' },
  { id: 'HYP-EQ', name: 'Equity Market Shock (-15%)', category: 'Hypothetical', shock: 'US/IN Equities -15%', status: 'Ready' },
  { id: 'HYP-SEC', name: 'Sector-Specific Shock (Tech/Auto -20%)', category: 'Hypothetical', shock: 'Sector concentration -20%', status: 'Ready' },
  { id: 'HYP-VOL', name: 'Volatility Shock (VIX +100%)', category: 'Hypothetical', shock: 'Implied Vol doubled', status: 'Ready' },
  { id: 'HYP-LIQ', name: 'Liquidity Crisis Scenario', category: 'Hypothetical', shock: 'Bid-ask ×5, ADV -60%', status: 'Ready' },
  { id: 'REV-VAR', name: 'Reverse Stress Test (NAV -15%)', category: 'Reverse Stress', shock: 'Solves min shock causing 15% drawdown', status: 'Ready' },
] as const;

export const REPORT_CATALOG = [
  { id: 'DAILY_RISK', name: 'Daily Risk Report', module: 'M12/M24', format: 'PDF / CSV / XLSX' },
  { id: 'PORTFOLIO_RISK', name: 'Portfolio Risk Report', module: 'M11/M12', format: 'PDF / CSV / XLSX' },
  { id: 'VAR_ES', name: 'VaR and ES Report', module: 'M12', format: 'PDF / CSV / XLSX' },
  { id: 'STRESS_TEST', name: 'Stress Testing Report', module: 'M17', format: 'PDF / CSV / XLSX' },
  { id: 'GREEKS_MARGIN', name: 'Greeks and Margin Report', module: 'M14', format: 'PDF / CSV / XLSX' },
  { id: 'CREDIT_RISK', name: 'Credit Risk Report', module: 'M16', format: 'PDF / CSV / XLSX' },
  { id: 'COUNTERPARTY_EXP', name: 'Counterparty Exposure Report', module: 'M16', format: 'PDF / CSV / XLSX' },
  { id: 'MODEL_VAL', name: 'Model Validation Report', module: 'M21', format: 'PDF / CSV / XLSX' },
  { id: 'LIMIT_BREACH', name: 'Risk Limit Breach Report', module: 'M18/M19', format: 'PDF / CSV / XLSX' },
  { id: 'METH_CHANGE', name: 'Methodology Change Report', module: 'M21/M22', format: 'PDF / CSV / XLSX' },
] as const;

export const LIMIT_CATEGORIES = [
  'Portfolio-Level Risk Limit',
  'Position-Level Risk Limit',
  'Sector Exposure Limit',
  'Concentration Limit (HHI)',
  'VaR Limit (95% / 99%)',
  'Expected Shortfall Limit',
  'Volatility Limit',
  'Drawdown Limit',
  'Leverage Limit',
  'Margin Utilization Limit',
  'Counterparty Exposure Limit',
  'Liquidity Risk Limit',
] as const;

export function fmtMoney(val: number | null | undefined, currency: string): string {
  if (val === null || val === undefined || !Number.isFinite(val)) return 'Not Computed';
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: /^[A-Z]{3}$/.test(currency) ? currency : 'USD',
    maximumFractionDigits: 2,
  }).format(val);
}
