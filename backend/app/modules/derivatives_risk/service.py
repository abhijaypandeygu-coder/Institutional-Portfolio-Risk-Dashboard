"""Service layer for M14 Derivatives, Greeks & Margin Risk."""
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.derivatives_risk.greeks_math import (
    compute_bsm_greeks,
    evaluate_nonlinear_repricing,
)
from backend.app.modules.derivatives_risk.models import (
    DerivativeSensitivityResult,
    MarginRequirementRecord,
    MarginSource,
)
from backend.app.modules.derivatives_risk.schemas import (
    GreeksCalculationRequest,
    MarginRequirementCreate,
    MarginStressRequest,
    NonlinearRepricingRequest,
)


def _dec(val: float, places: str = "0.000001") -> Decimal:
    return Decimal(str(val)).quantize(Decimal(places), rounding=ROUND_HALF_UP)


class DerivativesRiskService:
    """Computes and persists option Greeks, nonlinear repricing, and margin risk."""

    @staticmethod
    async def calculate_and_store_greeks(
        db: AsyncSession, req: GreeksCalculationRequest
    ) -> DerivativeSensitivityResult:
        res = compute_bsm_greeks(
            spot=req.spot,
            strike=req.strike,
            time_to_expiry_years=req.time_to_expiry_years,
            risk_free_rate=req.risk_free_rate,
            implied_vol=req.implied_vol,
            option_type=req.option_type,
            dividend_yield=req.dividend_yield,
            quantity=req.quantity,
            contract_multiplier=req.contract_multiplier,
        )
        rec = DerivativeSensitivityResult(
            portfolio_id=req.portfolio_id,
            instrument_id=req.instrument_id,
            underlying_id=req.underlying_id,
            currency=req.currency.upper(),
            position_value=_dec(res["position_value"], "0.0001"),
            delta=_dec(res["delta"]),
            gamma=_dec(res["gamma"]),
            vega=_dec(res["vega"]),
            theta_daily=_dec(res["theta_daily"]),
            rho=_dec(res["rho"]),
            vanna=_dec(res["vanna"]),
            volga=_dec(res["volga"]),
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    def evaluate_nonlinear(req: NonlinearRepricingRequest) -> Dict[str, Any]:
        return evaluate_nonlinear_repricing(
            spot=req.spot,
            strike=req.strike,
            time_to_expiry_years=req.time_to_expiry_years,
            risk_free_rate=req.risk_free_rate,
            implied_vol=req.implied_vol,
            option_type=req.option_type,
            spot_shock_pct=req.spot_shock_pct,
            vol_shock_abs=req.vol_shock_abs,
            rate_shock_abs=req.rate_shock_abs,
            dividend_yield=req.dividend_yield,
            quantity=req.quantity,
            contract_multiplier=req.contract_multiplier,
        )

    @staticmethod
    async def record_margin(
        db: AsyncSession, payload: MarginRequirementCreate
    ) -> MarginRequirementRecord:
        total_req = payload.initial_margin + max(Decimal("0"), payload.variation_margin)
        if payload.posted_collateral > 0:
            util = ((total_req / payload.posted_collateral) * Decimal("100")).quantize(
                Decimal("0.0001"), rounding=ROUND_HALF_UP
            )
        else:
            util = Decimal("100.0000") if total_req > 0 else Decimal("0.0000")

        available = max(Decimal("0"), payload.posted_collateral - total_req)
        deficit = max(Decimal("0"), total_req - payload.posted_collateral)
        is_actual = payload.margin_source in (
            MarginSource.BROKER_REPORTED,
            MarginSource.EXCHANGE_CLEARINGHOUSE,
        )

        rec = MarginRequirementRecord(
            portfolio_id=payload.portfolio_id,
            margin_source=payload.margin_source.value,
            is_actual_external_margin=is_actual,
            provider_or_exchange=payload.provider_or_exchange.upper(),
            currency=payload.currency.upper(),
            initial_margin=payload.initial_margin,
            maintenance_margin=payload.maintenance_margin,
            variation_margin=payload.variation_margin,
            posted_collateral=payload.posted_collateral,
            margin_utilization_pct=util,
            available_margin=available,
            margin_deficit=deficit,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    def simulate_margin_stress(req: MarginStressRequest) -> Dict[str, Any]:
        """
        Simulated margin stress test. Explicitly marked as internal simulation,
        never treated as an actual broker/exchange margin call.
        """
        multiplier = Decimal(
            str(
                1.0
                + abs(req.spot_shock_pct)
                + max(0.0, req.vol_shock_pct)
                + max(0.0, req.liquidity_haircut_pct)
                + max(0.0, req.concentration_addon_pct)
            )
        )
        stressed_margin = (req.base_initial_margin * multiplier).quantize(
            Decimal("0.0001"), rounding=ROUND_HALF_UP
        )
        additional_required = max(Decimal("0"), stressed_margin - req.posted_collateral)
        return {
            "portfolio_id": req.portfolio_id,
            "currency": req.currency.upper(),
            "is_simulated_estimate": True,
            "is_actual_margin_call": False,
            "base_initial_margin": req.base_initial_margin,
            "stressed_margin_estimate": stressed_margin,
            "posted_collateral": req.posted_collateral,
            "simulated_margin_deficit": additional_required,
        }

    @staticmethod
    async def list_portfolio_greeks(
        db: AsyncSession, portfolio_id: str
    ) -> List[DerivativeSensitivityResult]:
        res = await db.execute(
            select(DerivativeSensitivityResult)
            .where(DerivativeSensitivityResult.portfolio_id == portfolio_id)
            .order_by(DerivativeSensitivityResult.calculated_at.desc())
        )
        return list(res.scalars().all())

    @staticmethod
    async def list_portfolio_margins(
        db: AsyncSession, portfolio_id: str
    ) -> List[MarginRequirementRecord]:
        res = await db.execute(
            select(MarginRequirementRecord)
            .where(MarginRequirementRecord.portfolio_id == portfolio_id)
            .order_by(MarginRequirementRecord.recorded_at.desc())
        )
        return list(res.scalars().all())
