"""FastAPI Router for Benchmarks & Index Histories."""
from datetime import date, datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.instrument_reference_data.benchmarks.schemas import (
    BenchmarkConstituentCreate,
    BenchmarkConstituentResponse,
    BenchmarkLevelCreate,
    BenchmarkLevelResponse,
    BenchmarkMasterCreate,
    BenchmarkMasterResponse,
    BenchmarkQualityValidationResponse,
    BenchmarkRebalancingCreate,
    BenchmarkRebalancingResponse,
    BenchmarkReturnCreate,
    BenchmarkReturnResponse,
)
from backend.app.modules.instrument_reference_data.benchmarks.service import BenchmarkService

router = APIRouter(prefix="/api/v1/benchmarks", tags=["M04 Benchmarks & Index Histories"])


@router.post("", response_model=BenchmarkMasterResponse)
async def create_benchmark(
    payload: BenchmarkMasterCreate, db: AsyncSession = Depends(get_db)
):
    return await BenchmarkService.create_benchmark(db, payload)


@router.get("", response_model=List[BenchmarkMasterResponse])
async def list_benchmarks(db: AsyncSession = Depends(get_db)):
    return await BenchmarkService.list_benchmarks(db)


@router.post("/levels", response_model=BenchmarkLevelResponse)
async def record_level(payload: BenchmarkLevelCreate, db: AsyncSession = Depends(get_db)):
    return await BenchmarkService.record_level(db, payload)


@router.post("/returns", response_model=BenchmarkReturnResponse)
async def record_return(payload: BenchmarkReturnCreate, db: AsyncSession = Depends(get_db)):
    return await BenchmarkService.record_return(db, payload)


@router.post("/constituents", response_model=BenchmarkConstituentResponse)
async def add_constituent(
    payload: BenchmarkConstituentCreate, db: AsyncSession = Depends(get_db)
):
    return await BenchmarkService.add_constituent(db, payload)


@router.get("/{benchmark_id}/constituents", response_model=List[BenchmarkConstituentResponse])
async def get_constituents_pit(
    benchmark_id: str,
    as_of_date: date = Query(...),
    as_of_knowledge: Optional[datetime] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    return await BenchmarkService.get_constituents_pit(
        db, benchmark_id, as_of_date, as_of_knowledge
    )


@router.post("/rebalancings", response_model=BenchmarkRebalancingResponse)
async def record_rebalancing(
    payload: BenchmarkRebalancingCreate, db: AsyncSession = Depends(get_db)
):
    return await BenchmarkService.record_rebalancing(db, payload)


@router.get("/{benchmark_id}/validate", response_model=BenchmarkQualityValidationResponse)
async def validate_benchmark(
    benchmark_id: str,
    as_of_date: date = Query(...),
    db: AsyncSession = Depends(get_db),
):
    return await BenchmarkService.validate_constituents(db, benchmark_id, as_of_date)
