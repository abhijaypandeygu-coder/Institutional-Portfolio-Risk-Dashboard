"""FastAPI Router for M10 Custom Benchmark Construction & Rebalancing."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.portfolio_analytics.benchmark_engine.schemas import (
    BenchmarkConstructionResult,
    BenchmarkRebalanceRequest,
    CustomBenchmarkCreateRequest,
)
from backend.app.modules.portfolio_analytics.benchmark_engine.service import (
    BenchmarkEngineService,
)

router = APIRouter(prefix="/api/v1/benchmarks", tags=["M10 Custom Benchmark & Rebalancing"])


@router.post("/custom", response_model=BenchmarkConstructionResult)
async def construct_custom_benchmark(
    payload: CustomBenchmarkCreateRequest, db: AsyncSession = Depends(get_db)
):
    return await BenchmarkEngineService.construct_custom_benchmark(db, payload)


@router.post("/{benchmark_id}/rebalance", response_model=BenchmarkConstructionResult)
async def rebalance_benchmark(
    benchmark_id: str,
    payload: BenchmarkRebalanceRequest,
    db: AsyncSession = Depends(get_db),
):
    return await BenchmarkEngineService.rebalance_benchmark(db, benchmark_id, payload)
