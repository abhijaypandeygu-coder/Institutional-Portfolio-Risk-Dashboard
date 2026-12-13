"""Service layer for M03.10 Controlled Data Overrides with Separation of Duties."""
from typing import List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.market_data_quality.overrides.models import (
    DataOverrideRecord,
    OverrideStatus,
)
from backend.app.modules.market_data_quality.overrides.schemas import (
    DataOverrideCreate,
    OverrideActionRequest,
)


class DataOverrideService:
    """Governs data overrides with backend-enforced separation of duties and source preservation."""

    @staticmethod
    async def create_override(
        db: AsyncSession, payload: DataOverrideCreate
    ) -> DataOverrideRecord:
        status = (
            OverrideStatus.ACTIVE
            if payload.override_type == "AUTOMATED_RULE"
            else OverrideStatus.SUBMITTED
        )
        rec = DataOverrideRecord(
            override_type=payload.override_type,
            dataset_name=payload.dataset_name.upper(),
            record_identifier=payload.record_identifier,
            field_name=payload.field_name,
            scope=payload.scope.upper(),
            original_value=payload.original_value,
            proposed_value=payload.proposed_value,
            currency_or_unit=payload.currency_or_unit,
            reason=payload.reason,
            supporting_evidence=payload.supporting_evidence,
            requested_by=payload.requested_by,
            status=status.value,
            effective_date=payload.effective_date,
            expiry_date=payload.expiry_date,
            impacted_datasets=[d.upper() for d in payload.impacted_datasets],
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def approve_override(
        db: AsyncSession, override_id: str, req: OverrideActionRequest
    ) -> DataOverrideRecord:
        rec = (
            await db.execute(
                select(DataOverrideRecord).where(DataOverrideRecord.override_id == override_id)
            )
        ).scalar_one()
        if rec.status != OverrideStatus.SUBMITTED.value:
            raise ValueError(f"Cannot approve override in status {rec.status}.")
        if rec.override_type == "MANUAL_OVERRIDE" and req.actor == rec.requested_by:
            raise ValueError(
                "Separation of duties violation: requester cannot approve their own manual override."
            )
        rec.approved_by = req.actor
        rec.status = OverrideStatus.ACTIVE.value
        rec.recalculation_run_id = req.recalculation_run_id
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def revoke_override(
        db: AsyncSession, override_id: str, req: OverrideActionRequest
    ) -> DataOverrideRecord:
        rec = (
            await db.execute(
                select(DataOverrideRecord).where(DataOverrideRecord.override_id == override_id)
            )
        ).scalar_one()
        rec.status = OverrideStatus.REVOKED.value
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def list_overrides(db: AsyncSession) -> List[DataOverrideRecord]:
        res = await db.execute(
            select(DataOverrideRecord).order_by(DataOverrideRecord.created_at.desc())
        )
        return list(res.scalars().all())
