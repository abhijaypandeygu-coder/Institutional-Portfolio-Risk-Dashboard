"""Service layer for M07-M08 Portfolio Accounting Data Coverage."""
from datetime import date
from decimal import Decimal
from typing import List, Optional
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.portfolio_management.accounting_coverage.models import (
    AccountingDomain,
    AccountingReconciliationDiff,
    AccountingStagingRecord,
)
from backend.app.modules.portfolio_management.accounting_coverage.schemas import (
    AccountingReconcileRequest,
    AccountingStagingCreate,
)


class AccountingCoverageService:
    """Ingests, normalizes, and reconciles portfolio accounting data without duplicating M08 ledger."""

    @staticmethod
    async def ingest_staging_record(
        db: AsyncSession, payload: AccountingStagingCreate
    ) -> AccountingStagingRecord:
        rec = AccountingStagingRecord(
            portfolio_id=payload.portfolio_id,
            account_id=payload.account_id,
            domain=payload.domain.value,
            subtype=payload.subtype.upper(),
            record_origin=payload.record_origin.value,
            source_provider=payload.source_provider.upper(),
            external_reference_id=payload.external_reference_id,
            instrument_id=payload.instrument_id,
            effective_date=payload.effective_date,
            currency=payload.currency.upper(),
            quantity=payload.quantity,
            gross_amount=payload.gross_amount,
            net_amount=payload.net_amount,
            cost_basis=payload.cost_basis,
            market_value=payload.market_value,
            tax_withheld=payload.tax_withheld,
            total_liabilities=payload.total_liabilities,
            payload_metadata=payload.payload_metadata,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def list_staging_records(
        db: AsyncSession,
        portfolio_id: str,
        domain: Optional[AccountingDomain] = None,
        effective_date: Optional[date] = None,
    ) -> List[AccountingStagingRecord]:
        conditions = [AccountingStagingRecord.portfolio_id == portfolio_id]
        if domain:
            conditions.append(AccountingStagingRecord.domain == domain.value)
        if effective_date:
            conditions.append(AccountingStagingRecord.effective_date == effective_date)
        res = await db.execute(
            select(AccountingStagingRecord)
            .where(and_(*conditions))
            .order_by(AccountingStagingRecord.effective_date.desc())
        )
        return list(res.scalars().all())

    @staticmethod
    async def reconcile_values(
        db: AsyncSession, req: AccountingReconcileRequest
    ) -> AccountingReconciliationDiff:
        """
        Reconcile external/imported record against internal M08 authoritative ledger.
        Missing values are never treated as zero.
        """
        if req.external_value is None and req.internal_ledger_value is None:
            status = "MISSING_BOTH"
            diff_amt = None
            note = "Both external and internal ledger values are missing (not treated as zero)."
        elif req.external_value is None:
            status = "MISSING_EXTERNAL"
            diff_amt = None
            note = "External broker/custodian value is missing."
        elif req.internal_ledger_value is None:
            status = "MISSING_INTERNAL"
            diff_amt = None
            note = "Internal M08 authoritative ledger value is missing."
        else:
            diff_amt = req.external_value - req.internal_ledger_value
            if abs(diff_amt) <= req.tolerance:
                status = "MATCHED"
                note = "Reconciled within tolerance."
            else:
                status = "DISCREPANCY"
                note = f"Discrepancy of {diff_amt} {req.currency.upper()} detected."

        diff = AccountingReconciliationDiff(
            portfolio_id=req.portfolio_id,
            domain=req.domain.value,
            effective_date=req.effective_date,
            currency=req.currency.upper(),
            external_value=req.external_value,
            internal_ledger_value=req.internal_ledger_value,
            difference_amount=diff_amt,
            status=status,
            notes=note,
        )
        db.add(diff)
        await db.flush()
        await db.refresh(diff)
        return diff
