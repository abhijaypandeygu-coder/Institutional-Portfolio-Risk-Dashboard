# Integration Testing Framework & Interface Matrix (`M29`)

## 1. Repository Integration Audit

- **Existing Domain Integration Suites (`backend/tests/integration/` & `backend/tests/modules/`):**
  - `23` top-level integration suites covering multi-asset coverage (`M01`–`M06`), reconciliation & control totals (`M03`), position accounting (`M08`), cross-asset & IPV valuation (`M09`), factor/benchmark attribution (`M10`/`M13`), quantitative risk (`M11`–`M17`), calculation orchestration (`M20`), formal methodologies & model governance (`M21`), audit/lineage/controls (`M22`/`M23`/`M27`), explainable UX (`M25`), enterprise security (`M26`), production ops & resilience (`M28`/`M30`).
- **Structured Integration Extensions Added:**
  - **Shared Fixtures:** [conftest.py](../../backend/tests/integration/conftest.py) (`api_client`, `db_session`, `auth_headers`, `unique_tag`, `postgres_engine`)
  - **Alembic Migration Infrastructure:** [alembic.ini](../../alembic.ini), [env.py](../../backend/alembic/env.py), [0001_initial_baseline_schema.py](../../backend/alembic/versions/0001_initial_baseline_schema.py)
  - **Database, Transactions & PostgreSQL Dialect (`M29.02`):** [test_transactions_constraints_and_migrations.py](../../backend/tests/integration/database/test_transactions_constraints_and_migrations.py)
  - **OpenAPI, RBAC Errors & Provider Contracts (`M29.04` & `M29.12`):** [test_openapi_and_provider_contracts.py](../../backend/tests/integration/contracts/test_openapi_and_provider_contracts.py)
  - **Data Ingestion & Quality Pipeline (`M01`→`M04`→`M02`→`M03`):** [test_m01_m06_data_pipeline_integration.py](../../backend/tests/integration/pipelines/test_m01_m06_data_pipeline_integration.py)
  - **Portfolio, Roll-Forward, Valuation & Liquidity Pipeline (`M07`→`M08`→`M09`→`M15`/`M25`):** [test_m07_m17_portfolio_valuation_risk_pipeline.py](../../backend/tests/integration/pipelines/test_m07_m17_portfolio_valuation_risk_pipeline.py)
  - **Calculation DAG, Provenance, Failure & Export Pipeline (`M20`↔`M21`/`M22`, `M24`):** [test_m18_m30_controls_jobs_reporting_pipeline.py](../../backend/tests/integration/pipelines/test_m18_m30_controls_jobs_reporting_pipeline.py)

## 2. Module-to-Module Integration Coverage Matrix

| Workflow Path | Source → Target | Interface / API | Status | Latest Result |
|---|---|---|---|---|
| **1. Provider → Ingestion → Quality → Mapping** | `M01` → `M02` → `M03` → `M04` | `/api/v1/feeds`, `/api/v1/instruments/`, `/api/v1/market-data/start`, `/api/v1/quality/price-validation/validate` | `Fully covered for identified integration scope` | `PASSED` |
| **2. Portfolio → Trades → Positions & Roll-Forward** | `M07` → `M08` | `/api/v1/portfolios`, `PositionManagementService`, `/api/v1/positions/{id}/snapshot` | `Fully covered for identified integration scope` | `PASSED` |
| **3. Holdings → Pricing/FX → Valuation** | `M08` → `M06`/`M09` | `PositionValuation` + `test_cross_asset_valuation.py` + `test_independent_valuation_m09.py` | `Fully covered for identified integration scope` | `PASSED` |
| **4. Holdings & Valuation → Exposure & Liquidity Risk** | `M08`/`M09` → `M11`/`M15`/`M25` | `LiquidityDashboardService`, `test_quantitative_risk_framework.py` | `Partially covered` (exotic OTC/CVA out of scope) | `PASSED` |
| **5. Calculation Engine → Model Governance → Snapshots** | `M20` ↔ `M21` | `/api/v1/calculations/definitions`, `/api/v1/calculations`, `test_risk_model_governance_m21.py` | `Fully covered for identified integration scope` | `PASSED` |
| **6. Risk Outputs → Risk Limits → Alerts** | `M11`–`M16` → `M18` → `M19` | `test_institutional_controls.py`, `backend/tests/modules/risk_limits/`, `risk_alerts/` | `Partially covered` | `PASSED` |
| **7. Source Records → Reconciliation → Control Totals** | `M03` ↔ `M08` → `M22` | `test_data_quality_reconciliation.py`, `test_reconciliation_control_totals_m03.py` | `Fully covered for identified integration scope` | `PASSED` |
| **8. Persisted Results → Reporting & Exports** | `M24` ↔ `M25` | `/api/v1/exports/datasets`, `/api/v1/exports` (`CSV`, `XLSX`, `PDF`, `ExportAuditEvent`) | `Fully covered for identified integration scope` | `PASSED` |
| **9. Authentication → Authorization → Protected APIs** | `M26` → `M27` | `X-API-Key` RBAC (`401`/`403`/`201`), `test_enterprise_security.py` | `Fully covered for identified integration scope` | `PASSED` |
| **10. Database Transactions, Migrations & PG Dialect** | `M28`/`M29` → PostgreSQL / SQLite | Savepoints, rollback, Alembic `0001_baseline`, `NUMERIC(28,8)` / `TIMESTAMPTZ` | `Fully covered` (PG dialect skipped locally if `TEST_POSTGRES_URL` unset; runs in CI) | `PASSED` (`1 SKIPPED` locally) |

## 3. Skipped Tests & Remaining Gaps

- **`test_postgresql_dialect_numeric_timestamptz_and_schema`:** Skips locally when `TEST_POSTGRES_URL` is unset and no PostgreSQL server is listening on `localhost:5432`; runs automatically against `postgres:15-alpine` in `.github/workflows/ci-cd.yml`.
- **Live Broker Order Execution:** Not executed in integration tests because live broker routing is intentionally disabled/out-of-scope in v2.0.

## 4. Exact Execution Commands

```bash
# Run new structured DB, contract, and cross-module pipeline integration suites
python -m pytest backend/tests/integration/database backend/tests/integration/contracts backend/tests/integration/pipelines -v

# Run by integration category marker
python -m pytest -m db_integration -v
python -m pytest -m contract_integration -v
python -m pytest -m pipeline_integration -v

# Run PostgreSQL migration & dialect gate (when PostgreSQL is running)
export TEST_POSTGRES_URL="postgresql+asyncpg://test_user:pass@localhost:5432/portfolio_risk_test"
export SYNC_DATABASE_URL="postgresql+psycopg2://test_user:pass@localhost:5432/portfolio_risk_test"
alembic upgrade head
python -m pytest -m postgres_integration -v

# Run complete integration directory
python -m pytest backend/tests/integration -v
```
