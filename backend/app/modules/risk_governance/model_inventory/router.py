"""FastAPI Router for M21 Model Inventory & Lifecycle."""
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.risk_governance.model_inventory.schemas import (
    GovernedModelCreate,
    GovernedModelResponse,
    ModelApproveRequest,
    ModelValidateRequest,
    ModelVersionCreate,
    ModelVersionResponse,
)
from backend.app.modules.risk_governance.model_inventory.service import (
    ModelInventoryService,
)

router = APIRouter(prefix="/api/v1/models", tags=["M21 Model Inventory & Lifecycle"])


@router.post("", response_model=GovernedModelResponse)
async def register_model(
    payload: GovernedModelCreate, db: AsyncSession = Depends(get_db)
):
    return await ModelInventoryService.register_model(db, payload)


@router.get("", response_model=List[GovernedModelResponse])
async def list_models(db: AsyncSession = Depends(get_db)):
    return await ModelInventoryService.list_models(db)


@router.post("/{model_id}/versions", response_model=ModelVersionResponse)
async def create_model_version(
    model_id: str, payload: ModelVersionCreate, db: AsyncSession = Depends(get_db)
):
    return await ModelInventoryService.create_version(db, model_id, payload)


@router.post("/versions/{version_id}/validate", response_model=ModelVersionResponse)
async def validate_model_version(
    version_id: str, payload: ModelValidateRequest, db: AsyncSession = Depends(get_db)
):
    try:
        return await ModelInventoryService.validate_version(db, version_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/versions/{version_id}/approve", response_model=ModelVersionResponse)
async def approve_model_version(
    version_id: str, payload: ModelApproveRequest, db: AsyncSession = Depends(get_db)
):
    try:
        return await ModelInventoryService.approve_version(db, version_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/versions/{version_id}/retire", response_model=ModelVersionResponse)
async def retire_model_version(
    version_id: str, db: AsyncSession = Depends(get_db)
):
    return await ModelInventoryService.retire_version(db, version_id)
