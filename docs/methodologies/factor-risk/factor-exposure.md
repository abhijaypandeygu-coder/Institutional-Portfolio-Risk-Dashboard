# `METH_FACTOR_EXP_V1` — Linear Factor Exposure & Active Tracking Error

- **Owning Module:** `M13 — Factor & Systematic Risk Analytics`
- **Implementation:** `backend/app/modules/factor_risk/factor_exposure/`
- **Mathematical Definition:**
  $$R_i = \alpha_i + \beta_i^T F + \epsilon_i, \quad \beta_p = \sum_{i} w_i \beta_i$$
  $$\text{TE}_p = \sqrt{(w_p - w_b)^T \Sigma (w_p - w_b)} = \sqrt{\sigma_{\text{active,sys}}^2 + \sigma_{\text{active,spec}}^2}$$
- **Variables:**
  - $w_i$: Portfolio NAV-based security weights.
  - $\beta_i$: Security factor sensitivity vector.
  - $F$: Factor-return vector; $\Sigma$: Asset or factor-implied covariance matrix.
- **Limitations:** Linear regression exposures assume time-invariant sensitivities over the estimation window and are sensitive to multicollinearity without regularization.
