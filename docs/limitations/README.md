# Known Limitations & Honest Feature Matrix

This document records verified implementation boundaries so users, reviewers, and auditors do not over-claim platform capabilities.

## 1. Capability Status Matrix

| Capability | Status | Scope & Verified Boundaries |
|---|---|---|
| **Global Equities & ETFs** | `Implemented` | NSE, BSE, NYSE, NASDAQ reference data, corporate actions (`M05`), holdings (`M08`), VaR/ES (`M12`), factor risk (`M13`) |
| **Fixed Income & FX** | `Implemented` | Bond DCF pricing (`METH_BOND_DCF_V1`), yield curves, FX spot/forward valuation (`M06`/`M09`) |
| **Listed Options & Greeks** | `Partially Implemented` | Black-Scholes-Merton Greeks (`METH_BSM_GREEKS_V1`) implemented; exotic path-dependent OTC payoffs and full clearinghouse margining are `Planned` |
| **Credit & Counterparty Risk** | `Partially Implemented` | Issuer spread and PD/LGD assumptions (`M16`) implemented; full CVA/DVA Monte Carlo netting-set simulation is `Planned` |
| **Private / Illiquid Assets** | `Partially Implemented` | Manual/model valuation overrides with IPV & fair-value hierarchy (`M09`); automated private-fund cashflow pacing is `Planned` |
| **Live Order Execution** | `Planned` | Architecture is live-capable via `M18` pre-trade controls, but production broker order-routing connectors are disabled/not bundled |
| **Distributed Multi-Node Cluster** | `Planned` | Intentionally local-first modular monolith ([ADR-001](../architecture/decisions/ADR-001-modular-monolith.md)) |

## 2. Operational Constraints & Workarounds

- **Solo-Developer Operations:** Automated `M03` control totals and `M20` deterministic snapshots reduce manual toil, but SEV-1 incidents require manual intervention per [Production Operations Runbook](../runbooks/production-operations.md).
- **External Data Licensing:** API connectivity in `M01`/`M02` does not guarantee complete historical coverage; `M03` explicitly flags `partial`, `delayed`, or `unavailable` coverage states.
