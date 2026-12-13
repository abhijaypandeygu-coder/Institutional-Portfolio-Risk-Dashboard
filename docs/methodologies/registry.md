# Formal Methodology Registry (`M21`)

This directory stores version-controlled mathematical specifications synchronized with the `M21` Methodology Registry (`backend/app/modules/risk_governance/methodologies/`).

| Methodology ID | Metric | Owning Module | Implementation | Test Suite |
|---|---|---|---|---|
| `METH_HIST_VAR_V2` | Historical VaR ($\alpha=99\%$, 1D) | `M12` | `backend/app/modules/market_risk/value_at_risk/` | `test_quantitative_risk_framework.py` |
| `METH_BSM_GREEKS_V1` | Black-Scholes-Merton Option Price & Greeks | `M14` | `backend/app/modules/derivatives_risk/greeks_math.py` | `test_quantitative_validation_m29.py` |
