"""FastAPI Router for M03.05-M03.08 Reconciliation Engine."""
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.market_data_quality.reconciliation.schemas import (
    CashReconcileRequest,
    CorporateActionValidateRequest,
    NavReconcileRequest,
    PositionReconcileRequest,
    ReconciliationRunResponse,
    TradeReconcileRequest,
)
from backend.app.modules.market_data_quality.reconciliation.service import (
    ReconciliationService,
)

router = APIRouter(prefix="/api/v1/reconciliation", tags=["M03.05-08 Reconciliation Engine"])


@router.post("/positions", response_model=ReconciliationRunResponse)
async def reconcile_positions(
    payload: PositionReconcileRequest, db: AsyncSession = Depends(get_db)
):
    return await ReconciliationService.reconcile_positions(db, payload)


@router.post("/cash", response_model=ReconciliationRunResponse)
async def reconcile_cash(
    payload: CashReconcileRequest, db: AsyncSession = Depends(get_db)
):
    return await ReconciliationService.reconcile_cash(db, payload)


@router.post("/trades", response_model=ReconciliationRunResponse)
async def reconcile_trades(
    payload: TradeReconcileRequest, db: AsyncSession = Depends(get_db)
):
    try:
        return await ReconciliationService.reconcile_trades(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/nav", response_model=ReconciliationRunResponse)
async def reconcile_nav(
    payload: NavReconcileRequest, db: AsyncSession = Depends(get_db)
):
    return await ReconciliationService.reconcile_nav(db, payload)


@router.post("/corporate-actions", response_model=ReconciliationRunResponse)
async def validate_corporate_action(
    payload: CorporateActionValidateRequest, db: AsyncSession = Depends(get_db)
):
    return await ReconciliationService.validate_corporate_action_sources(db, payload)


@router.get("/breaks", response_model=List[ReconciliationRunResponse])
@router.get("/m03-breaks", response_model=List[ReconciliationRunResponse])
async def list_reconciliation_breaks(db: AsyncSession = Depends(get_db)):
    return await ReconciliationService.list_breaks(db)
