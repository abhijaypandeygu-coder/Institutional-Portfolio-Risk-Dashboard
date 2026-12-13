"""FastAPI Router for M03.10 Controlled Data Overrides."""
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.market_data_quality.overrides.schemas import (
    DataOverrideCreate,
    DataOverrideResponse,
    OverrideActionRequest,
)
from backend.app.modules.market_data_quality.overrides.service import DataOverrideService

router = APIRouter(prefix="/api/v1/data-quality/overrides", tags=["M03.10 Data Overrides"])


@router.post("", response_model=DataOverrideResponse)
async def create_override(
    payload: DataOverrideCreate, db: AsyncSession = Depends(get_db)
):
    return await DataOverrideService.create_override(db, payload)


@router.get("", response_model=List[DataOverrideResponse])
async def list_overrides(db: AsyncSession = Depends(get_db)):
    return await DataOverrideService.list_overrides(db)


@router.post("/{override_id}/approve", response_model=DataOverrideResponse)
async def approve_override(
    override_id: str,
    payload: OverrideActionRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        return await DataOverrideService.approve_override(db, override_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/{override_id}/revoke", response_model=DataOverrideResponse)
async def revoke_override(
    override_id: str,
    payload: OverrideActionRequest,
    db: AsyncSession = Depends(get_db),
):
    return await DataOverrideService.revoke_override(db, override_id, payload)
