"""FastAPI Router for M04 Multi-Asset Security Master Extensions."""
from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.instrument_reference_data.asset_class_specs.schemas import (
    CreditRatingCreate,
    CreditRatingResponse,
    DerivativeSpecCreate,
    DerivativeSpecResponse,
    EquitySpecCreate,
    EquitySpecResponse,
    FixedIncomeSpecCreate,
    FixedIncomeSpecResponse,
    FundHoldingCreate,
    FundHoldingResponse,
    FundNavCreate,
    FundNavResponse,
    FundSpecCreate,
    FundSpecResponse,
    IssuerCreate,
    IssuerResponse,
)
from backend.app.modules.instrument_reference_data.asset_class_specs.service import (
    AssetClassSpecService,
)

router = APIRouter(prefix="/api/v1/instruments/specs", tags=["M04 Multi-Asset Security Master"])


@router.post("/issuers", response_model=IssuerResponse)
async def create_issuer(payload: IssuerCreate, db: AsyncSession = Depends(get_db)):
    return await AssetClassSpecService.create_issuer(db, payload)


@router.get("/issuers", response_model=List[IssuerResponse])
async def list_issuers(
    issuer_type: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    return await AssetClassSpecService.list_issuers(db, issuer_type=issuer_type)


@router.post("/equities", response_model=EquitySpecResponse)
async def upsert_equity_spec(payload: EquitySpecCreate, db: AsyncSession = Depends(get_db)):
    return await AssetClassSpecService.upsert_equity_spec(db, payload)


@router.post("/fixed-income", response_model=FixedIncomeSpecResponse)
async def upsert_fixed_income_spec(
    payload: FixedIncomeSpecCreate, db: AsyncSession = Depends(get_db)
):
    return await AssetClassSpecService.upsert_fixed_income_spec(db, payload)


@router.post("/credit-ratings", response_model=CreditRatingResponse)
async def add_credit_rating(payload: CreditRatingCreate, db: AsyncSession = Depends(get_db)):
    return await AssetClassSpecService.add_credit_rating(db, payload)


@router.post("/derivatives", response_model=DerivativeSpecResponse)
async def upsert_derivative_spec(
    payload: DerivativeSpecCreate, db: AsyncSession = Depends(get_db)
):
    return await AssetClassSpecService.upsert_derivative_spec(db, payload)


@router.post("/funds", response_model=FundSpecResponse)
async def upsert_fund_spec(payload: FundSpecCreate, db: AsyncSession = Depends(get_db)):
    return await AssetClassSpecService.upsert_fund_spec(db, payload)


@router.post("/funds/nav", response_model=FundNavResponse)
async def record_fund_nav(payload: FundNavCreate, db: AsyncSession = Depends(get_db)):
    return await AssetClassSpecService.record_fund_nav(db, payload)


@router.post("/funds/holdings", response_model=FundHoldingResponse)
async def add_fund_holding(payload: FundHoldingCreate, db: AsyncSession = Depends(get_db)):
    return await AssetClassSpecService.add_fund_holding(db, payload)


@router.get("/funds/{fund_instrument_id}/holdings", response_model=List[FundHoldingResponse])
async def get_fund_holdings(
    fund_instrument_id: str,
    as_of_date: date = Query(...),
    db: AsyncSession = Depends(get_db),
):
    return await AssetClassSpecService.get_fund_holdings_as_of(db, fund_instrument_id, as_of_date)
