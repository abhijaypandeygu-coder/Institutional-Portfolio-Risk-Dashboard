# `METH_EXP_GROSS_NET_V1` — Portfolio Gross & Net Exposure

- **Owning Module:** `M11 — Portfolio Exposure & Concentration Analytics`
- **Implementation:** `backend/app/modules/infrastructure_platform/testing_infrastructure/reference/math_reference.py` (`calculate_gross_and_net_exposure`)
- **Mathematical Definition:**
  $$E_{\text{gross}} = \sum_{i=1}^{N} |MV_i|, \quad E_{\text{net}} = \sum_{i=1}^{N} MV_i$$
- **Variables:**
  - $MV_i$: Signed mark-to-market position value in reporting currency (long $> 0$, short $< 0$).
- **Limitations:** Does not net economically offsetting derivatives unless delta-adjusted exposure is explicitly selected.
