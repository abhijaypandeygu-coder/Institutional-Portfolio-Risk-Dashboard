# `METH_HIST_ES_V2` — Historical Expected Shortfall (ES)

- **Owning Module:** `M12 — Quantitative Market Risk`
- **Implementation:** `backend/app/modules/market_risk/expected_shortfall/`
- **Sign Convention:** Positive-loss convention ($\text{ES}_{\alpha} \ge \text{VaR}_{\alpha} > 0$ for tail losses).
- **Mathematical Definition:**
  $$\text{ES}_{\alpha}(L) = \mathbb{E}[L \mid L \ge \text{VaR}_{\alpha}(L)]$$
- **Variables:**
  - $L$: 1-day portfolio loss random variable in reporting currency.
  - $\alpha \in (0, 1)$: Tail confidence level (e.g., $0.975$, $0.99$).
- **Assumptions:** Tail observations are drawn from the same empirical lookback distribution as $\text{VaR}_{\alpha}$; quantile boundary ties use fractional tail-weight interpolation rather than copying scalar VaR.
- **Limitations:** Tail sample size is small (e.g., 2–3 observations at $\alpha=0.99$ over $N=252$ days), increasing estimation variance.
