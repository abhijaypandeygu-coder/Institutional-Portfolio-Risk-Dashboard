"""M29.08, M29.10, M29.11 & M29.13 Cross-module integration: M20 Jobs/DAG/Provenance, M24 Exports/Audit, and Failure Recovery."""
from datetime import date
import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.reporting_attribution_audit.export_engine.models.export_models import (
    ExportArtifact,
    ExportAuditEvent,
    ExportJob,
)


@pytest.mark.integration
@pytest.mark.pipeline_integration
@pytest.mark.api_integration
async def test_calculation_engine_dag_idempotency_provenance_and_failure_transitions(
    api_client: httpx.AsyncClient,
    unique_tag: str,
):
    """Verify M20 job submission, idempotency, provenance snapshot persistence, and failure propagation."""
    upstream_type = f"VALUATION_BASE_{unique_tag}"
    downstream_type = f"MARKET_VAR_{unique_tag}"

    # 1. Register upstream & downstream calculation definitions
    r_up = await api_client.post(
        "/api/v1/calculations/definitions",
        json={
            "calculation_type": upstream_type,
            "owner_module": "M09",
            "description": "Upstream portfolio valuation",
            "required_inputs": ["positions", "prices"],
            "upstream_dependencies": [],
        },
    )
    assert r_up.status_code == 200, r_up.text

    r_down = await api_client.post(
        "/api/v1/calculations/definitions",
        json={
            "calculation_type": downstream_type,
            "owner_module": "M12",
            "description": "Downstream VaR calculation",
            "required_inputs": ["valuations", "returns"],
            "upstream_dependencies": [upstream_type],
        },
    )
    assert r_down.status_code == 200, r_down.text

    # 2. Submit idempotent calculation job with explicit model & seed provenance
    idem_key = f"CALC_IDEM_{unique_tag}"
    sub1 = await api_client.post(
        "/api/v1/calculations",
        json={
            "calculation_type": upstream_type,
            "execution_mode": "BATCH",
            "portfolio_id": f"PORT_{unique_tag}",
            "valuation_date": date(2026, 6, 15).isoformat(),
            "model_id": "MDL_BOND_DCF",
            "model_version": "2.1.0",
            "methodology_version": "METH_BOND_DCF_V1",
            "random_seed": 42,
            "idempotency_key": idem_key,
            "requested_by": "integration_suite",
            "input_references": {"price_snapshot": f"SNAP_{unique_tag}"},
        },
    )
    assert sub1.status_code == 200, sub1.text
    run_id = sub1.json()["run_id"]

    # Duplicate submission with same idempotency_key returns existing run_id instead of duplicating
    sub2 = await api_client.post(
        "/api/v1/calculations",
        json={
            "calculation_type": upstream_type,
            "execution_mode": "BATCH",
            "portfolio_id": f"PORT_{unique_tag}",
            "idempotency_key": idem_key,
        },
    )
    assert sub2.status_code == 200
    assert sub2.json()["run_id"] == run_id

    # 3. Start and complete job -> immutable calculation snapshot with provenance
    started = await api_client.post(f"/api/v1/calculations/{run_id}/start")
    assert started.status_code == 200
    assert started.json()["status"] == "RUNNING"

    completed = await api_client.post(
        f"/api/v1/calculations/{run_id}/complete",
        json={
            "output_references": {"nav_record": f"NAV_{unique_tag}"},
            "outputs_summary": {"nav_usd": "1250000.00"},
            "duration_ms": 48,
        },
    )
    assert completed.status_code == 200, completed.text
    snap = completed.json()
    assert snap["run_id"] == run_id
    assert snap.get("snapshot_hash") or snap.get("snapshot_id")

    # 4. Failure transition path: failed upstream run records FAILED state, never misleading COMPLETED
    fail_sub = await api_client.post(
        "/api/v1/calculations",
        json={
            "calculation_type": downstream_type,
            "execution_mode": "BATCH",
            "portfolio_id": f"PORT_{unique_tag}",
            "idempotency_key": f"CALC_FAIL_{unique_tag}",
        },
    )
    assert fail_sub.status_code == 200
    fail_run_id = fail_sub.json()["run_id"]
    await api_client.post(f"/api/v1/calculations/{fail_run_id}/start")
    failed_res = await api_client.post(
        f"/api/v1/calculations/{fail_run_id}/fail",
        json={"error_message": "Simulated missing market return series"},
    )
    assert failed_res.status_code == 200
    assert failed_res.json()["status"] == "FAILED"


@pytest.mark.integration
@pytest.mark.pipeline_integration
@pytest.mark.api_integration
async def test_reporting_export_pipeline_artifacts_and_audit_persistence(
    api_client: httpx.AsyncClient,
    db_session: AsyncSession,
    unique_tag: str,
):
    """Verify M24 export pipeline generates CSV/XLSX/PDF artifacts and persists ExportAuditEvent provenance."""
    ds_res = await api_client.get("/api/v1/exports/datasets")
    assert ds_res.status_code == 200
    datasets = ds_res.json()
    assert len(datasets) >= 1
    dataset_code = datasets[0]["dataset_code"]
    source_module = datasets[0]["source_module"]

    exp_res = await api_client.post(
        "/api/v1/exports",
        json={
            "source": {"module": source_module, "dataset_id": dataset_code},
            "formats": ["CSV", "XLSX", "PDF"],
            "scope": {"portfolio_id": f"PORT_EXP_{unique_tag}"},
            "options": {"reporting_currency": "USD", "timezone": "UTC"},
            "idempotency_key": f"EXP_IDEM_{unique_tag}",
            "created_by": "integration_auditor",
        },
    )
    assert exp_res.status_code == 201, exp_res.text
    job_body = exp_res.json()
    job_id = job_body["id"]
    assert job_body["export_status"] == "COMPLETED"

    persisted_job = (
        await db_session.execute(select(ExportJob).where(ExportJob.id == job_id))
    ).scalar_one_or_none()
    assert persisted_job is not None

    artifacts = (
        await db_session.execute(select(ExportArtifact).where(ExportArtifact.export_job_id == job_id))
    ).scalars().all()
    assert len(artifacts) == 3
    assert all(a.file_size_bytes > 0 for a in artifacts)

    audits = (
        await db_session.execute(select(ExportAuditEvent).where(ExportAuditEvent.export_job_id == job_id))
    ).scalars().all()
    assert len(audits) >= 1
