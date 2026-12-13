# `METH_BSM_GREEKS_V1` — Black-Scholes-Merton Option Valuation & Greeks

- **Owning Module:** `M14 — Derivatives, Greeks & Margin Risk`
- **Implementation:** `backend/app/modules/derivatives_risk/greeks_math.py` (`compute_bsm_greeks`)
- **Independent Verification:** `test_quantitative_validation_m29.py` (`_independent_bsm_call_price` + central finite-difference Greeks + Put-Call Parity)
- **Mathematical Definition:**
  $$C = S e^{-qT} \Phi(d_1) - K e^{-rT} \Phi(d_2), \quad d_1 = \frac{\ln(S/K) + (r - q + \frac{1}{2}\sigma^2)T}{\sigma\sqrt{T}}, \quad d_2 = d_1 - \sigma\sqrt{T}$$
- **Unit & Scaling Conventions:**
  - `vega` is reported per $1\%$ ($0.01$) change in implied volatility $\sigma$.
  - `theta_daily` is scaled to $1/365$ calendar year; position-level Greeks scale by `quantity * contract_multiplier`.
- **Limitations:** Assumes constant volatility $\sigma$, continuous dividend yield $q$, and frictionless European exercise; unsuitable for American early-exercise or discrete-dividend jumps without numerical tree/PDE extensions.
