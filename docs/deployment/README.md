# Deployment Guide (Local-First Modular Monolith)

## 1. Prerequisites

- **Python:** 3.10+ (with `pip` / virtual environment)
- **Node.js:** 18+ (for React + TypeScript frontend)
- **Database:** PostgreSQL 15+ (or SQLite fallback only for isolated unit tests; PostgreSQL required for production-like runs)
- **Secrets:** Never commit `.env` files, API keys, or JWT signing secrets. Configure via environment variables or local `.env` excluded by `.gitignore`.

## 2. Backend Setup & Migrations

```powershell
# 1. Install dependencies
pip install -r backend/requirements.txt

# 2. Configure environment variables (DATABASE_URL, SECRET_KEY, etc.)
#    Use strong random values for local JWT signing and encryption keys.

# 3. Apply Alembic migrations
alembic upgrade head

# 4. Start FastAPI modular monolith
uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

## 3. Frontend Setup

```powershell
cd frontend
npm install
npm run build   # Production bundle check
npm run dev     # Local development server
```

## 4. Verification & Rollback

- **Health Probes:** Verify `GET /health` and `GET /ready` return HTTP `200`.
- **Safe Rollback:** Stop the Uvicorn process, run `alembic downgrade -1` (only after verifying backup/snapshot integrity), and check out the previous verified Git tag/commit. See [Production Operations Runbook](../runbooks/production-operations.md).
