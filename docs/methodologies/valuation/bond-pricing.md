# `METH_BOND_DCF_V1` — Fixed-Income Bond Valuation, Accrued Interest & Duration

- **Owning Module:** `M09 — Cross-Asset Pricing & Valuation`
- **Implementation:** `backend/app/modules/cross_asset_valuation/fixed_income.py`
- **Mathematical Definition:**
  $$P_{\text{dirty}} = \sum_{k=1}^{M} \frac{CF_k}{(1 + y / f)^{t_k f}}, \quad P_{\text{clean}} = P_{\text{dirty}} - AI$$
  $$D_{\text{mod}} = \frac{D_{\text{Mac}}}{1 + y / f}, \quad D_{\text{Mac}} = \frac{1}{P_{\text{dirty}}} \sum_{k=1}^{M} t_k \cdot PV(CF_k)$$
- **Unit & Day-Count Conventions:**
  - Yield $y$ expressed in decimal annual rate; coupon frequency $f \in \{1, 2, 4, 12\}$.
  - Accrued interest $AI$ follows the instrument's day-count convention (`ACT/ACT`, `ACT/365`, `30/360`).
- **Limitations:** Flat-yield-to-maturity duration assumes parallel infinitesimal curve shifts and ignores embedded call/put optionality.
