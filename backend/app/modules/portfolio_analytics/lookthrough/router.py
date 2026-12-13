"""FastAPI Router for M10 Look-Through Holdings Analytics."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.portfolio_analytics.lookthrough.schemas import (
    LookThroughCalculateRequest,
    LookThroughResultResponse,
)
from backend.app.modules.portfolio_analytics.lookthrough.service import LookThroughService

router = APIRouter(prefix="/api/v1/lookthrough", tags=["M10 Look-Through Holdings"])


@router.post("/calculate", response_model=LookThroughResultResponse)
async def calculate_lookthrough(
    payload: LookThroughCalculateRequest, db: AsyncSession = Depends(get_db)
):
    return await LookThroughService.calculate_lookthrough(db, payload)
