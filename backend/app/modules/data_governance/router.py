"""FastAPI Router for M22 Data Governance, Lineage, Certification, Approvals & Changes."""
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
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
