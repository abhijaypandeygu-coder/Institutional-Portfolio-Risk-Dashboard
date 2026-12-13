# Contract & Schema Testing Framework (`M29`)

## 1. Repository Contract & Schema Audit

- **HTTP API & OpenAPI Surface:** `1,156` schema-included FastAPI routes (`app.routes`) verified 1:1 against both live `app.openapi()` and published [openapi.json](../api/openapi.json), with `1,896` Pydantic v2 component schemas.
- **Database Schema & Financial Precision:** `930` SQLAlchemy tables (`Base.metadata.tables`) containing `2,376` `Numeric` columns and **0** binary `Float` violations across authoritative accounting and valuation columns (`signed_market_value*`, `signed_cost_basis*`, `unrealized_pnl*`, `realized_pnl*`, `net_signed_quantity`, `settled_quantity`, `mark_price`).
- **Centralized Error Contract:** `setup_exception_handlers(app)` in [exception_handlers.py](../../backend/app/modules/infrastructure_platform/backend_api/exception_handlers.py) enforces `APIErrorEnvelope` (`error.code`, `error.message`, `error.details`, `error.request_id`) across `400`, `401`, `403`, `404`, `405`, `409`, `422`, and `500` responses without leaking stack traces or secrets.

## 2. Authoritative Contract Inventory & Producer-Consumer Matrix

Version-controlled baseline metadata lives in [contract_testing.py](../../backend/app/modules/quality_validation/contract_testing.py) and [contract_registry_v1.json](../../backend/tests/contract_artifacts/contract_registry_v1.json):

| Contract ID | Category | Producer → Consumer | Owner | Version | Status | Latest Result |
|---|---|---|---|---|---|---|
| `CTR-API-ERROR-V1` | `API` | `M27/backend_api` → `M25` & API Clients | `M27` | `1.0.0` | `Fully covered for identified contract scope` | `PASSED` |
| `CTR-MOD-M01-M02-V1` | `MODULE` | `M01` (`FeedResponse`) → `M02` (`StartIngestionRequest`) | `M01` | `1.0.0` | `Fully covered for identified contract scope` | `PASSED` |
| `CTR-MOD-M02-M03-V1` | `MODULE` | `M02` → `M03` (`PriceObservationInput`) | `M03` | `1.0.0` | `Fully covered for identified contract scope` | `PASSED` |
| `CTR-MOD-M08-M09-V1` | `MODULE` | `M08` (`PositionSnapshotResponse`) → `M09` (`PositionValuation`) | `M08` | `1.0.0` | `Fully covered for identified contract scope` | `PASSED` |
| `CTR-CALC-M20-RUN-V1` | `JOB_EVENT` | `M20` (`CalculationRunSubmitRequest` / `SnapshotResponse`) → `M09`–`M22` | `M20` | `1.0.0` | `Fully covered for identified contract scope` | `PASSED` |
| `CTR-UX-METRIC-V1` | `CALCULATION` | `M11`–`M17`/`M20` → `M24`/`M25` (`ExplainableMetricEnvelope`) | `M25` | `1.0.0` | `Fully covered for identified contract scope` | `PASSED` |
| `CTR-RPT-EXPORT-V1` | `REPORTING` | `M24` (`DATASET_DEFINITIONS` / `ExportCreateRequest`) → `M25`/Auditors | `M24` | `1.0.0` | `Fully covered for identified contract scope` | `PASSED` |
| `CTR-PRV-EXT-ENVELOPE-V1` | `PROVIDER` | External Adapters (FRED/SEC/FMP/Upstox) → `M02`/`M03` | `M02` | `1.0.0` | `Fully covered for identified contract scope` | `PASSED` |
| `CTR-DB-PG-NUMERIC-V1` | `DATABASE` | SQLAlchemy `Base.metadata` ↔ PostgreSQL `information_schema` | `M28`/`M29` | `1.0.0` | `Fully covered` (skips locally if `TEST_POSTGRES_URL` unset; runs in CI) | `PASSED` (`1 SKIPPED` locally) |

## 3. Schema Diff, Breaking-Change Classification & Deprecation Policy

`compare_json_schemas(...)` in [contract_testing.py](../../backend/app/modules/quality_validation/contract_testing.py) classifies schema evolution before deployment:
- **`IDENTICAL` / `BACKWARD_COMPATIBLE`:** Optional field additions (`requires_migration = False`).
- **`POTENTIALLY_BREAKING`:** Narrowed numeric/string bounds (`minimum` / `minLength` increased) or enum value additions requiring consumer review.
- **`BREAKING` (CI Release Blocker):** Removed fields, new mandatory fields without defaults, incompatible field type changes (e.g., Decimal string → float), removed enum values, or semantic unit/sign-convention drift (e.g., `LOSS_POSITIVE_USD` → `PNL_SIGNED_USD`).
- **Deprecated & Unsupported Contracts:** Currently `0` active deprecated contracts (`v1` is the sole supported API major version; live broker order-routing contracts are unimplemented/unsupported in v2.0).

## 4. Exact Execution Commands

```bash
# Run full Contract & Schema Testing suite
python -m pytest backend/tests/contracts --junitxml=junit-contracts.xml -v

# Run individual contract categories
python -m pytest backend/tests/contracts -m api_contract -v
python -m pytest backend/tests/contracts -m "schema_contract or db_contract" -v
python -m pytest backend/tests/contracts -m "module_contract or provider_contract" -v
python -m pytest backend/tests/contracts -m "job_contract or reporting_contract or compatibility_contract" -v

# Regenerate / verify OpenAPI specification artifact
python -c "import json; from backend.app.main import app; open('docs/api/openapi.json','w',encoding='utf-8').write(json.dumps(app.openapi(), indent=2))"
```
