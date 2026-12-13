"""FastAPI Router for M07-M08 Portfolio Accounting Data Coverage."""
from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.portfolio_management.accounting_coverage.models import AccountingDomain
from backend.app.modules.portfolio_management.accounting_coverage.schemas import (
    AccountingReconcileRequest,
    AccountingReconcileResponse,
    AccountingStagingCreate,
    AccountingStagingResponse,
)
from backend.app.modules.portfolio_management.accounting_coverage.service import (
    AccountingCoverageService,
)

router = APIRouter(prefix="/api/v1/accounting-coverage", tags=["M07-M08 Accounting Coverage"])


@router.post("/staging", response_model=AccountingStagingResponse)
async def ingest_staging_record(
    payload: AccountingStagingCreate, db: AsyncSession = Depends(get_db)
):
    return await AccountingCoverageService.ingest_staging_record(db, payload)


@router.get("/staging/{portfolio_id}", response_model=List[AccountingStagingResponse])
async def list_staging_records(
    portfolio_id: str,
    domain: Optional[AccountingDomain] = Query(default=None),
    effective_date: Optional[date] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    return await AccountingCoverageService.list_staging_records(
        db, portfolio_id, domain=domain, effective_date=effective_date
    )


@router.post("/reconcile", response_model=AccountingReconcileResponse)
async def reconcile_accounting_values(
    payload: AccountingReconcileRequest, db: AsyncSession = Depends(get_db)
):
    return await AccountingCoverageService.reconcile_values(db, payload)
