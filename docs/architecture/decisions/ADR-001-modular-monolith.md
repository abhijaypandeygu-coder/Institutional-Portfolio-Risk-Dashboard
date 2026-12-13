# ADR-001: Modular Monolith & Local-First Deployment

- **Status:** Accepted
- **Date:** 2026-12-13
- **Affected Modules:** All (`M01`–`M30`)

## Context

The Institutional Portfolio Risk Dashboard is engineered and operated primarily by a solo developer while targeting institutional-grade quantitative rigor, auditability, and multi-asset coverage. A distributed microservices topology (Kubernetes, separate message brokers, multiple service databases) would introduce operational overhead, distributed transaction complexity, and debugging friction without providing proportional value in a local-first deployment.

## Decision

1. **Modular Monolith:** All 30 domain modules (`M01`–`M30`) run within a single FastAPI application (`backend/app/main.py`) backed by a single PostgreSQL database (`Base.metadata`, `930` tables).
2. **Strict Logical Boundaries:** Modules communicate through explicit service interfaces and canonical identifiers (`instrument_id`, `portfolio_id`, `calculation_run_id`) rather than cross-module ad-hoc mutations.
3. **Local-First Extensibility:** Background jobs (`M20`), authentication (`M26`), and observability (`M28`) run cleanly on a single host using PostgreSQL and local processes, with clean abstraction boundaries for future enterprise scaling.

## Consequences

### Positive
- Single-command local startup, atomic database transactions across accounting (`M08`) and governance (`M22`), and straightforward end-to-end testing via Pytest.
- Zero network serialization overhead between pricing (`M09`), risk (`M12`–`M17`), and orchestration (`M20`).

### Negative / Trade-offs
- Heavy numerical workloads share host CPU/RAM with API serving unless scheduled off-peak or capped by `M20`/`M30` concurrency controls.
- Requires disciplined module-ownership boundaries to avoid tight coupling over time.

## Verification

- Single ASGI entrypoint verified at `backend/app/main.py` (`1156` OpenAPI paths).
- CI/CD boot and integration verification enforced in `.github/workflows/ci-cd.yml`.
