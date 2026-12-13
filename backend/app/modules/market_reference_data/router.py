"""FastAPI Router for M06 Market Reference Data."""
from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.market_reference_data.schemas import (
    CurrencyConversionRequest,
    CurrencyConversionResponse,
    CurrencyMasterCreate,
    CurrencyMasterResponse,
    CurrencyPairCreate,
    CurrencyPairResponse,
    CurveDiagnosticsResponse,
    CurvePointInput,
    FxRateObservationCreate,
    FxRateObservationResponse,
    InterestRateCreate,
    InterestRateResponse,
    ValuationCurveCreate,
    ValuationCurveResponse,
)
from backend.app.modules.market_reference_data.service import MarketReferenceDataService

router = APIRouter(prefix="/api/v1/market-reference", tags=["M06 Currency, FX & Valuation Curves"])


@router.post("/currencies", response_model=CurrencyMasterResponse)
async def upsert_currency(payload: CurrencyMasterCreate, db: AsyncSession = Depends(get_db)):
    return await MarketReferenceDataService.upsert_currency(db, payload)


@router.post("/currency-pairs", response_model=CurrencyPairResponse)
async def register_currency_pair(
    payload: CurrencyPairCreate, db: AsyncSession = Depends(get_db)
):
    return await MarketReferenceDataService.register_currency_pair(db, payload)


@router.post("/fx-rates", response_model=FxRateObservationResponse)
async def record_fx_rate(
    payload: FxRateObservationCreate, db: AsyncSession = Depends(get_db)
):
    return await MarketReferenceDataService.record_fx_rate(db, payload)


@router.post("/fx-convert", response_model=CurrencyConversionResponse)
async def convert_currency(
    payload: CurrencyConversionRequest, db: AsyncSession = Depends(get_db)
):
    return await MarketReferenceDataService.convert_currency(db, payload)


@router.post("/interest-rates", response_model=InterestRateResponse)
async def record_interest_rate(
    payload: InterestRateCreate, db: AsyncSession = Depends(get_db)
):
    return await MarketReferenceDataService.record_interest_rate(db, payload)


@router.post("/curves", response_model=ValuationCurveResponse)
async def create_curve(payload: ValuationCurveCreate, db: AsyncSession = Depends(get_db)):
    return await MarketReferenceDataService.create_curve(db, payload)


@router.post("/curves/{curve_id}/points")
async def record_curve_points(
    curve_id: str,
    observation_date: date = Query(...),
    points: List[CurvePointInput] = ...,
    db: AsyncSession = Depends(get_db),
):
    pts = await MarketReferenceDataService.record_curve_points(db, curve_id, observation_date, points)
    return {"curve_id": curve_id, "observation_date": observation_date, "points_recorded": len(pts)}


@router.get("/curves/{curve_id}/diagnostics", response_model=CurveDiagnosticsResponse)
async def diagnose_curve(
    curve_id: str,
    observation_date: date = Query(...),
    reference_date: Optional[date] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    return await MarketReferenceDataService.diagnose_curve(
        db, curve_id, observation_date, reference_date=reference_date
    )
