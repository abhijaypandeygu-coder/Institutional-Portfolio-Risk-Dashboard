"""Service layer for Cross-Methodology Integrated Portfolio Risk View."""
from datetime import datetime, timezone
from decimal import Decimal
from typing import List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.credit_counterparty_risk.models import (
    CounterpartyExposureResult,
    CreditRiskResult,
)
from backend.app.modules.derivatives_risk.models import (
    DerivativeSensitivityResult,
    MarginRequirementRecord,
)
from backend.app.modules.risk_governance.integrated_risk.schemas import (
    IntegratedRiskSummaryResponse,
)
from backend.app.modules.risk_governance.parameters.models import RiskParameterConfig
from backend.app.modules.risk_governance.validation.models import (
    ModelValidationRecord,
    VarBacktestRecord,
)


class IntegratedRiskService:
    """Aggregates distinct risk measures across M11-M21 without blindly summing incompatible metrics."""

    @staticmethod
    async def get_integrated_risk(
        db: AsyncSession, portfolio_id: str, currency: str = "USD"
    ) -> IntegratedRiskSummaryResponse:
        greeks = list(
            (
                await db.execute(
                    select(DerivativeSensitivityResult).where(
                        DerivativeSensitivityResult.portfolio_id == portfolio_id
                    )
                )
            )
            .scalars()
            .all()
        )
        margins = list(
            (
                await db.execute(
                    select(MarginRequirementRecord)
                    .where(MarginRequirementRecord.portfolio_id == portfolio_id)
                    .order_by(MarginRequirementRecord.recorded_at.desc())
                )
            )
            .scalars()
            .all()
        )
        cpty_exps = list(
            (
                await db.execute(
                    select(CounterpartyExposureResult).where(
                        CounterpartyExposureResult.portfolio_id == portfolio_id
                    )
                )
            )
            .scalars()
            .all()
        )
        credit_res = list(
            (
                await db.execute(
                    select(CreditRiskResult).where(CreditRiskResult.portfolio_id == portfolio_id)
                )
            )
            .scalars()
            .all()
        )
        backtests = list(
            (
                await db.execute(
                    select(VarBacktestRecord)
                    .where(VarBacktestRecord.portfolio_id == portfolio_id)
                    .order_by(VarBacktestRecord.created_at.desc())
                    .limit(3)
                )
            )
            .scalars()
            .all()
        )
        configs = list(
            (
                await db.execute(
                    select(RiskParameterConfig).where(
                        RiskParameterConfig.portfolio_scope == portfolio_id,
                        RiskParameterConfig.is_active == True,  # noqa: E712
                    )
                )
            )
            .scalars()
            .all()
        )
        validations = list(
            (
                await db.execute(
                    select(ModelValidationRecord)
                    .order_by(ModelValidationRecord.created_at.desc())
                    .limit(5)
                )
            )
            .scalars()
            .all()
        )

        discrepancies: List[str] = []
        for v in validations:
            if v.discrepancy_detected:
                discrepancies.append(
                    f"Model discrepancy flagged for {v.methodology_code} ({v.model_version})."
                )

        total_delta = sum((g.delta for g in greeks), Decimal("0"))
        total_gamma = sum((g.gamma for g in greeks), Decimal("0"))
        total_vega = sum((g.vega for g in greeks), Decimal("0"))
        total_theta = sum((g.theta_daily for g in greeks), Decimal("0"))
        total_rho = sum((g.rho for g in greeks), Decimal("0"))

        latest_actual_margin = next((m for m in margins if m.is_actual_external_margin), None)
        latest_est_margin = next((m for m in margins if not m.is_actual_external_margin), None)

        total_cpty_net_col = sum((e.net_collateralized_exposure for e in cpty_exps), Decimal("0"))
        total_pfe = sum(
            (e.potential_future_exposure or Decimal("0") for e in cpty_exps), Decimal("0")
        )
        total_ecl = sum((c.expected_credit_loss for c in credit_res), Decimal("0"))

        return IntegratedRiskSummaryResponse(
            portfolio_id=portfolio_id,
            currency=currency.upper(),
            as_of=datetime.now(timezone.utc),
            market_risk={
                "latest_backtests": [
                    {
                        "backtest_id": b.backtest_id,
                        "methodology_code": b.methodology_code,
                        "confidence_level": str(b.confidence_level),
                        "exceptions": b.exception_count,
                        "kupiec_p_value": str(b.kupiec_p_value),
                        "conditional_coverage_p_value": str(b.conditional_coverage_p_value),
                    }
                    for b in backtests
                ],
                "var_es_endpoint": "/api/v1/market-risk/var",
            },
            factor_and_residual_risk={
                "systematic_endpoint": "/api/v1/factor-risk/systematic-risk",
                "idiosyncratic_endpoint": "/api/v1/factor-risk/idiosyncratic-risk",
                "decomposition_rule": "Total Variance = Systematic Variance + Residual Variance (residual covariance preserved when estimated)",
            },
            derivatives_and_margin={
                "portfolio_greeks": {
                    "positions_count": len(greeks),
                    "delta": str(total_delta),
                    "gamma": str(total_gamma),
                    "vega": str(total_vega),
                    "theta_daily": str(total_theta),
                    "rho": str(total_rho),
                },
                "actual_external_margin": (
                    {
                        "source": latest_actual_margin.margin_source,
                        "initial_margin": str(latest_actual_margin.initial_margin),
                        "utilization_pct": str(latest_actual_margin.margin_utilization_pct),
                        "deficit": str(latest_actual_margin.margin_deficit),
                    }
                    if latest_actual_margin
                    else None
                ),
                "internal_estimated_margin": (
                    {
                        "initial_margin": str(latest_est_margin.initial_margin),
                        "utilization_pct": str(latest_est_margin.margin_utilization_pct),
                    }
                    if latest_est_margin
                    else None
                ),
            },
            liquidity_and_concentration={
                "liquidity_endpoint": "/api/v1/microstructure/liquidity-estimation",
                "concentration_endpoint": "/api/v1/risk-management/concentration",
                "hhi_convention": "Conventional HHI computed strictly over nonnegative normalized exposure weights.",
            },
            credit_and_counterparty={
                "counterparty_count": len(cpty_exps),
                "total_net_collateralized_exposure": str(total_cpty_net_col),
                "total_potential_future_exposure": str(total_pfe),
                "total_simplified_ecl": str(total_ecl),
            },
            governance_status={
                "active_parameter_configs": len(configs),
                "recent_validations": len(validations),
            },
            discrepancies=discrepancies,
        )
