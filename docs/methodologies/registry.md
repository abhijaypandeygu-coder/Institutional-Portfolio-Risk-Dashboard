# Formal Methodology Registry (`M21`)

This directory stores version-controlled mathematical specifications synchronized with the `M21` Methodology Registry (`backend/app/modules/risk_governance/methodologies/`).

| Methodology ID | Metric | Owning Module | Implementation | Test Suite |
|---|---|---|---|---|
| `METH_EXP_GROSS_NET_V1` | Portfolio Gross & Net Exposure | `M11` | `backend/app/modules/infrastructure_platform/testing_infrastructure/reference/math_reference.py` | `test_quantitative_validation_m29.py` |
| `METH_HIST_VAR_V2` | Historical VaR ($\alpha=99\%$, 1D) | `M12` | `backend/app/modules/market_risk/value_at_risk/` | `test_quantitative_risk_framework.py` |
| `METH_HIST_ES_V2` | Historical Expected Shortfall ($\alpha=99\%$, 1D) | `M12` | `backend/app/modules/market_risk/expected_shortfall/` | `test_quantitative_risk_framework.py` |
| `METH_FACTOR_EXP_V1` | Linear Factor Exposure & Tracking Error | `M13` | `backend/app/modules/factor_risk/factor_exposure/` | `test_factor_benchmark_attribution.py` |
| `METH_BOND_DCF_V1` | Fixed-Income Bond Clean/Dirty Price & Duration | `M09` | `backend/app/modules/cross_asset_valuation/fixed_income.py` | `test_cross_asset_valuation.py` |
| `METH_BSM_GREEKS_V1` | Black-Scholes-Merton Option Price & Greeks | `M14` | `backend/app/modules/derivatives_risk/greeks_math.py` | `test_quantitative_validation_m29.py` |
