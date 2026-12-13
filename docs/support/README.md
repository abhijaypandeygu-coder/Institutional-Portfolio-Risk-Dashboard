# Support & Module Ownership Model

## 1. Ownership & RACI (Solo-Developer Monolith)

Because the platform is engineered and operated by a **solo developer**, all 30 modules (`M01`–`M30`) share a single primary engineering owner, structured by functional domain for clear accountability and future team scaling:

| Domain | Modules | Primary Role | Backup / Review |
|---|---|---|---|
| **Data & Reference** | `M01`–`M06` | Financial Data Engineer | Automated `M03` Control Totals |
| **Portfolio & Valuation** | `M07`–`M10` | Portfolio Accounting & Valuation Lead | `M09` IPV & `M03` NAV Reconciliation |
| **Quantitative Risk & Stress** | `M11`–`M17`, `M23` | Quantitative Risk Architect | `M21` Independent Validation & `M29` Pytest |
| **Controls, Security & Governance** | `M18`–`M19`, `M21`–`M22`, `M26`–`M27` | Governance & Security Architect | `M27` Maker-Checker & `M22` Audit Log |
| **Infrastructure, UI & Ops** | `M20`, `M24`–`M25`, `M28`–`M30` | Platform / SRE Lead | `.github/workflows/ci-cd.yml` Gates |

## 2. Escalation & Incident Response

- **SEV-1 (Data corruption, NAV/Control-Total break, Security breach):** Immediately halt `M20` batch runs, preserve `M22` audit logs, and execute recovery from [Production Operations Runbook](../runbooks/production-operations.md).
- **SEV-2 (Provider feed outage, stale prices, degraded calculation latency):** Fall back to last validated `M03` snapshot, flag affected portfolios as `stale`/`partial`, and triage connector logs.
- **SEV-3 (Non-blocking UI defect, documentation gap):** Log issue and resolve in standard release cycle.
