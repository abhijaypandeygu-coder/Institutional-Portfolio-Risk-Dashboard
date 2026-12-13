"""FastAPI Router for M21 Methodology Documentation, Backtesting & Model Validation."""
from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.risk_governance.validation.schemas import (
    MethodologyDocCreate,
    MethodologySummaryResponse,
    MethodologyVersionResponse,
    ModelValidationCreate,
    ModelValidationResponse,
    VarBacktestRequest,
    VarBacktestResponse,
)
from backend.app.modules.risk_governance.validation.service import RiskValidationService

router = APIRouter(prefix="/api/v1/risk", tags=["M21 Methodology Governance & Validation"])


@router.post("/methodologies", response_model=MethodologyVersionResponse)
async def publish_methodology(
    payload: MethodologyDocCreate, db: AsyncSession = Depends(get_db)
):
    return await RiskValidationService.publish_methodology(db, payload)


@router.get("/methodologies", response_model=List[MethodologySummaryResponse])
async def list_methodologies(db: AsyncSession = Depends(get_db)):
    return await RiskValidationService.list_methodologies(db)


@router.get(
    "/methodologies/{methodology_id}/versions",
    response_model=List[MethodologyVersionResponse],
)
async def get_methodology_versions(
    methodology_id: str, db: AsyncSession = Depends(get_db)
):
    return await RiskValidationService.get_methodology_versions(db, methodology_id)


@router.post("/backtesting", response_model=VarBacktestResponse)
async def run_var_backtest(
    payload: VarBacktestRequest, db: AsyncSession = Depends(get_db)
):
    return await RiskValidationService.run_var_backtest(db, payload)


@router.post("/validation", response_model=ModelValidationResponse)
async def record_validation(
    payload: ModelValidationCreate, db: AsyncSession = Depends(get_db)
):
    return await RiskValidationService.record_validation(db, payload)


@router.get("/validation", response_model=List[ModelValidationResponse])
async def list_validations(
    methodology_code: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    return await RiskValidationService.list_validations(db, methodology_code=methodology_code)
