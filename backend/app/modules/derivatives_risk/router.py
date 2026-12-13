"""FastAPI Router for M14 Derivatives, Greeks & Margin Risk."""
from typing import List
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.derivatives_risk.schemas import (
    GreeksCalculationRequest,
    GreeksCalculationResponse,
    MarginRequirementCreate,
    MarginRequirementResponse,
    MarginStressRequest,
    NonlinearRepricingRequest,
)
from backend.app.modules.derivatives_risk.service import DerivativesRiskService

router = APIRouter(prefix="/api/v1/risk", tags=["M14 Derivatives, Greeks & Margin Risk"])


@router.post("/greeks/calculate", response_model=GreeksCalculationResponse)
async def calculate_greeks(
    payload: GreeksCalculationRequest, db: AsyncSession = Depends(get_db)
):
    return await DerivativesRiskService.calculate_and_store_greeks(db, payload)


@router.get("/greeks", response_model=List[GreeksCalculationResponse])
async def get_portfolio_greeks(
    portfolio_id: str = Query(...), db: AsyncSession = Depends(get_db)
):
    return await DerivativesRiskService.list_portfolio_greeks(db, portfolio_id)


@router.post("/greeks/nonlinear-reprice")
async def evaluate_nonlinear_repricing(payload: NonlinearRepricingRequest):
    return DerivativesRiskService.evaluate_nonlinear(payload)


@router.post("/margin", response_model=MarginRequirementResponse)
async def record_margin_requirement(
    payload: MarginRequirementCreate, db: AsyncSession = Depends(get_db)
):
    return await DerivativesRiskService.record_margin(db, payload)


@router.get("/margin", response_model=List[MarginRequirementResponse])
async def get_portfolio_margins(
    portfolio_id: str = Query(...), db: AsyncSession = Depends(get_db)
):
    return await DerivativesRiskService.list_portfolio_margins(db, portfolio_id)


@router.post("/margin/stress")
async def simulate_margin_stress(payload: MarginStressRequest):
    return DerivativesRiskService.simulate_margin_stress(payload)
