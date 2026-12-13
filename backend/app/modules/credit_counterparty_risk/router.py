"""FastAPI Router for M16 Credit & Counterparty Risk."""
from typing import List
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.credit_counterparty_risk.schemas import (
    CollateralCreate,
    CollateralResponse,
    CounterpartyCreate,
    CounterpartyExposureRequest,
    CounterpartyExposureResponse,
    CounterpartyResponse,
    CreditEclRequest,
    CreditEclResponse,
    NettingSetCreate,
    NettingSetResponse,
)
from backend.app.modules.credit_counterparty_risk.service import CreditCounterpartyService

router = APIRouter(prefix="/api/v1/risk", tags=["M16 Credit & Counterparty Risk"])


@router.post("/counterparties", response_model=CounterpartyResponse)
async def create_counterparty(
    payload: CounterpartyCreate, db: AsyncSession = Depends(get_db)
):
    return await CreditCounterpartyService.create_counterparty(db, payload)


@router.post("/netting-sets", response_model=NettingSetResponse)
async def create_netting_set(
    payload: NettingSetCreate, db: AsyncSession = Depends(get_db)
):
    return await CreditCounterpartyService.create_netting_set(db, payload)


@router.post("/collateral", response_model=CollateralResponse)
async def record_collateral(
    payload: CollateralCreate, db: AsyncSession = Depends(get_db)
):
    return await CreditCounterpartyService.record_collateral(db, payload)


@router.post("/counterparty/calculate", response_model=CounterpartyExposureResponse)
async def calculate_counterparty_exposure(
    payload: CounterpartyExposureRequest, db: AsyncSession = Depends(get_db)
):
    return await CreditCounterpartyService.calculate_counterparty_exposure(db, payload)


@router.get("/counterparty", response_model=List[CounterpartyExposureResponse])
async def list_counterparty_exposures(
    portfolio_id: str = Query(...), db: AsyncSession = Depends(get_db)
):
    return await CreditCounterpartyService.list_exposures(db, portfolio_id)


@router.post("/credit/ecl", response_model=CreditEclResponse)
async def calculate_credit_ecl(
    payload: CreditEclRequest, db: AsyncSession = Depends(get_db)
):
    return await CreditCounterpartyService.calculate_credit_ecl(db, payload)
