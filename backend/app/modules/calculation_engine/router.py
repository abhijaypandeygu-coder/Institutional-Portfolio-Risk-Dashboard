"""FastAPI Router for M20 Calculation Engine, Snapshots & Walk-Forward Backtesting."""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.calculation_engine.dag_engine import CyclicDependencyError
from backend.app.modules.calculation_engine.schemas import (
    BacktestRunResponse,
    CalculationDefinitionCreate,
    CalculationDefinitionResponse,
    CalculationRunCompleteRequest,
    CalculationRunFailRequest,
    CalculationRunResponse,
    CalculationRunSubmitRequest,
    IncrementalInvalidateRequest,
    IntradayEventRequest,
    SnapshotResponse,
    WalkForwardBacktestRequest,
)
from backend.app.modules.calculation_engine.service import CalculationEngineService
from backend.app.modules.calculation_engine.walk_forward import (
    execute_walk_forward_backtest,
)

router = APIRouter(prefix="/api/v1", tags=["M20 Calculation Engine & Orchestration"])


@router.post("/calculations/definitions", response_model=CalculationDefinitionResponse)
async def register_calculation_definition(
    payload: CalculationDefinitionCreate, db: AsyncSession = Depends(get_db)
):
    return await CalculationEngineService.register_definition(db, payload)


@router.get("/calculations/definitions", response_model=List[CalculationDefinitionResponse])
async def list_calculation_definitions(db: AsyncSession = Depends(get_db)):
    return await CalculationEngineService.list_definitions(db)


@router.post("/calculations", response_model=CalculationRunResponse)
async def submit_calculation_run(
    payload: CalculationRunSubmitRequest, db: AsyncSession = Depends(get_db)
):
    try:
        return await CalculationEngineService.submit_run(db, payload)
    except CyclicDependencyError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/calculations", response_model=List[CalculationRunResponse])
async def list_calculation_runs(db: AsyncSession = Depends(get_db)):
    return await CalculationEngineService.list_runs(db)


@router.post("/calculations/{run_id}/start", response_model=CalculationRunResponse)
async def start_calculation_run(run_id: str, db: AsyncSession = Depends(get_db)):
    try:
        return await CalculationEngineService.start_run(db, run_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/calculations/{run_id}/complete", response_model=SnapshotResponse)
async def complete_calculation_run(
    run_id: str,
    payload: CalculationRunCompleteRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        return await CalculationEngineService.complete_run(db, run_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/calculations/{run_id}/fail", response_model=CalculationRunResponse)
async def fail_calculation_run(
    run_id: str,
    payload: CalculationRunFailRequest,
    db: AsyncSession = Depends(get_db),
):
    return await CalculationEngineService.fail_run(db, run_id, payload.error_message)


@router.post("/calculations/{run_id}/retry", response_model=CalculationRunResponse)
async def retry_calculation_run(run_id: str, db: AsyncSession = Depends(get_db)):
    try:
        return await CalculationEngineService.retry_run(db, run_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/calculations/{run_id}/cancel", response_model=CalculationRunResponse)
async def cancel_calculation_run(run_id: str, db: AsyncSession = Depends(get_db)):
    try:
        return await CalculationEngineService.cancel_run(db, run_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/calculations/intraday/event")
async def process_intraday_event(
    payload: IntradayEventRequest, db: AsyncSession = Depends(get_db)
):
    return await CalculationEngineService.evaluate_intraday_event(db, payload)


@router.post("/calculations/recalculate/invalidate")
async def invalidate_downstream_calculations(
    payload: IncrementalInvalidateRequest, db: AsyncSession = Depends(get_db)
):
    return await CalculationEngineService.invalidate_downstream(db, payload)


@router.get("/calculations/snapshots/compare")
async def compare_calculation_snapshots(
    snapshot_a: str = Query(...),
    snapshot_b: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    return await CalculationEngineService.compare_snapshots(db, snapshot_a, snapshot_b)


@router.post("/backtesting/walk-forward", response_model=BacktestRunResponse)
async def run_walk_forward_backtest(
    payload: WalkForwardBacktestRequest, db: AsyncSession = Depends(get_db)
):
    try:
        return await execute_walk_forward_backtest(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
