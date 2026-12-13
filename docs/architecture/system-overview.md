# System Architecture Overview

The **Institutional Portfolio Risk Dashboard (v2.0)** is a **local-first modular monolith** engineered in Python (FastAPI, SQLAlchemy 2.x, Pydantic 2.x) and TypeScript (React, Vite), backed by PostgreSQL. It provides multi-asset portfolio accounting, cross-asset valuation, quantitative market/factor/derivatives/liquidity/credit risk analytics, stress testing, reconciliation, governance, and institutional reporting.

## 1. High-Level System Context

```mermaid
flowchart LR
    Analyst["Portfolio Manager / Risk Analyst"] -->|"HTTPS / Localhost UI"| Frontend["React + TypeScript SPA"]
    Frontend -->|"REST JSON + JWT/RBAC"| API["FastAPI Modular Monolith (1156 Paths)"]
    Providers["External Market & Reference Feeds (NSE/BSE/US/FX)"] -->|"M01/M02 Connectors"| API
    API -->|"SQLAlchemy 2.x / NUMERIC"| DB[("PostgreSQL (930 Tables)")]
    API -->|"M20 Deterministic Jobs"| Calc["NumPy / pandas / SciPy / statsmodels"]
    API -->|"M22 / M24 Exports"| Reports["Audit Logs, Lineage & Institutional Reports"]
```

## 2. End-to-End Data & Calculation Flow

```mermaid
flowchart TD
    M01["M01-M02: Feed Registry & Ingestion"] --> M03["M03: Data Quality, Validation & Control Totals"]
    M04["M04-M06: Security Master, Corporate Actions & FX/Curves"] --> M03
    M03 --> M08["M07-M08: Portfolios, Holdings & Accounting Ledger"]
    M08 --> M09["M09: Cross-Asset Pricing & Fair Value"]
    M09 --> M10["M10: Performance & Benchmark Attribution"]
    M09 --> M11["M11-M17: Exposure, VaR/ES, Factor, Greeks, Liquidity, Credit & Stress"]
    M11 --> M18["M18-M19: Risk Limits, Policy Controls & Alerts"]
    M20["M20: Calculation Engine & Snapshots"] --> M11
    M21["M21-M22: Model Governance, Lineage & Audit"] --> M20
    M26["M26: Identity, RBAC & Security"] -.->|"Enforces AuthZ"| M18
```

## 3. Architectural Principles

1. **Modular Monolith over Microservices:** Domain boundaries (`M01`–`M30`) are enforced via Python package/service separation inside a single deployable FastAPI process (`backend/app/main.py`) to keep local-first operations maintainable for a solo developer.
2. **Deterministic & Reproducible Analytics:** `M20` pins random seeds, model versions (`M21`), and input snapshots so VaR, ES, stress tests, and valuations are bit-reproducible.
3. **Financial Precision & Timezone Discipline:** Monetary, quantity, and price columns use `NUMERIC`/`Decimal` rather than binary floating-point in persistence layers, and all timestamps are UTC-aware.
4. **Control-Total & Reconciliation Gatekeeping:** `M03` reconciles holdings, cash, prices, and NAV against `M08` accounting records before downstream risk/reporting consumption.

## 4. Related Architecture Documents

- [30-Module Inventory & Status](module-architecture.md)
- [ADR-001: Modular Monolith & Local-First Deployment](decisions/ADR-001-modular-monolith.md)
- [Data Dictionary Overview](../data-dictionary/README.md)
- [API & OpenAPI Reference](../api/README.md)
