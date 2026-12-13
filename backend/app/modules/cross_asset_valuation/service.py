"""Service layer for M09 Cross-Asset Valuation, Fair Value Hierarchy & IPV."""
from decimal import Decimal, ROUND_HALF_UP
from typing import List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.cross_asset_valuation.models import (
    FairValueAssessment,
    FairValueLevel,
    IndependentPriceVerification,
    ValuationAdjustmentRecord,
    ValuationModelRegistry,
    ValuationResultRecord,
)
from backend.app.modules.cross_asset_valuation.schemas import (
    FairValueAssessmentCreate,
    IpvVerifyRequest,
    ValuationAdjustmentCreate,
    ValuationModelCreate,
)


class CrossAssetValuationService:
    """Manages M09 model registry, fair-value hierarchy, IPV, and valuation adjustments."""

    @staticmethod
    async def register_model(
        db: AsyncSession, payload: ValuationModelCreate
    ) -> ValuationModelRegistry:
        mod = ValuationModelRegistry(
            model_code=payload.model_code.upper(),
            model_name=payload.model_name,
            supported_asset_classes=[a.upper() for a in payload.supported_asset_classes],
            purpose=payload.purpose,
            mathematical_formula=payload.mathematical_formula,
            required_inputs=payload.required_inputs,
            limitations=payload.limitations,
            model_version=payload.model_version,
        )
        db.add(mod)
        await db.flush()
        await db.refresh(mod)
        return mod

    @staticmethod
    async def list_models(db: AsyncSession) -> List[ValuationModelRegistry]:
        res = await db.execute(
            select(ValuationModelRegistry).order_by(ValuationModelRegistry.model_code)
        )
        return list(res.scalars().all())

    @staticmethod
    async def assess_fair_value(
        db: AsyncSession, payload: FairValueAssessmentCreate
    ) -> FairValueAssessment:
        """
        Enforces input-observability rules for Fair-Value Hierarchy:
        - LEVEL_1 requires observable_inputs and zero unobservable_inputs.
        - LEVEL_3 applies when significant unobservable_inputs exist.
        """
        if payload.fair_value_level == FairValueLevel.LEVEL_1 and payload.unobservable_inputs:
            raise ValueError(
                "LEVEL_1 fair value cannot have unobservable inputs; classify as LEVEL_2 or LEVEL_3."
            )
        rec = FairValueAssessment(
            instrument_id=payload.instrument_id,
            valuation_date=payload.valuation_date,
            fair_value_level=payload.fair_value_level.value,
            accounting_policy=payload.accounting_policy.upper(),
            observable_inputs=payload.observable_inputs,
            unobservable_inputs=payload.unobservable_inputs,
            rationale=payload.rationale,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def verify_independent_price(
        db: AsyncSession, req: IpvVerifyRequest
    ) -> IndependentPriceVerification:
        """
        Independent Price Verification (IPV): compares primary vs independent price
        without silently overwriting the primary valuation price.
        """
        abs_diff = abs(req.primary_price - req.independent_price).quantize(
            Decimal("0.000001"), rounding=ROUND_HALF_UP
        )
        rel_diff_pct = (
            (abs_diff / req.independent_price) * Decimal("100")
        ).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
        status = "PASSED" if rel_diff_pct <= req.tolerance_pct else "EXCEPTION"

        rec = IndependentPriceVerification(
            instrument_id=req.instrument_id,
            valuation_date=req.valuation_date,
            currency=req.currency.upper(),
            primary_price=req.primary_price,
            primary_source=req.primary_source.upper(),
            independent_price=req.independent_price,
            independent_source=req.independent_source.upper(),
            abs_difference=abs_diff,
            rel_difference_pct=rel_diff_pct,
            tolerance_pct=req.tolerance_pct,
            status=status,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def list_ipv_exceptions(db: AsyncSession) -> List[IndependentPriceVerification]:
        res = await db.execute(
            select(IndependentPriceVerification)
            .where(IndependentPriceVerification.status == "EXCEPTION")
            .order_by(IndependentPriceVerification.created_at.desc())
        )
        return list(res.scalars().all())

    @staticmethod
    async def record_adjustment(
        db: AsyncSession, payload: ValuationAdjustmentCreate
    ) -> ValuationAdjustmentRecord:
        rec = ValuationAdjustmentRecord(
            instrument_id=payload.instrument_id,
            valuation_id=payload.valuation_id,
            adjustment_type=payload.adjustment_type.upper(),
            amount=payload.amount,
            currency=payload.currency.upper(),
            methodology=payload.methodology,
            effective_date=payload.effective_date,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def list_results(db: AsyncSession) -> List[ValuationResultRecord]:
        res = await db.execute(
            select(ValuationResultRecord)
            .order_by(ValuationResultRecord.calculated_at.desc())
            .limit(100)
        )
        return list(res.scalars().all())
