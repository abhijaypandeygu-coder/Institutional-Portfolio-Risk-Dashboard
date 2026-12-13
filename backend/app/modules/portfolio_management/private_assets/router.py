"""FastAPI Router for Private Assets & Alternative Investments."""
from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.portfolio_management.private_assets.schemas import (
    PrivateAssetCreate,
    PrivateAssetResponse,
    PrivateAssetSummaryResponse,
    PrivateCashFlowCreate,
    PrivateCashFlowResponse,
    PrivateValuationCreate,
    PrivateValuationResponse,
)
from backend.app.modules.portfolio_management.private_assets.service import PrivateAssetService

router = APIRouter(prefix="/api/v1/private-assets", tags=["M07 Private Assets & Alternatives"])


@router.post("", response_model=PrivateAssetResponse)
async def create_private_asset(
    payload: PrivateAssetCreate, db: AsyncSession = Depends(get_db)
):
    return await PrivateAssetService.create_asset(db, payload)


@router.get("", response_model=List[PrivateAssetResponse])
async def list_private_assets(db: AsyncSession = Depends(get_db)):
    return await PrivateAssetService.list_assets(db)


@router.post("/valuations", response_model=PrivateValuationResponse)
async def record_valuation(
    payload: PrivateValuationCreate, db: AsyncSession = Depends(get_db)
):
    return await PrivateAssetService.record_valuation(db, payload)


@router.post("/cashflows", response_model=PrivateCashFlowResponse)
async def record_cashflow(
    payload: PrivateCashFlowCreate, db: AsyncSession = Depends(get_db)
):
    return await PrivateAssetService.record_cashflow(db, payload)


@router.get("/{asset_id}/summary", response_model=PrivateAssetSummaryResponse)
async def get_private_asset_summary(
    asset_id: str,
    as_of_date: Optional[date] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    return await PrivateAssetService.get_asset_summary(db, asset_id, as_of_date)
