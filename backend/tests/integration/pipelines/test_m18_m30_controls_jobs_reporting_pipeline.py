"""M29.08, M29.10, M29.11 & M29.13 Cross-module integration: M24 Exports/Audit."""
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
