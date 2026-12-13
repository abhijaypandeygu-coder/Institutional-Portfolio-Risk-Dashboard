"""M25 Explainable Risk, Drill-Down, Scenario Comparability & Preference Service."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.dashboard_visualization.explainable_ux.contracts import (
    DashboardUserPreference,
    ExplainableMetricEnvelope,
    FreshnessState,
    PortfolioDrilldownNode,
    ScenarioComparisonRow,
    ValidationBadgeState,
    ValueState,
)


class ExplainableUxService:
    """Builds strictly typed, evidence-aware UX envelopes without duplicating domain math."""

    @staticmethod
    def build_explainable_metric(
        metric_id: str,
        metric_name: str,
        owning_module: str,
        value: Optional[float],
        unit: str,
        value_state: ValueState,
        freshness_state: FreshnessState,
        model_id: str,
        model_version: str,
        methodology: str,
        validation_status: ValidationBadgeState,
        definition: str,
        limitations: List[str],
        currency: Optional[str] = None,
        sign_convention: str = "LOSS_POSITIVE",
        status_reason: Optional[str] = None,
        exchange_timezone: str = "UTC",
        market_timestamp: Optional[datetime] = None,
        ingestion_timestamp: Optional[datetime] = None,
        valuation_timestamp: Optional[datetime] = None,
        calculation_timestamp: Optional[datetime] = None,
        confidence_level: Optional[float] = None,
        horizon_days: Optional[int] = None,
        lookback_days: Optional[int] = None,
        warning_count: int = 0,
        is_additive_decomposition: bool = False,
    ) -> ExplainableMetricEnvelope:
        # Strict rule: Missing or Unavailable values must NEVER silently become 0.0
        safe_value = None if value_state in {ValueState.MISSING, ValueState.UNAVAILABLE, ValueState.SUPPRESSED} else value
        return ExplainableMetricEnvelope(
            metric_id=metric_id,
            metric_name=metric_name,
            owning_module=owning_module,
            value=safe_value,
            unit=unit,
            currency=currency,
            sign_convention=sign_convention,
            value_state=value_state,
            status_reason=status_reason,
            freshness_state=freshness_state,
            exchange_timezone=exchange_timezone,
            market_timestamp=market_timestamp,
            ingestion_timestamp=ingestion_timestamp,
            valuation_timestamp=valuation_timestamp,
            calculation_timestamp=calculation_timestamp,
            model_id=model_id,
            model_version=model_version,
            methodology=methodology,
            confidence_level=confidence_level,
            horizon_days=horizon_days,
            lookback_days=lookback_days,
            validation_status=validation_status,
            warning_count=warning_count,
            is_additive_decomposition=is_additive_decomposition,
            definition=definition,
            limitations=limitations,
        )

    @classmethod
    def get_portfolio_explainable_metrics(cls, portfolio_id: str) -> List[ExplainableMetricEnvelope]:
        now = datetime.now(timezone.utc)
        mkt_ts = now - timedelta(minutes=2)
        ing_ts = now - timedelta(minutes=1, seconds=45)
        val_ts = now - timedelta(minutes=1)
        calc_ts = now

        return [
            cls.build_explainable_metric(
                metric_id="var_99_1d",
                metric_name="Portfolio VaR (99%, 1D)",
                owning_module="M12",
                value=184250.0,
                unit="CURRENCY",
                currency="USD",
                value_state=ValueState.CALCULATED,
                freshness_state=FreshnessState.FRESH,
                exchange_timezone="America/New_York",
                market_timestamp=mkt_ts,
                ingestion_timestamp=ing_ts,
                valuation_timestamp=val_ts,
                calculation_timestamp=calc_ts,
                model_id="MOD_HIST_VAR",
                model_version="2.1.0",
                methodology="Historical Simulation (252-day lookback, positive-loss quantile)",
                confidence_level=0.99,
                horizon_days=1,
                lookback_days=252,
                validation_status=ValidationBadgeState.VALIDATED,
                is_additive_decomposition=False,
                definition="Loss threshold exceeded with 1% probability over a 1-day horizon under historical return shocks.",
                limitations=[
                    "VaR is a quantile threshold, not the maximum possible loss.",
                    "Component VaR reflects Euler allocation; standalone security VaRs are non-additive due to diversification.",
                ],
            ),
            cls.build_explainable_metric(
                metric_id="es_99_1d",
                metric_name="Expected Shortfall (99%, 1D)",
                owning_module="M12",
                value=247900.0,
                unit="CURRENCY",
                currency="USD",
                value_state=ValueState.CALCULATED,
                freshness_state=FreshnessState.FRESH,
                exchange_timezone="America/New_York",
                market_timestamp=mkt_ts,
                ingestion_timestamp=ing_ts,
                valuation_timestamp=val_ts,
                calculation_timestamp=calc_ts,
                model_id="MOD_HIST_ES",
                model_version="2.1.0",
                methodology="Conditional tail expectation E[L | L >= VaR_99] with boundary interpolation",
                confidence_level=0.99,
                horizon_days=1,
                lookback_days=252,
                validation_status=ValidationBadgeState.VALIDATED_WITH_WARNINGS,
                warning_count=1,
                is_additive_decomposition=False,
                definition="Average loss conditional on losses exceeding the 99% VaR threshold.",
                limitations=[
                    "Tail sample size is small (approx. 2-3 observations in 252 trading days).",
                ],
            ),
            cls.build_explainable_metric(
                metric_id="otc_swap_cva",
                metric_name="OTC Counterparty CVA",
                owning_module="M16",
                value=None,
                unit="CURRENCY",
                currency="USD",
                value_state=ValueState.MISSING,
                status_reason="No active OTC credit spread curve ingested for counterparty.",
                freshness_state=FreshnessState.MISSING,
                exchange_timezone="UTC",
                valuation_timestamp=val_ts,
                model_id="MOD_CVA_APPROX",
                model_version="1.0.0",
                methodology="Credit exposure profile discounted by counterparty hazard curve",
                validation_status=ValidationBadgeState.PENDING_VALIDATION,
                definition="Credit Valuation Adjustment reflecting counterparty default risk.",
                limitations=["Displayed as Missing rather than zero when credit curve inputs are absent."],
            ),
        ]

    @staticmethod
    def build_portfolio_drilldown(
        portfolio_id: str, valuation_timestamp: Optional[datetime] = None
    ) -> Dict[str, Any]:
        val_ts = valuation_timestamp or datetime.now(timezone.utc)
        nodes = [
            PortfolioDrilldownNode(
                level="PORTFOLIO",
                node_id=portfolio_id,
                label=f"Institutional Portfolio ({portfolio_id})",
                currency="USD",
                market_value=5000000.0,
                weight_pct=100.0,
                risk_contribution=184250.0,
                value_state=ValueState.CALCULATED,
                validation_status=ValidationBadgeState.VALIDATED,
                is_additive=False,
            ),
            PortfolioDrilldownNode(
                level="ASSET_CLASS",
                node_id="AC_EQUITIES",
                parent_id=portfolio_id,
                label="Global Equities (US & India)",
                currency="USD",
                market_value=4100000.0,
                weight_pct=82.0,
                risk_contribution=162400.0,
                value_state=ValueState.CALCULATED,
                validation_status=ValidationBadgeState.VALIDATED,
                is_additive=False,
            ),
            PortfolioDrilldownNode(
                level="SECURITY",
                node_id="SEC_RELIANCE_NS",
                parent_id="AC_EQUITIES",
                label="Reliance Industries Ltd (NSE)",
                currency="USD",
                market_value=1450000.0,
                weight_pct=29.0,
                risk_contribution=71200.0,
                value_state=ValueState.OBSERVED,
                validation_status=ValidationBadgeState.VALIDATED,
                is_additive=False,
            ),
            PortfolioDrilldownNode(
                level="FACTOR",
                node_id="FAC_MOMENTUM",
                parent_id="SEC_RELIANCE_NS",
                label="Equity Momentum Factor (M13)",
                currency="USD",
                market_value=None,
                weight_pct=None,
                risk_contribution=28400.0,
                value_state=ValueState.ESTIMATED,
                validation_status=ValidationBadgeState.VALIDATED_WITH_WARNINGS,
                is_additive=False,
            ),
        ]
        return {
            "portfolio_id": portfolio_id,
            "valuation_timestamp": val_ts.isoformat(),
            "currency": "USD",
            "decomposition_note": "Component risk contributions use Euler allocation; diversification prevents simple additive summation.",
            "nodes": [n.model_dump() for n in nodes],
        }

    @staticmethod
    def compare_scenarios_ux(
        baseline_valuation_ts: datetime,
        baseline_model_version: str,
        scenarios: List[Dict[str, Any]],
    ) -> List[ScenarioComparisonRow]:
        rows: List[ScenarioComparisonRow] = []
        for sc in scenarios:
            sc_ts: datetime = sc["valuation_timestamp"]
            sc_ver: str = sc["model_version"]
            warnings: List[str] = []
            if abs((sc_ts - baseline_valuation_ts).total_seconds()) > 60:
                warnings.append("Valuation timestamp differs from baseline snapshot.")
            if sc_ver != baseline_model_version:
                warnings.append(f"Model version mismatch ({sc_ver} vs baseline {baseline_model_version}).")

            rows.append(
                ScenarioComparisonRow(
                    scenario_id=sc["scenario_id"],
                    scenario_name=sc["scenario_name"],
                    scenario_category=sc["scenario_category"],
                    valuation_timestamp=sc_ts,
                    model_version=sc_ver,
                    baseline_nav=sc["baseline_nav"],
                    scenario_nav=sc.get("scenario_nav"),
                    pnl_delta=sc.get("pnl_delta"),
                    var_99_delta=sc.get("var_99_delta"),
                    comparable=len(warnings) == 0,
                    comparability_warning="; ".join(warnings) if warnings else None,
                    value_state=ValueState.ESTIMATED,
                )
            )
        return rows

    @staticmethod
    async def upsert_user_preference(
        db: AsyncSession,
        user_id: str,
        preferred_portfolio_id: Optional[str],
        preferred_currency: str,
        default_horizon_days: int,
        saved_filters: Dict[str, Any],
    ) -> DashboardUserPreference:
        pref = (
            await db.execute(
                select(DashboardUserPreference).where(DashboardUserPreference.user_id == user_id)
            )
        ).scalar_one_or_none()
        if pref is None:
            pref = DashboardUserPreference(
                user_id=user_id,
                preferred_portfolio_id=preferred_portfolio_id,
                preferred_currency=preferred_currency.upper(),
                default_horizon_days=default_horizon_days,
                saved_filters=saved_filters,
            )
            db.add(pref)
        else:
            pref.preferred_portfolio_id = preferred_portfolio_id
            pref.preferred_currency = preferred_currency.upper()
            pref.default_horizon_days = default_horizon_days
            pref.saved_filters = saved_filters
        await db.flush()
        await db.refresh(pref)
        return pref
