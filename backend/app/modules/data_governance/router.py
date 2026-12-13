"""FastAPI Router for M22 Data Governance, Lineage, Certification, Approvals & Changes."""
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.data_governance.evidence_and_audit import (
    GovernanceAuditAndEvidenceService,
)
from backend.app.modules.data_governance.schemas import (
    ApprovalCreate,
    ApprovalDecisionRequest,
    ApprovalResponse,
    CertificationCreate,
    CertificationDecisionRequest,
    CertificationResponse,
    ChangeActionRequest,
    ChangeRequestCreate,
    ChangeRequestResponse,
    DatasetVersionCreate,
    DatasetVersionResponse,
    GovernedDatasetCreate,
    GovernedDatasetResponse,
    LineageEdgeCreate,
    LineageEdgeResponse,
)
from backend.app.modules.data_governance.service import DataGovernanceService

router = APIRouter(prefix="/api/v1/governance", tags=["M22 Data Governance, Lineage & Approvals"])


@router.post("/datasets", response_model=GovernedDatasetResponse)
async def register_dataset(
    payload: GovernedDatasetCreate, db: AsyncSession = Depends(get_db)
):
    return await DataGovernanceService.register_dataset(db, payload)


@router.get("/datasets", response_model=List[GovernedDatasetResponse])
async def list_datasets(db: AsyncSession = Depends(get_db)):
    return await DataGovernanceService.list_datasets(db)


@router.post("/datasets/versions", response_model=DatasetVersionResponse)
async def create_dataset_version(
    payload: DatasetVersionCreate, db: AsyncSession = Depends(get_db)
):
    return await DataGovernanceService.create_dataset_version(db, payload)


@router.post("/lineage/edges", response_model=LineageEdgeResponse)
async def add_lineage_edge(
    payload: LineageEdgeCreate, db: AsyncSession = Depends(get_db)
):
    return await DataGovernanceService.add_lineage_edge(db, payload)


@router.get("/lineage/{version_id}")
async def traverse_lineage(version_id: str, db: AsyncSession = Depends(get_db)):
    return await DataGovernanceService.traverse_lineage(db, version_id)


@router.post("/certifications", response_model=CertificationResponse)
async def create_certification(
    payload: CertificationCreate, db: AsyncSession = Depends(get_db)
):
    return await DataGovernanceService.create_certification(db, payload)


@router.post("/certifications/{certification_id}/decisions", response_model=CertificationResponse)
async def decide_certification(
    certification_id: str,
    payload: CertificationDecisionRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        return await DataGovernanceService.decide_certification(db, certification_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/approvals", response_model=ApprovalResponse)
async def create_approval(
    payload: ApprovalCreate, db: AsyncSession = Depends(get_db)
):
    return await DataGovernanceService.create_approval_request(db, payload)


@router.get("/approvals", response_model=List[ApprovalResponse])
async def list_approvals(db: AsyncSession = Depends(get_db)):
    return await DataGovernanceService.list_approvals(db)


@router.post("/approvals/{approval_id}/decisions", response_model=ApprovalResponse)
async def decide_approval(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        return await DataGovernanceService.decide_approval(db, approval_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/changes", response_model=ChangeRequestResponse)
async def create_change_request(
    payload: ChangeRequestCreate, db: AsyncSession = Depends(get_db)
):
    return await DataGovernanceService.create_change_request(db, payload)


@router.get("/changes", response_model=List[ChangeRequestResponse])
async def list_changes(db: AsyncSession = Depends(get_db)):
    return await DataGovernanceService.list_changes(db)


@router.post("/changes/{change_id}/approve", response_model=ChangeRequestResponse)
async def approve_change(
    change_id: str, payload: ChangeActionRequest, db: AsyncSession = Depends(get_db)
):
    try:
        return await DataGovernanceService.approve_change(db, change_id, payload.actor_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/changes/{change_id}/verify", response_model=ChangeRequestResponse)
async def verify_change(
    change_id: str, payload: ChangeActionRequest, db: AsyncSession = Depends(get_db)
):
    return await DataGovernanceService.verify_change(db, change_id, payload.actor_id)


class AuditEventCreateRequest(BaseModel):
    event_type: str
    event_category: str
    actor_id: str
    source_module: str
    target_entity_type: str
    target_entity_id: str
    operation: str
    reason: Optional[str] = None
    before_state: Optional[Dict[str, Any]] = None
    after_state: Optional[Dict[str, Any]] = None


@router.post("/audit-events")
async def record_governance_audit_event(
    payload: AuditEventCreateRequest, db: AsyncSession = Depends(get_db)
):
    ev = await GovernanceAuditAndEvidenceService.record_audit_event(
        db, **payload.model_dump()
    )
    return {
        "event_id": ev.event_id,
        "event_hash": ev.event_hash,
        "prev_hash": ev.prev_hash,
        "event_timestamp": ev.event_timestamp,
    }


@router.get("/audit-integrity/checks")
async def verify_audit_integrity(db: AsyncSession = Depends(get_db)):
    return await GovernanceAuditAndEvidenceService.verify_audit_chain(db)


@router.get("/entities/{entity_type}/{entity_id}/audit-history")
async def get_entity_audit_history(
    entity_type: str, entity_id: str, db: AsyncSession = Depends(get_db)
):
    events = await GovernanceAuditAndEvidenceService.get_entity_audit_history(
        db, entity_type, entity_id
    )
    return [
        {
            "event_id": e.event_id,
            "event_type": e.event_type,
            "actor_id": e.actor_id,
            "operation": e.operation,
            "event_hash": e.event_hash,
            "event_timestamp": e.event_timestamp,
        }
        for e in events
    ]


@router.get("/calculations/{run_id}/provenance")
async def get_calculation_provenance(run_id: str, db: AsyncSession = Depends(get_db)):
    return await GovernanceAuditAndEvidenceService.get_calculation_provenance(db, run_id)
