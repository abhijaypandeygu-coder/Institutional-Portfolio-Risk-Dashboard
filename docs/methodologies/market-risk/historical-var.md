# `METH_HIST_VAR_V2` — Historical Simulation Value at Risk (VaR)

- **Owning Module:** `M12 — Quantitative Market Risk`
- **Sign Convention:** Positive-loss convention ($L = -\Delta V$, so $\text{VaR}_{\alpha} > 0$ represents a loss).
- **Mathematical Definition:**
  $$\text{VaR}_{\alpha}(L) = Q_{\alpha}(L) = \inf \{ l \in \mathbb{R} : F_L(l) \ge \alpha \}$$
- **Variables:**
  - $L$: 1-day portfolio loss random variable in portfolio reporting currency.
  - $\alpha \in (0, 1)$: Confidence level (e.g., $0.95$, $0.99$).
  - $N$: Lookback window length in trading days (default $252$).
- **Assumptions:** Historical return shocks are representative of near-term joint asset return behavior; missing observations are never coerced to zero.
- **Limitations:** VaR is a quantile threshold, not a maximum possible loss, and is non-subadditive in general; historical simulation reacts slowly to regime shifts.
