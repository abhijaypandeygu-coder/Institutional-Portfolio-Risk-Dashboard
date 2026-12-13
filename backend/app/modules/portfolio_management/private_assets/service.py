"""Service layer for Private Assets & Alternative Investments."""
from datetime import date
from decimal import Decimal
from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.portfolio_management.private_assets.models import (
    PrivateAssetCashFlow,
    PrivateAssetMaster,
    PrivateAssetValuation,
    PrivateCashFlowType,
)
from backend.app.modules.portfolio_management.private_assets.schemas import (
    PrivateAssetCreate,
    PrivateAssetSummaryResponse,
    PrivateCashFlowCreate,
    PrivateValuationCreate,
)


class PrivateAssetService:
    """Manages private assets, commitments/calls/distributions, and stale valuation detection."""

    @staticmethod
    async def create_asset(db: AsyncSession, payload: PrivateAssetCreate) -> PrivateAssetMaster:
        asset = PrivateAssetMaster(
            instrument_id=payload.instrument_id,
            asset_name=payload.asset_name,
            legal_entity=payload.legal_entity,
            asset_category=payload.asset_category.value,
            fund_manager=payload.fund_manager,
            vintage_year=payload.vintage_year,
            currency=payload.currency.upper(),
            committed_capital=payload.committed_capital,
            update_frequency=payload.update_frequency.upper(),
            staleness_threshold_days=payload.staleness_threshold_days,
            is_illiquid=payload.is_illiquid,
        )
        db.add(asset)
        await db.flush()
        await db.refresh(asset)
        return asset

    @staticmethod
    async def list_assets(db: AsyncSession) -> List[PrivateAssetMaster]:
        res = await db.execute(select(PrivateAssetMaster).order_by(PrivateAssetMaster.asset_name))
        return list(res.scalars().all())

    @staticmethod
    async def record_valuation(
        db: AsyncSession, payload: PrivateValuationCreate
    ) -> PrivateAssetValuation:
        val = PrivateAssetValuation(
            asset_id=payload.asset_id,
            valuation_date=payload.valuation_date,
            reported_nav=payload.reported_nav,
            estimated_value=payload.estimated_value,
            valuation_classification=payload.valuation_classification.value,
            valuation_source=payload.valuation_source,
            valuation_methodology=payload.valuation_methodology,
            currency=payload.currency.upper(),
        )
        db.add(val)
        await db.flush()
        await db.refresh(val)
        return val

    @staticmethod
    async def record_cashflow(
        db: AsyncSession, payload: PrivateCashFlowCreate
    ) -> PrivateAssetCashFlow:
        cf = PrivateAssetCashFlow(
            asset_id=payload.asset_id,
            event_type=payload.event_type.value,
            effective_date=payload.effective_date,
            amount=payload.amount,
            currency=payload.currency.upper(),
            notes=payload.notes,
        )
        db.add(cf)
        await db.flush()
        await db.refresh(cf)
        return cf

    @staticmethod
    async def get_asset_summary(
        db: AsyncSession, asset_id: str, as_of_date: Optional[date] = None
    ) -> PrivateAssetSummaryResponse:
        asset = (
            await db.execute(select(PrivateAssetMaster).where(PrivateAssetMaster.asset_id == asset_id))
        ).scalar_one()

        cfs = list(
            (
                await db.execute(
                    select(PrivateAssetCashFlow).where(PrivateAssetCashFlow.asset_id == asset_id)
                )
            )
            .scalars()
            .all()
        )
        called = sum(
            (
                c.amount
                for c in cfs
                if c.event_type in (PrivateCashFlowType.CAPITAL_CALL.value, PrivateCashFlowType.CONTRIBUTION.value)
            ),
            Decimal("0"),
        )
        distributions = sum(
            (c.amount for c in cfs if c.event_type == PrivateCashFlowType.DISTRIBUTION.value),
            Decimal("0"),
        )
        uncalled = (
            max(Decimal("0"), asset.committed_capital - called)
            if asset.committed_capital is not None
            else None
        )

        latest_val = (
            await db.execute(
                select(PrivateAssetValuation)
                .where(PrivateAssetValuation.asset_id == asset_id)
                .order_by(PrivateAssetValuation.valuation_date.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

        ref_date = as_of_date or date.today()
        if latest_val is None:
            return PrivateAssetSummaryResponse(
                asset_id=asset.asset_id,
                asset_name=asset.asset_name,
                asset_category=asset.asset_category,
                currency=asset.currency,
                committed_capital=asset.committed_capital,
                called_capital=called,
                uncalled_commitment=uncalled,
                total_distributions=distributions,
                is_stale=True,
                valuation_status="UNAVAILABLE",
            )

        freshness = (ref_date - latest_val.valuation_date).days
        is_stale = freshness > asset.staleness_threshold_days
        return PrivateAssetSummaryResponse(
            asset_id=asset.asset_id,
            asset_name=asset.asset_name,
            asset_category=asset.asset_category,
            currency=asset.currency,
            committed_capital=asset.committed_capital,
            called_capital=called,
            uncalled_commitment=uncalled,
            total_distributions=distributions,
            latest_valuation_date=latest_val.valuation_date,
            latest_reported_nav=latest_val.reported_nav,
            latest_estimated_value=latest_val.estimated_value,
            valuation_classification=latest_val.valuation_classification,
            is_stale=is_stale,
            freshness_days=freshness,
            valuation_status="STALE" if is_stale else "AVAILABLE",
        )
