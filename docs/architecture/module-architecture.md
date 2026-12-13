# 30-Module Architecture Inventory (v2.0)

This inventory maps the authoritative 30-module Version 2.0 architecture to verified capabilities in the repository. Modules marked `Partially Implemented` have core schemas, services, and APIs present with explicit scope boundaries documented in [Known Limitations](../limitations/README.md).

## Group A — Data and Reference (`M01`–`M06`)

| ID | Module | Primary Responsibility | Verified Status |
|---|---|---|---|
| **M01** | Data Provider Registry & Feed Configuration | Provider registry, capability flags, licensing/coverage metadata | Implemented |
| **M02** | Market Data Ingestion & Streaming | Historical/intraday ingestion pipelines, batching, feed adapters | Implemented |
| **M03** | Data Quality, Validation & Reconciliation | Missing/stale/duplicate checks, control totals, break detection, overrides | Implemented |
| **M04** | Instrument, Security & Reference Master | Canonical security master across equities, FI, FX, derivatives, funds | Implemented |
| **M05** | Corporate Actions & Point-in-Time Data | Splits, dividends, entitlements, and point-in-time reconstruction | Implemented |
| **M06** | Market Reference Data, FX & Curves | FX spot/forward rates, yield curves, calendars, reference inputs | Implemented |

## Group B — Portfolio, Accounting and Valuation (`M07`–`M10`)

| ID | Module | Primary Responsibility | Verified Status |
|---|---|---|---|
| **M07** | Portfolio, Account & Mandate Management | Portfolio hierarchy, accounts, mandates, benchmark assignments | Implemented |
| **M08** | Holdings, Transactions & Accounting Ledger | Trade/settlement accounting, cash ledger, tax lots, P&L, NAV | Implemented |
| **M09** | Cross-Asset Pricing & Valuation | DCF, BSM/Greeks, FX forward/swap valuation, fair-value hierarchy, IPV | Implemented |
| **M10** | Portfolio Performance & Benchmark Analytics | TWR/MWR, Brinson attribution, benchmark rebalancing, look-through | Implemented |

## Group C — Quantitative Risk (`M11`–`M16`)

| ID | Module | Primary Responsibility | Verified Status |
|---|---|---|---|
| **M11** | Portfolio Exposure & Concentration Analytics | Gross/net/active exposure, HHI concentration, sector/country breakdowns | Implemented |
| **M12** | Quantitative Market Risk | Parametric/Historical/MC VaR, Expected Shortfall, EWMA/GARCH volatility | Implemented |
| **M13** | Factor & Systematic Risk Analytics | Factor models, style/sector/country exposures, tracking error decomposition | Implemented |
| **M14** | Derivatives, Greeks & Margin Risk | Option Greeks, delta/gamma/vega sensitivity, margin analytics | Partially Implemented (listed/BSM scope) |
| **M15** | Liquidity & Market Microstructure Analytics | ADV, days-to-liquidate, bid-ask spread & market-impact models | Implemented |
| **M16** | Credit & Counterparty Risk | Credit spreads, PD/LGD assumptions, counterparty exposure metrics | Partially Implemented (issuer/spread scope) |

## Group D — Scenarios and Controls (`M17`–`M19`)

| ID | Module | Primary Responsibility | Verified Status |
|---|---|---|---|
| **M17** | Scenario Analysis & Stress Testing | Historical & hypothetical shocks, sensitivity & multi-factor scenarios | Implemented |
| **M18** | Risk Limits, Policy & Trade Controls | Mandate/risk limits, maker-checker policy controls, pre-trade/post-trade checks | Implemented |
| **M19** | Risk Alerts & Breach Management | Breach detection, severity routing, escalation workflows | Implemented |

## Group E — Calculation, Governance & Operations (`M20`–`M30`)

| ID | Module | Primary Responsibility | Verified Status |
|---|---|---|---|
| **M20** | Calculation Engine & Analytics Orchestration | Deterministic batch/intraday runs, dependency DAGs, immutable snapshots | Implemented |
| **M21** | Model Governance & Independent Validation | Model registry, formal specs, validation lifecycle, challenger models | Implemented |
| **M22** | Data Governance, Lineage & Audit | Immutable audit trails, lineage graphs, certification, regulatory evidence | Implemented |
| **M23** | Quantitative Research & Backtesting | Walk-forward validation, VaR Kupiec/Christoffersen backtesting | Implemented |
| **M24** | Institutional Reporting & Export Engine | Risk/attribution/governance report generation & structured exports | Implemented |
| **M25** | Dashboard, Visualization & Decision Support | React/TypeScript risk workspace, drill-downs, explainable analytics | Implemented |
| **M26** | Identity, Access & Enterprise Security | JWT/RBAC, segregation of duties, encrypted secrets, security headers | Implemented |
| **M27** | Workflow, Approvals & Maker-Checker | Dual-control approvals for overrides, limits, and model promotions | Implemented |
| **M28** | Platform Infrastructure, DevOps & Observability | Structured logging, health/readiness probes, CI/CD, deployment ops | Implemented |
| **M29** | Testing & Quality Engineering | Pytest unit/integration/quantitative validation & doc integrity gates | Implemented |
| **M30** | Operational Resilience, DR & Capacity Management | Backup/restore verification, latency budgets, capacity metrics | Implemented |
