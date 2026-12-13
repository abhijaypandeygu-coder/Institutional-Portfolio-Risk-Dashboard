# Operations Runbook Index

Operational procedures for the local-first Institutional Portfolio Risk Dashboard are anchored in the verified [Production Operations Runbook](../runbooks/production-operations.md) and organized across six operational domains:

## 1. Runbook Domains

| Domain | Scope & Responsibilities | Primary Module(s) |
|---|---|---|
| **Application Runtime** | FastAPI startup/shutdown, `/health` & `/ready` probes, structured logging, graceful drain | `M28` |
| **Database Operations** | PostgreSQL connection pooling, Alembic migrations, lock/bloat checks | `M28`, `M30` |
| **Data & Calculation Ops** | `M02` ingestion retries, `M03` control-total break triage, `M20` snapshot reruns | `M02`, `M03`, `M20` |
| **Security & Access Ops** | JWT key rotation, RBAC audit review, `M27` maker-checker override inspection | `M26`, `M27`, `M22` |
| **Backup & Disaster Recovery** | `pg_dump` logical backups, PITR/restore verification, RTO/RPO drills | `M30` |
| **Capacity & Latency** | `M20` concurrency caps, Monte Carlo / VaR latency budgets, query profiling | `M28`, `M30` |

## 2. Authoritative Runbook

- [Production Operations Runbook](../runbooks/production-operations.md) — Covers local-first deployment, failed deployment rollback, and solo-developer on-call escalation.

## 3. Standard Triage Checklist

1. Verify API liveness (`/health`) and DB readiness (`/ready`).
2. Inspect `M03` reconciliation control totals for holdings, cash, prices, and NAV breaks before trusting downstream risk outputs.
3. Check `M20` calculation run status and `M22` audit logs for failed jobs or unauthorized configuration changes.
