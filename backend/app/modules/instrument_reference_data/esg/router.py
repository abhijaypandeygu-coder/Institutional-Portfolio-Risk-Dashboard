"""FastAPI Router for ESG & Sustainability Reference Data."""
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.instrument_reference_data.esg.schemas import (
    EsgObservationCreate,
    EsgObservationResponse,
    EsgProviderComparisonResponse,
)
from backend.app.modules.instrument_reference_data.esg.service import EsgService

router = APIRouter(prefix="/api/v1/esg", tags=["M04/M06 ESG & Sustainability"])


@router.post("/observations", response_model=EsgObservationResponse)
async def record_esg_observation(
    payload: EsgObservationCreate, db: AsyncSession = Depends(get_db)
):
    return await EsgService.record_observation(db, payload)


@router.get("/instruments/{instrument_id}", response_model=EsgProviderComparisonResponse)
async def get_instrument_esg(
    instrument_id: str,
    as_of_knowledge_time: Optional[datetime] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    return await EsgService.get_esg_for_instrument(db, instrument_id, as_of_knowledge_time)
