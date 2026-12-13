from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from backend.app.core.database import Base
from backend.app.modules.dashboard_visualization.explainable_ux.contracts import (
    FreshnessState,
    ValidationBadgeState,
    ValueState,
)
from backend.app.modules.dashboard_visualization.explainable_ux.service import (
    ExplainableUxService,
)


@pytest.fixture
async def db_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session
    await engine.dispose()


def test_missing_and_suppressed_values_never_coerce_to_zero():
    missing_env = ExplainableUxService.build_explainable_metric(
        metric_id="otc_cva",
        metric_name="OTC CVA",
        owning_module="M16",
        value=0.0,  # even if caller passes 0.0, MISSING must force None
        unit="CURRENCY",
        currency="USD",
        value_state=ValueState.MISSING,
        freshness_state=FreshnessState.MISSING,
        model_id="MOD_CVA",
        model_version="1.0.0",
        methodology="Hazard-curve discounted exposure",
        validation_status=ValidationBadgeState.PENDING_VALIDATION,
        definition="Counterparty credit valuation adjustment.",
        limitations=["Credit curve unavailable"],
    )
    assert missing_env.value is None
    assert missing_env.value_state == ValueState.MISSING

    suppressed_env = ExplainableUxService.build_explainable_metric(
        metric_id="client_nav",
        metric_name="Restricted Client NAV",
        owning_module="M08",
        value=5_000_000.0,
        unit="CURRENCY",
        currency="USD",
        value_state=ValueState.SUPPRESSED,
        freshness_state=FreshnessState.FRESH,
        model_id="MOD_NAV",
        model_version="1.0.0",
        methodology="Ledger NAV",
        validation_status=ValidationBadgeState.VALIDATED,
        definition="Net asset value.",
        limitations=[],
    )
    assert suppressed_env.value is None


def test_distinct_timestamps_drilldown_and_scenario_comparability():
    metrics = ExplainableUxService.get_portfolio_explainable_metrics("PORT_UX_01")
    var_metric = metrics[0]
    assert var_metric.market_timestamp != var_metric.ingestion_timestamp
    assert var_metric.valuation_timestamp != var_metric.calculation_timestamp
    assert var_metric.is_additive_decomposition is False
    assert var_metric.confidence_level == 0.99

    drilldown = ExplainableUxService.build_portfolio_drilldown("PORT_UX_01")
    assert drilldown["portfolio_id"] == "PORT_UX_01"
    levels = [n["level"] for n in drilldown["nodes"]]
    assert levels == ["PORTFOLIO", "ASSET_CLASS", "SECURITY", "FACTOR"]

    now = datetime.now(timezone.utc)
    comparisons = ExplainableUxService.compare_scenarios_ux(
        baseline_valuation_ts=now,
        baseline_model_version="2.1.0",
        scenarios=[
            {
                "scenario_id": "SCN_MATCH",
                "scenario_name": "2008 Crisis",
                "scenario_category": "HISTORICAL",
                "valuation_timestamp": now,
                "model_version": "2.1.0",
                "baseline_nav": 5_000_000.0,
                "scenario_nav": 4_000_000.0,
                "pnl_delta": -1_000_000.0,
            },
            {
                "scenario_id": "SCN_MISMATCH",
                "scenario_name": "Stale Model Shock",
                "scenario_category": "HYPOTHETICAL",
                "valuation_timestamp": now - timedelta(hours=3),
                "model_version": "1.9.0",
                "baseline_nav": 5_000_000.0,
                "scenario_nav": 4_500_000.0,
                "pnl_delta": -500_000.0,
            },
        ],
    )
    assert comparisons[0].comparable is True
    assert comparisons[0].comparability_warning is None
    assert comparisons[1].comparable is False
    assert "Model version mismatch" in comparisons[1].comparability_warning
    assert "Valuation timestamp differs" in comparisons[1].comparability_warning


@pytest.mark.asyncio
async def test_user_display_preferences_persistence(db_session):
    pref = await ExplainableUxService.upsert_user_preference(
        db_session,
        user_id="analyst-1",
        preferred_portfolio_id="PORT_INDIA_US",
        preferred_currency="INR",
        default_horizon_days=10,
        saved_filters={"asset_class": "EQUITY"},
    )
    assert pref.preferred_currency == "INR"
    assert pref.default_horizon_days == 10
    assert pref.saved_filters["asset_class"] == "EQUITY"
