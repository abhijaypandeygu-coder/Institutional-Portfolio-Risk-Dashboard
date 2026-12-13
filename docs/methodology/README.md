# Quantitative Methodology Guide

All material financial, valuation, and quantitative risk calculations are governed under **M21 (Model Governance & Independent Validation)** and paired with formal mathematical specifications in [docs/methodologies/](../methodologies/registry.md).

## 1. Formal Methodology Registry

The authoritative methodology specifications currently registered in [docs/methodologies/registry.md](../methodologies/registry.md) cover:

| Methodology ID | Domain | Specification |
|---|---|---|
| `METH_EXP_GROSS_NET_V1` | Portfolio Exposure (`M11`) | [Gross & Net Exposure](../methodologies/portfolio/gross-net-exposure.md) |
| `METH_HIST_VAR_V2` | Market Risk (`M12`) | [Historical Simulation VaR](../methodologies/market-risk/historical-var.md) |
| `METH_HIST_ES_V2` | Market Risk (`M12`) | [Historical Expected Shortfall](../methodologies/market-risk/expected-shortfall.md) |
| `METH_FACTOR_EXP_V1` | Factor Risk (`M13`) | [Factor Exposure & Risk Decomposition](../methodologies/factor-risk/factor-exposure.md) |
| `METH_BOND_DCF_V1` | Valuation (`M09`) | [Fixed Income Bond DCF Pricing](../methodologies/valuation/bond-pricing.md) |
| `METH_BSM_GREEKS_V1` | Derivatives (`M09`/`M14`) | [Black-Scholes-Merton & Greeks](../methodologies/derivatives/bsm-greeks.md) |

## 2. Model Governance & Reproducibility (`M20` / `M21`)

1. **Versioned Execution:** Every `M20` calculation run records the `model_version`, input snapshot ID, and deterministic random seed (for Monte Carlo simulations).
2. **Independent Validation:** `M21` tracks validation status, challenger comparisons, backtesting results (`M23` Kupiec/Christoffersen tests), and maker-checker approval before production promotion.
3. **Domain Documentation:** Additional implementation notes live in [Market Risk](../market_risk/), [Factor Risk](../factor_risk/), [Market Microstructure](../market_microstructure/), [Performance](../performance/), and [Scenario Analysis](../scenario_analysis/).
