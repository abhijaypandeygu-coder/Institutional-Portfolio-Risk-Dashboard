# Institutional Portfolio Risk Dashboard — Documentation Framework (v2.0)

> **Status:** Authoritative Repository Documentation  
> **Architecture:** Modular Monolith (Local-First, Live-Capable)  
> **Backend:** Python / FastAPI / SQLAlchemy 2.x / Pydantic 2.x / PostgreSQL (`1156` OpenAPI paths, `1896` schemas, `930` SQLAlchemy tables)  
> **Frontend:** React / TypeScript / Vite  

---

## 1. Quick Navigation by Role

| Audience | Primary Entry Points |
|---|---|
| **Software & Backend Engineers** | [System Architecture](architecture/system-overview.md) · [30-Module Inventory](architecture/module-architecture.md) · [API & Schemas](api/README.md) · [Data Dictionary](data-dictionary/README.md) |
| **Quantitative Analysts & Model Risk** | [Methodology Guide](methodology/README.md) · [Methodology Registry](methodologies/registry.md) · [Known Limitations](limitations/README.md) |
| **DevOps / SRE / Operations** | [Deployment Guide](deployment/README.md) · [Operations Runbook](operations/README.md) · [Production Ops Runbook](runbooks/production-operations.md) |
| **Security & Governance Reviewers** | [Security & Threat Model](security/README.md) · [Support & Ownership](support/README.md) · [ADR-001 Modular Monolith](architecture/decisions/ADR-001-modular-monolith.md) |

---

## 2. Core Documentation Pillars

| # | Pillar | Description | Location |
|---|---|---|---|
| 1 | **Architecture** | System context, C4/Mermaid data-flow diagrams, 30-module inventory, and ADRs | [docs/architecture/](architecture/system-overview.md) |
| 2 | **Data Dictionary** | Canonical schema inventory (`930` tables), financial conventions, UTC timestamps, `NUMERIC` precision | [docs/data-dictionary/](data-dictionary/README.md) |
| 3 | **API & Schemas** | Exported OpenAPI 3.x spec (`1156` paths), auth/RBAC, error handling, provider contracts | [docs/api/](api/README.md) |
| 4 | **Methodology Guide** | Mathematical specifications, M21 model governance, and links to verified formula docs | [docs/methodology/](methodology/README.md) |
| 5 | **Deployment Guide** | Local-first setup, PostgreSQL/Alembic migrations, environment config, and rollback | [docs/deployment/](deployment/README.md) |
| 6 | **Operations Runbook** | Startup/shutdown, database ops, data/calc failures, backup/DR, capacity checks | [docs/operations/](operations/README.md) |
| 7 | **Security & Threat Model** | STRIDE threat model, asset inventory, trust boundaries, M26 controls, residual risks | [docs/security/](security/README.md) |
| 8 | **Known Limitations** | Honest `Implemented` / `Partially Implemented` / `Planned` matrix and safe workarounds | [docs/limitations/](limitations/README.md) |
| 9 | **Support & Ownership** | 30-module ownership, RACI, solo-developer constraints, and escalation paths | [docs/support/](support/README.md) |

---

## 3. Existing Domain & Module Documentation

The repository also maintains detailed domain documentation created alongside individual modules:

- [External Data Coverage](external_data/) · [Feed Registry](feed_registry/) · [Market Data Ingestion](market_data_ingestion/)
- [Market Data Quality](market_data_quality/) · [Instrument Reference Data](instrument_reference_data/)
- [Portfolio Management](portfolio_management/) · [Performance Analytics](performance/)
- [Market Risk](market_risk/) · [Factor Risk](factor_risk/) · [Market Microstructure](market_microstructure/)
- [Scenario Analysis](scenario_analysis/) · [Risk Limits](risk_limits/) · [Risk Management](risk_management/)
- [Formal Methodologies](methodologies/registry.md) · [Production Operations Runbook](runbooks/production-operations.md)

---

## 4. Documentation Standards & Templates

All documentation updates must follow the verification-first standard: never document unimplemented capabilities as `Implemented`, never include secrets or credentials, and validate links with `backend/tests/integration/test_documentation_integrity.py`.

- [General Documentation Template](templates/documentation-template.md)
- [Architecture Decision Record (ADR) Template](templates/adr-template.md)
- [Operational Runbook Template](templates/runbook-template.md)
