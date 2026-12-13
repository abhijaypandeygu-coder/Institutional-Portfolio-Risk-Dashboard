"""M03 Reconciliation & Control Totals Router."""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.market_data_quality.reconciliation.control_totals import (
    ReconciliationControlTotalResult,
    ReconciliationExceptionTicket,
    ReconciliationSignoffRecord,
)

router = APIRouter(prefix="/api/v1/reconciliations", tags=["M03 Reconciliation & Control Totals"])


@router.get("/overview")
async def get_reconciliation_overview(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    total_runs = (await db.execute(select(func.count(ReconciliationControlTotalResult.id)))).scalar_one()
    breaks = (
        await db.execute(
            select(func.count(ReconciliationControlTotalResult.id)).where(
                ReconciliationControlTotalResult.status == "BREAK"
            )
        )
    ).scalar_one()
    open_exceptions = (
        await db.execute(
            select(func.count(ReconciliationExceptionTicket.id)).where(
                ReconciliationExceptionTicket.status == "OPEN"
            )
        )
    ).scalar_one()
    signoffs = (await db.execute(select(func.count(ReconciliationSignoffRecord.id)))).scalar_one()

    return {
        "total_control_total_runs": total_runs,
        "runs_with_breaks": breaks,
        "open_exceptions": open_exceptions,
        "signed_off_runs": signoffs,
    }


@router.get("/financial-totals")
async def list_control_totals(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(ReconciliationControlTotalResult))).scalars().all()
    return [
        {
            "run_id": r.run_id,
            "category": r.category,
            "portfolio_id": r.portfolio_id,
            "currency": r.currency,
            "expected_value": float(r.expected_value) if r.expected_value is not None else None,
            "actual_value": float(r.actual_value) if r.actual_value is not None else None,
            "difference": float(r.difference) if r.difference is not None else None,
            "status": r.status,
        }
        for r in rows
    ]


@router.get("/exceptions")
async def list_reconciliation_exceptions(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(ReconciliationExceptionTicket))).scalars().all()
    return [
        {
            "exception_id": r.exception_id,
            "run_id": r.run_id,
            "category": r.category,
            "severity": r.severity,
            "routed_module": r.routed_module,
            "assigned_owner": r.assigned_owner,
            "status": r.status,
        }
        for r in rows
    ]
