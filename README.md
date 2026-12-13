# Institutional Portfolio Risk Dashboard (v2.0)

An institutional-grade, **local-first modular monolith** for multi-asset portfolio accounting, cross-asset valuation, quantitative market/factor/derivatives/liquidity/credit risk analytics, stress testing, reconciliation, governance, and reporting.

- **Backend:** Python 3.10+, FastAPI, SQLAlchemy 2.x, Pydantic 2.x, Alembic, NumPy, pandas, SciPy, statsmodels
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS
- **Database:** PostgreSQL 15+ (with SQLite `aiosqlite` support for local dev/testing)
- **Scale:** 30 domain modules (`M01`–`M30`), **1,156** OpenAPI paths, **1,896** Pydantic schemas, **930** SQLAlchemy tables

---

## Architecture Overview

```mermaid
flowchart LR
    Analyst["Portfolio Manager / Risk Analyst"] -->|"Localhost / HTTPS"| Frontend["React + TypeScript SPA"]
    Frontend -->|"REST JSON + RBAC / API Keys"| API["FastAPI Modular Monolith"]
    Providers["Market & Reference Feeds (NSE/BSE/US/FX)"] -->|"M01/M02 Connectors"| API
    API -->|"SQLAlchemy 2.x (NUMERIC / UTC)"| DB[("PostgreSQL / SQLite")]
    API -->|"M20 Deterministic Jobs"| Calc["NumPy / pandas / SciPy / statsmodels"]
```

For the full 30-module inventory, ADRs, and data-flow diagrams, see [docs/architecture/system-overview.md](docs/architecture/system-overview.md) and [docs/architecture/module-architecture.md](docs/architecture/module-architecture.md).

---

## Quick Start (Local Development)

### 1. Backend Setup

```bash
# Install core + test dependencies
pip install -r requirements.txt

# Optional: install Upstox broker SDK (tests skip automatically if omitted)
pip install -r backend/requirements-upstox.txt

# Configure local environment
cp .env.example .env

# Run database migrations (for PostgreSQL) or start directly (SQLite dev default)
alembic upgrade head
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

### 2. Frontend Setup

```bash
cd frontend
npm install
npm run build
npx vite --host 127.0.0.1 --port 5173
```

### 3. Docker Compose (Production-Style Local Stack)

Production deployments enforce **environment-only secrets** (hardcoded fallback secrets are rejected at startup when `ENVIRONMENT=production`). Set `POSTGRES_PASSWORD`, `SECRET_KEY`, `API_KEY_ADMIN`, `API_KEY_OPERATOR`, and `API_KEY_READ_ONLY` in your environment before running:

```bash
docker compose -f deployment/compose/compose.yaml up --build
```

The backend container uses the pinned dependency set in [deployment/docker/requirements.docker.txt](deployment/docker/requirements.docker.txt).

---

## Screenshots & Interactive Surfaces

Once running locally, the primary interactive surfaces are:

| Surface | URL | Purpose |
|---|---|---|
| **Risk Dashboard SPA** | `http://127.0.0.1:5173/` | Portfolio overview, exposure, VaR/ES, factor risk, liquidity, stress testing, and governance views |
| **Swagger / OpenAPI UI** | `http://127.0.0.1:8000/docs` | Interactive explorer for all 1,156 API endpoints |
| **ReDoc API Reference** | `http://127.0.0.1:8000/redoc` | Structured schema and endpoint documentation |

*(Note: Live UI screenshot capture is omitted from CI artifacts when running headless; see [docs/api/openapi.json](docs/api/openapi.json) and [docs/README.md](docs/README.md) for verified contracts.)*

---

## Exact Test & Coverage Commands

Tests run against an **isolated temporary SQLite database** configured in [backend/tests/conftest.py](backend/tests/conftest.py) so local `feed_registry.db` / `portfolio.db` files are never polluted.

```bash
# Run the full backend test suite with coverage reporting
python -m pytest backend/tests --cov=backend/app --cov-report=term-missing --cov-report=xml:coverage.xml -q

# Run core institutional integration & documentation gates
python -m pytest \
  backend/tests/integration/test_production_config_and_db.py \
  backend/tests/integration/test_documentation_integrity.py \
  backend/tests/modules/dashboard_visualization/liquidity_dashboard/test_liquidity_dashboard.py \
  backend/tests/test_liquidity_presentation.py \
  backend/tests/modules/upstox_integration/test_integration.py -v

# Frontend TypeScript check
cd frontend && npm test
```

---

## Known Limitations

- **Listed Options & Derivatives (`M14`):** Black-Scholes-Merton Greeks (`METH_BSM_GREEKS_V1`) are implemented; exotic path-dependent OTC payoffs and clearinghouse margining are `Planned`.
- **Credit & Counterparty Risk (`M16`):** Issuer spread and PD/LGD analytics are implemented; full Monte Carlo CVA/DVA netting-set simulation is `Planned`.
- **Live Order Execution:** Architecture is live-capable via `M18` pre-trade controls, but production broker order-routing is not enabled by default.
- **Deployment Topology:** Intentionally local-first modular monolith ([ADR-001](docs/architecture/decisions/ADR-001-modular-monolith.md)); horizontal multi-node clustering is `Planned`.

See [docs/limitations/README.md](docs/limitations/README.md) for the complete capability matrix and [docs/README.md](docs/README.md) for the full documentation index.
