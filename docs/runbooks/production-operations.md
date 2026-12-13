# Production Operations Runbooks (`M28.07`)

## 1. Standard Local-First Deployment
- **Preconditions:** PostgreSQL running; `.env` populated from `.env.example` (no secrets in git).
- **Diagnostics:** `GET /health/live`, `GET /health/ready`, `GET /health/dependencies`.
- **Execution:**
  1. `alembic upgrade head`
  2. `uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`
  3. `cd frontend && npm run build`
- **Verification:** Confirm `/health/ready` returns `READY` and `GET /api/v1/operations/prod-ops/overview` returns `200 OK`.

## 2. Failed Deployment & Safe Rollback
- **Preconditions:** Previous known-good Git revision and artifact available.
- **Safety Rule:** **Never** execute destructive reverse DB migrations automatically. If a schema change is non-backward-compatible, execute a forward-fix or restore from a verified backup into an isolated target first.
- **Execution:**
  1. Checkout previous verified Git tag/commit (`git checkout <prev_sha>`).
  2. Restart `uvicorn` process and run `GET /health/dependencies`.

## 3. Solo-Developer On-Call & Escalation Policy
- **Primary Owner:** Solo Engineering Lead (explicitly acknowledged; no fabricated 24/7 rotation).
- **SEV-1 Triggers:** Database unavailable, critical calculation corruption, or security incident -> immediately halt batch execution via `POST /api/v1/operational-safety/kill-switches/activate` and open an incident via `M30`.
