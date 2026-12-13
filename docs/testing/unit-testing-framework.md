# Unit Testing Framework & Repository Audit (`M29`)

## 1. Repository Test Audit & Coverage Baseline

- **Full Backend Suite Baseline (verified):** **728 passed**, **82.0%** total line coverage across `91,657` statements (`coverage.xml`).
- **Existing Test Distribution:**
  - `backend/tests/unit/`: Isolated, fast unit tests (`test_financial_math.py`, `test_m01_m06_data_reference.py`, `test_m07_m10_portfolio_valuation_performance.py`, `test_m11_m17_quantitative_risk.py`, `test_m18_m30_controls_security.py`, `test_property_invariants_and_determinism.py`)
  - `backend/tests/modules/` (`117` files) & `backend/tests/integration/` (`22` files): Module/API/DB integration suites
  - `backend/tests/regression/` & `backend/tests/performance/`: Regression & benchmark checks
- **Shared Test Utilities & Factories:**
  - Assertions: [assertions.py](../../backend/tests/utils/assertions.py), [numerical_checks.py](../../backend/tests/utils/numerical_checks.py)
  - Factories: [portfolio_factory.py](../../backend/tests/factories/portfolio_factory.py), [market_data_factory.py](../../backend/tests/factories/market_data_factory.py)

## 2. Module-by-Module Unit Testing Status (`M01`–`M30`)

| Group | Modules | Status | Primary Verification Scope |
|---|---|---|---|
| **A — Data & Reference** | `M01`–`M06` | `Partially covered` | Decimal price parsing, tick/OHLC validation, FX conversion (`ROUND_HALF_EVEN`), IST/EST DST timezone conversion, cash dividend factors |
| **B — Portfolio & Valuation** | `M07`–`M10` | `Partially covered` | TWR, Modified Dietz, compounding, bond DCF/day-count, FX forward CIP & swap PV, BSM put-call parity & Black-76 |
| **C — Quantitative Risk** | `M11`–`M17` | `Partially covered` | Gross/net exposure, sample volatility, historical VaR/ES, OLS beta, Sharpe ratio, sample/population covariance, MC correlation PSD repair & Cholesky |
| **D–G — Controls, Security & Ops** | `M18`–`M30` | `Partially covered` | Limit boundary operators & utilization, alert hysteresis & dedup keys, `SecretReference` & RBAC hierarchy, production config & DB isolation |
| **Property & Determinism** | `M29.09`–`M29.10` | `Implemented` | Hypothesis round-trip currency, zero-gain TWR, covariance non-negativity, PSD repair & Cholesky determinism |

## 3. Exact Commands

```bash
# Fast isolated unit suite (no DB startup)
python -m pytest backend/tests/unit -v

# Filter by marker
python -m pytest -m "unit and financial_precision" -v
python -m pytest -m "unit and risk_model" -v
python -m pytest -m "unit and property_based" -v

# Complete backend suite with coverage
python -m pytest backend/tests --cov=backend/app --cov-report=term-missing --cov-report=xml:coverage.xml -q
```
