"""FastAPI Router for M05 Bitemporal Point-in-Time Queries."""
from datetime import date, datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.instrument_reference_data.point_in_time.schemas import (
    ClassificationPitCreate,
    ClassificationPitResponse,
    FinancialStatementPitCreate,
    FinancialStatementPitResponse,
    UniverseInstrumentSummary,
)
from backend.app.modules.instrument_reference_data.point_in_time.service import PointInTimeService

router = APIRouter(prefix="/api/v1/point-in-time", tags=["M05 Point-in-Time & Bitemporal"])


@router.post("/financial-statements", response_model=FinancialStatementPitResponse)
async def record_financial_statement(
    payload: FinancialStatementPitCreate, db: AsyncSession = Depends(get_db)
):
    return await PointInTimeService.record_financial_statement(db, payload)


@router.get("/financial-statements/{instrument_id}", response_model=List[FinancialStatementPitResponse])
async def get_financial_statements_pit(
    instrument_id: str,
    as_of_valid_date: date = Query(...),
    as_of_knowledge_time: datetime = Query(...),
    db: AsyncSession = Depends(get_db),
):
    return await PointInTimeService.get_financial_statements_pit(
        db, instrument_id, as_of_valid_date, as_of_knowledge_time
    )


@router.post("/classifications", response_model=ClassificationPitResponse)
async def record_classification_pit(
    payload: ClassificationPitCreate, db: AsyncSession = Depends(get_db)
):
    return await PointInTimeService.record_classification_pit(db, payload)


@router.get("/classifications/{instrument_id}", response_model=List[ClassificationPitResponse])
async def get_classification_pit(
    instrument_id: str,
    as_of_date: date = Query(...),
    as_of_knowledge_time: Optional[datetime] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    return await PointInTimeService.get_classification_pit(
        db, instrument_id, as_of_date, as_of_knowledge_time
    )


@router.get("/universe", response_model=List[UniverseInstrumentSummary])
async def reconstruct_universe_pit(
    as_of_time: datetime = Query(...),
    db: AsyncSession = Depends(get_db),
):
    return await PointInTimeService.reconstruct_universe_pit(db, as_of_time)
