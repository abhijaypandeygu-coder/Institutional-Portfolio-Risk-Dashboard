"""FastAPI Router for M10 Brinson & Carino Performance Attribution."""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.portfolio_analytics.attribution.schemas import (
    AttributionRunResponse,
    MultiPeriodAttributionRequest,
    SinglePeriodAttributionRequest,
)
from backend.app.modules.portfolio_analytics.attribution.service import AttributionService

router = APIRouter(prefix="/api/v1/analytics/attribution", tags=["M10 Performance Attribution"])


@router.post("/calculate", response_model=AttributionRunResponse)
async def calculate_single_period_attribution(
    payload: SinglePeriodAttributionRequest, db: AsyncSession = Depends(get_db)
):
    try:
        return await AttributionService.run_single_period(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/calculate-multi-period", response_model=AttributionRunResponse)
async def calculate_multi_period_attribution(
    payload: MultiPeriodAttributionRequest, db: AsyncSession = Depends(get_db)
):
    try:
        return await AttributionService.run_multi_period_carino(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("", response_model=List[AttributionRunResponse])
async def list_attribution_runs(
    portfolio_id: str = Query(...), db: AsyncSession = Depends(get_db)
):
    return await AttributionService.list_runs(db, portfolio_id)
