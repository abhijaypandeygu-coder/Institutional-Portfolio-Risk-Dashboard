# Runbook: [Operational Scenario Title]

- **Severity:** SEV-1 (Critical) | SEV-2 (High) | SEV-3 (Moderate)
- **Primary Module(s):** MXX
- **Owner:** Platform / Solo-Developer On-Call

## 1. Symptoms & Detection

- Log messages, health-check endpoints, or metric thresholds indicating this issue.

## 2. Immediate Triage

1. Check `/health` and `/ready` endpoints.
2. Inspect structured logs and recent calculation/ingestion job statuses.

## 3. Recovery Procedure

Step-by-step commands verified to work in the local-first environment.

## 4. Rollback & Escalation

Conditions under which to roll back a release or halt automated jobs.

## 5. Post-Incident Verification

Checks to confirm data integrity, reconciliation control totals, and service health.
