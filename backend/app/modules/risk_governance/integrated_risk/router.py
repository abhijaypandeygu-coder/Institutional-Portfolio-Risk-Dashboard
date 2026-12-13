"""FastAPI Router for Cross-Methodology Integrated Portfolio Risk."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.risk_governance.integrated_risk.schemas import (
    IntegratedRiskSummaryResponse,
)
from backend.app.modules.risk_governance.integrated_risk.service import IntegratedRiskService

router = APIRouter(prefix="/api/v1/risk", tags=["Cross-Methodology Integrated Risk"])


@router.get("/integrated/{portfolio_id}", response_model=IntegratedRiskSummaryResponse)
async def get_integrated_portfolio_risk(
    portfolio_id: str,
    currency: str = Query(default="USD", min_length=3, max_length=3),
    db: AsyncSession = Depends(get_db),
):
    return await IntegratedRiskService.get_integrated_risk(db, portfolio_id, currency)
