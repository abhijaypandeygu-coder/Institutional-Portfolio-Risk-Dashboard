# Regression & Bug-Fix Testing Framework (`M29`)

## 1. Architecture & Regression Tiers

| Tier | Scope | Location / Command | Release Policy |
|---|---|---|---|
| **Tier 1 — Fast Critical Regression** | Confirmed bug-fix corpus, golden financial baselines, security & contract guards | `backend/tests/regression` (`~27s`) | **Blocking on every PR** |
| **Tier 2 — Change-Impact Module Suite** | Changed module + downstream consumers via `select_regression_plan(...)` | [regression_governance.py](../../backend/app/modules/quality_validation/regression_governance.py) | **Blocking on PR** |
| **Tier 3 — Full Application Regression** | Complete unit (`27`), contract (`14`), integration (`728+`), and Playwright E2E (`5`) suites | `.github/workflows/ci-cd.yml` | **Blocking before release** |
| **Tier 4 — Extended & Performance** | Latency/throughput benchmarks (`PerformanceBenchmarkService`) | `backend/tests/performance` | **Threshold-monitored** |

---

## 2. Defect-to-Fix Traceability Report (`CONFIRMED_DEFECT_REGISTRY`)

Every confirmed defect in [regression_governance.py](../../backend/app/modules/quality_validation/regression_governance.py) is enforced by an executable permanent test in [test_resolved_defects_corpus.py](../../backend/tests/regression/bug_fixes/test_resolved_defects_corpus.py):

| Defect ID | Module | Severity | Root Cause | Production Fix | Permanent Regression Test | Layer | Latest Result |
|---|---|---|---|---|---|---|---|
| `BUG-M15-001` | `M15`/`M25` | `HIGH` | Open `PositionBook` without `PositionSnapshot` reset `pos_shares` to `0` (`FLAT`) instead of falling back to `PositionValuation.signed_quantity` | `c0df75f` (`liquidity_dashboard_service.py`) | `test_regression_bug_m15_001_open_book_without_snapshot_preserves_long_direction` | Integration Regression | `PASSED` |
| `BUG-M28-002` | `M28` | `HIGH` | `_ensure_additive_columns` emitted SQLite `DATETIME` keyword on PostgreSQL | `c0df75f` (`core/database.py`) | `test_regression_bug_m28_002_additive_columns_use_dialect_aware_timestamp` | Database Regression | `PASSED` |
| `BUG-M26-003` | `M26` | `CRITICAL` | Hardcoded dev secret defaults allowed insecure `ENVIRONMENT=production` startup | `c0df75f` (`core/config.py`) | `test_regression_bug_m26_003_production_rejects_missing_or_placeholder_secrets` | Security Regression | `PASSED` |
| `BUG-M29-004` | `M24`/`M29` | `MODERATE` | Uncleaned `app.dependency_overrides[get_db]` leaked closed async DB sessions into subsequent endpoints | `c0df75f` (`tests/conftest.py`) | `test_regression_bug_m29_004_dependency_overrides_do_not_leak_across_requests` | API Regression | `PASSED` |
| `BUG-M03-005` | `M03`/`M05` | `MODERATE` | Local `date.today()` vs UTC observation timestamp diverged across UTC/IST midnight rollover | `c0df75f` (`test_price_validation.py`) | `test_regression_bug_m03_005_corporate_action_movement_aligns_on_utc_observation_date` | Unit Regression | `PASSED` |
| `BUG-M13-006` | `M13` | `MODERATE` | `Query(default=date.today)` passed uncalled C method object instead of `date`, causing `422` & `PydanticJsonSchemaWarning` (reproduced failing first, then fixed) | `systematic_risk/router.py:187` (`Optional[date] = Query(default=None)`) + `docs/api/openapi.json` | `test_regression_bug_m13_006_systematic_risk_coverage_default_date_and_clean_openapi` | Contract & API Regression | `PASSED` (`0` warnings) |
| `BUG-M20-007` | `M20` | `HIGH` | Concurrent `CalculationEngineService.submit_run` burst sharing an `idempotency_key` hit TOCTOU `IntegrityError` instead of deduplicating | `calculation_engine/service.py` (loop-safe `_get_idempotency_lock` + `IntegrityError` fallback) & SQLite `WAL` (`core/database.py`) | `test_regression_bug_m20_007_concurrent_idempotent_calculation_submissions_deduplicate` | Concurrency Regression | `PASSED` |

---

## 3. Golden Financial Baselines & Module Regression Coverage

Versioned reference fixtures live in [financial_baselines_v1.json](../../backend/tests/regression_fixtures/financial_baselines_v1.json) (`REG-FIN-EXPOSURE-001`, `REG-FIN-BOND-ZCB-002`, `REG-FIN-BSM-CALL-003`, `REG-FIN-DIV-FACTOR-004`) and may only be updated with independent analytical verification and methodology sign-off.

| Module Group | Modules | Regression Classification |
|---|---|---|
| **Data, Reference & Quality** | `M01`–`M06` | `Partially covered` (`BUG-M03-005`, `REG-FIN-DIV-FACTOR-004`, ingestion/quality pipeline & drift contracts) |
| **Portfolio, Accounting & Valuation** | `M07`–`M10` | `Fully covered for identified regression scope` (`REG-FIN-BOND-ZCB-002`, `REG-FIN-BSM-CALL-003`, idempotent roll-forward) |
| **Quantitative Risk & Liquidity** | `M11`–`M17` | `Partially covered` (`REG-FIN-EXPOSURE-001`, `BUG-M15-001`, `BUG-M13-006`, BSM/Beta/Vol latency bounds; exotic OTC/CVA out of v2.0 scope) |
| **Controls, Governance, Reporting & Security** | `M18`–`M30` | `Fully covered for identified regression scope` (`BUG-M26-003`, `BUG-M28-002`, `BUG-M29-004`, DAG provenance, RBAC & Alembic migrations) |

---

## 4. Unresolved Defects & Exact Commands

- **Open Confirmed Production Defects:** `0` unresolved critical/high production defects in committed `HEAD`.
- **Known Limitations:** Live broker order routing and multi-node horizontal clustering remain `Planned` (see [docs/limitations/README.md](../limitations/README.md)).

```bash
# Run Tier 1 permanent bug-fix corpus + financial baselines + performance regression
python -m pytest backend/tests/regression backend/tests/performance -v

# Run only bug-fix reproduction corpus
python -m pytest -m bug_fix_regression -v

# Run only golden financial baseline regressions
python -m pytest -m calculation_regression -v

# Compute change-impact regression plan for modified paths
python -c "import json; from backend.app.modules.quality_validation.regression_governance import select_regression_plan; print(json.dumps(select_regression_plan(['backend/app/modules/cross_asset_valuation/fixed_income.py']), indent=2))"
```
