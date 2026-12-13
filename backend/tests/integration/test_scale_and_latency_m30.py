from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from backend.app.core.database import Base
from backend.app.modules.derivatives_risk.greeks_math import compute_bsm_greeks
from backend.app.modules.operational_resilience.scale_and_latency import (
    ScaleAndLatencyService,
    WorkloadConcurrencyController,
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


@pytest.mark.asyncio
async def test_capacity_targets_concurrency_backpressure_freshness_and_benchmarks(db_session):
    # 1. Capacity target: separate configured target vs tested capacity vs utilization
    tgt = await ScaleAndLatencyService.register_capacity_target(
        db_session,
        target_name="Active Portfolios Target",
        dimension="PORTFOLIOS",
        configured_target=100.0,
        current_utilization=85.0,
        tested_capacity=None,
    )
    assert tgt.status == "WARNING"
    assert tgt.tested_capacity is None

    # 2. Interactive vs Batch Concurrency Back-Pressure
    ctrl = WorkloadConcurrencyController(max_interactive=2, max_batch=1)
    assert ctrl.admit("INTERACTIVE")["admitted"] is True
    assert ctrl.admit("BATCH")["admitted"] is True
    assert ctrl.admit("BATCH")["admitted"] is False
    ctrl.release("BATCH")
    assert ctrl.admit("BATCH")["admitted"] is True

    # 3. Freshness policy: FRESH -> DELAYED -> STALE (blocked) -> MISSING (blocked)
    await ScaleAndLatencyService.configure_freshness_policy(
        db_session,
        data_category="MARKET_PRICE",
        expected_refresh_seconds=60,
        max_acceptable_age_seconds=300,
        block_calculation_on_stale=True,
    )
    now = datetime.now(timezone.utc)
    fresh = await ScaleAndLatencyService.evaluate_freshness(
        db_session, "MARKET_PRICE", now - timedelta(seconds=20), now_utc=now
    )
    assert fresh["freshness_state"] == "FRESH"
    assert fresh["calculation_allowed"] is True

    delayed = await ScaleAndLatencyService.evaluate_freshness(
        db_session, "MARKET_PRICE", now - timedelta(seconds=120), now_utc=now
    )
    assert delayed["freshness_state"] == "DELAYED"
    assert delayed["calculation_allowed"] is True

    stale = await ScaleAndLatencyService.evaluate_freshness(
        db_session, "MARKET_PRICE", now - timedelta(seconds=600), now_utc=now
    )
    assert stale["freshness_state"] == "STALE"
    assert stale["calculation_allowed"] is False

    missing = await ScaleAndLatencyService.evaluate_freshness(
        db_session, "MARKET_PRICE", None, now_utc=now
    )
    assert missing["freshness_state"] == "MISSING"
    assert missing["calculation_allowed"] is False

    # 4. Real measured benchmark on compute_bsm_greeks
    bmk = await ScaleAndLatencyService.run_and_persist_benchmark(
        db_session,
        workflow_name="bsm_greeks_single",
        workload_profile="TARGET",
        func=compute_bsm_greeks,
        spot=105.0,
        strike=100.0,
        time_to_expiry_years=0.5,
        risk_free_rate=0.04,
        implied_vol=0.25,
        option_type="CALL",
        warmup_iterations=3,
        measured_iterations=25,
    )
    assert bmk.iterations == 25
    assert bmk.ops_per_sec > 0
    assert bmk.p95_ms >= 0
