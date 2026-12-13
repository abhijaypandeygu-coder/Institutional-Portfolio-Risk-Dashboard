# API & Schema Documentation

The backend exposes a FastAPI REST API (`backend/app/main.py`) with **1,156 OpenAPI paths** and **1,896 Pydantic v2 schemas**.

## 1. Exported OpenAPI Specification

- **Machine-Readable Spec:** [openapi.json](openapi.json)
- **Interactive Swagger UI (Local):** `http://localhost:8000/docs`
- **ReDoc (Local):** `http://localhost:8000/redoc`

## 2. Authentication & Authorization (`M26`)

- **Mechanism:** Bearer JWT tokens issued by `M26` Identity & Access endpoints.
- **RBAC & Segregation of Duties:** Sensitive operations (manual price overrides, risk-limit changes, model promotions, control-total sign-offs) enforce role checks and maker-checker dual control (`M27`).
- **Security Headers:** API responses include standard security headers enforced by middleware in `backend/app/main.py`.

## 3. Standard Error Contract

All HTTP 4xx/5xx responses follow FastAPI / Pydantic v2 structured JSON error envelopes (`detail`, status code, and validation field locations for `422 Unprocessable Entity`).

| Status | Meaning | Common Cause |
|---|---|---|
| `400` | Bad Request | Invalid business state or failed reconciliation precondition |
| `401` | Unauthorized | Missing or expired JWT bearer token |
| `403` | Forbidden | Insufficient RBAC role or maker-checker self-approval attempt |
| `404` | Not Found | Unknown canonical ID (`portfolio_id`, `instrument_id`, `run_id`) |
| `422` | Validation Error | Pydantic v2 schema or `Decimal`/date format violation |
| `500` | Internal Error | Unhandled server exception (logged with correlation ID via `M28`) |

## 4. External Provider Contracts

Provider integration specs and feed mappings are documented in:
- [Feed Registry](../feed_registry/)
- [External Data Coverage](../external_data/)
- [Market Data Ingestion](../market_data_ingestion/)
