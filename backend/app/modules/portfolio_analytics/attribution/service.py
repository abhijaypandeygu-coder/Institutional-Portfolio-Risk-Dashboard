"""Service layer for M10 Brinson & Carino Performance Attribution."""
from decimal import Decimal, ROUND_HALF_UP
from typing import List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.portfolio_analytics.attribution.brinson_math import (
    compute_carino_linked_attribution,
    compute_single_period_brinson,
)
from backend.app.modules.portfolio_analytics.attribution.models import AttributionRunRecord
from backend.app.modules.portfolio_analytics.attribution.schemas import (
    MultiPeriodAttributionRequest,
    SinglePeriodAttributionRequest,
)


def _dec8(val: float) -> Decimal:
    return Decimal(str(val)).quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP)


class AttributionService:
    """Executes and persists single-period and Carino-linked Brinson attribution."""

    @staticmethod
    async def run_single_period(
        db: AsyncSession, req: SinglePeriodAttributionRequest
    ) -> AttributionRunRecord:
        res = compute_single_period_brinson(
            segments=[s.model_dump() for s in req.segments],
            methodology=req.methodology,
            reported_portfolio_return=req.reported_portfolio_return,
            reported_benchmark_return=req.reported_benchmark_return,
        )
        rec = AttributionRunRecord(
            portfolio_id=req.portfolio_id,
            benchmark_id=req.benchmark_id,
            methodology=res["methodology"],
            linking_methodology="SINGLE_PERIOD",
            currency=req.currency.upper(),
            active_return=_dec8(res["active_return"]),
            allocation_effect=_dec8(res["allocation_effect"]),
            selection_effect=_dec8(res["selection_effect"]),
            interaction_effect=_dec8(res["interaction_effect"]),
            attribution_residual=_dec8(res["attribution_residual"]),
            details_json=res,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def run_multi_period_carino(
        db: AsyncSession, req: MultiPeriodAttributionRequest
    ) -> AttributionRunRecord:
        res = compute_carino_linked_attribution(
            periods=[
                {"period_label": p.period_label, "segments": [s.model_dump() for s in p.segments]}
                for p in req.periods
            ],
            methodology=req.methodology,
        )
        rec = AttributionRunRecord(
            portfolio_id=req.portfolio_id,
            benchmark_id=req.benchmark_id,
            methodology=res["methodology"],
            linking_methodology="CARINO",
            currency=req.currency.upper(),
            active_return=_dec8(res["cumulative_active_return"]),
            allocation_effect=_dec8(res["linked_allocation_effect"]),
            selection_effect=_dec8(res["linked_selection_effect"]),
            interaction_effect=_dec8(res["linked_interaction_effect"]),
            attribution_residual=_dec8(res["reconciliation_residual"]),
            details_json=res,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def list_runs(db: AsyncSession, portfolio_id: str) -> List[AttributionRunRecord]:
        res = await db.execute(
            select(AttributionRunRecord)
            .where(AttributionRunRecord.portfolio_id == portfolio_id)
            .order_by(AttributionRunRecord.created_at.desc())
        )
        return list(res.scalars().all())
