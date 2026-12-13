"""M29.06.01-03 & M29.06.10-11: API Load, Calculation & Database Performance Benchmarks."""
import json
from pathlib import Path
import uuid
import httpx
import pytest
from sqlalchemy import select, text

from backend.app.core.config import settings
from backend.app.core.database import AsyncSessionLocal, engine, init_db
from backend.app.main import app
from backend.app.modules.cross_asset_valuation.derivatives_options import price_option_bsm
from backend.app.modules.cross_asset_valuation.fixed_income import price_fixed_rate_bond
from backend.app.modules.feed_registry.models import FeedRegistry
from backend.app.modules.infrastructure_platform.testing_infrastructure.reference.math_reference import (
    FinancialMathReference,
)
from backend.app.modules.portfolio_management.portfolio_creation.models import (
    CreationSourceEnum,
    MarketScopeEnum,
    Portfolio,
    PortfolioLifecycleStatus,
    PortfolioTypeEnum,
)
from backend.app.modules.quality_validation.performance_stress_harness import (
    WORKLOAD_PROFILES,
    compare_against_performance_baseline,
    enforce_stress_test_safety,
    generate_synthetic_portfolio_dataset,
    run_async_workload,
)


def _load_perf_baselines() -> dict:
    p = Path(__file__).resolve().parent / "baselines" / "performance_baselines_v1.json"
    return json.loads(p.read_text(encoding="utf-8"))["thresholds"]


@pytest.mark.performance
def test_safety_controls_block_production_and_unbounded_ceilings(monkeypatch):
    """Section 19: Verify stress harness refuses production execution and enforces workload ceilings."""
    monkeypatch.setenv("ENVIRONMENT", "production")
    with pytest.raises(RuntimeError, match="Refusing to run M29.06"):
        enforce_stress_test_safety(concurrency=2, total_operations=10)

    monkeypatch.setenv("ENVIRONMENT", "test")
    with pytest.raises(ValueError, match="exceeds safety ceiling"):
        enforce_stress_test_safety(concurrency=500, total_operations=10)
    with pytest.raises(ValueError, match="exceeds safety ceiling"):
        enforce_stress_test_safety(concurrency=4, total_operations=999_999)


@pytest.mark.performance
async def test_multi_tier_calculation_benchmarks_preserve_exact_financial_correctness():
    """M29.06.01B & Section 18: Benchmark SMALL, MEDIUM, and LARGE portfolios while verifying exact Decimal results."""
    baselines = _load_perf_baselines()

    for tier in ("SMALL", "MEDIUM", "LARGE"):
        ds = generate_synthetic_portfolio_dataset(tier=tier, seed=2026)

        async def _calc_suite(_idx: int) -> str:
            exp = FinancialMathReference.calculate_gross_and_net_exposure(ds["positions"])
            assert exp["gross_exposure"] == ds["expected_gross_exposure"]
            assert exp["net_exposure"] == ds["expected_net_exposure"]

            rets = [float(x) for x in ds["portfolio_returns"]]
            losses = [-r for r in rets]
            vol = FinancialMathReference.calculate_sample_volatility(rets, annualization_factor=252.0)
            var_95 = FinancialMathReference.calculate_historical_var(losses, confidence_level=0.95)
            es_95 = FinancialMathReference.calculate_expected_shortfall(losses, confidence_level=0.95)
            assert vol > 0.0 and es_95 >= var_95

            bond = price_fixed_rate_bond(1000.0, 0.05, 5.0, 0.05, frequency=2)
            opt = price_option_bsm(100.0, 100.0, 1.0, 0.05, 0.20, "CALL")
            assert abs(bond["clean_price"] - 1000.0) < 1e-4 and opt["price"] > 0.0
            return "OK"

        report = await run_async_workload(
            test_id=f"BMK_CALC_{tier}",
            category="CALCULATION_BENCHMARK",
            operation=_calc_suite,
            concurrency=2,
            total_operations=12,
            workload_profile="LIGHT",
            dataset_tier=tier,
        )
        assert report.failed_operations == 0
        assert report.latency.p95_ms >= report.latency.p50_ms >= report.latency.min_ms

        if tier == "LARGE":
            cmp = compare_against_performance_baseline(report, baselines["CALC_LARGE_PORTFOLIO_SUITE"])
            assert cmp["passed"] is True, f"Calculation benchmark regression: {cmp}"


@pytest.mark.performance
@pytest.mark.load_test
async def test_api_mixed_workload_load_profile_and_baseline_gate():
    """M29.06.01A & M29.06.02: Execute realistic mixed read/write API traffic under NORMAL profile."""
    await init_db()
    baselines = _load_perf_baselines()
    profile = WORKLOAD_PROFILES["NORMAL"]
    ro_headers = {"X-API-Key": str(settings.API_KEY_READ_ONLY)}
    tag = uuid.uuid4().hex[:6].upper()

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # Warmup ASGI middleware & first route resolution before steady-state load measurement
        await client.get("/health")
        await client.get("/api/v1/portfolios?limit=1")

        async def _mixed_api_op(idx: int) -> str:
            slot = idx % 5
            if slot == 0:
                r = await client.get("/health")
            elif slot == 1:
                r = await client.get("/api/v1/portfolios?limit=10")
            elif slot == 2:
                r = await client.get("/api/v1/instruments/?limit=10", headers=ro_headers)
            elif slot == 3:
                r = await client.get("/api/v1/exports/datasets")
            else:
                code = f"PRF_PORT_{tag}_{idx}"
                r = await client.post(
                    "/api/v1/portfolios",
                    json={
                        "portfolio_code": code,
                        "portfolio_name": f"Load Test Fund {code}",
                        "short_name": f"LD{idx}",
                        "base_currency": "USD",
                    },
                )
            return str(r.status_code)

        report = await run_async_workload(
            test_id="LOAD_API_MIXED_NORMAL",
            category="API_LOAD_TEST",
            operation=_mixed_api_op,
            concurrency=profile.concurrency,
            total_operations=profile.total_requests,
            workload_profile=profile.name,
            dataset_tier="SMALL",
        )

    assert report.failed_operations == 0, f"Unexpected HTTP errors: {report.status_distribution}"
    assert report.ops_per_sec > 0.0
    cmp = compare_against_performance_baseline(report, baselines["API_MIXED_WORKLOAD_NORMAL"])
    assert cmp["passed"] is True, f"API load regression against baseline: {cmp}"


@pytest.mark.performance
@pytest.mark.load_test
async def test_database_query_plan_index_usage_concurrent_rw_and_session_cleanup():
    """M29.06.03: Verify indexed query plan, concurrent DB read/write latency, and connection cleanup after error."""
    await init_db()
    baselines = _load_perf_baselines()
    tag = uuid.uuid4().hex[:6].upper()

    # 1. Inspect query execution plan on indexed feed_registry.feed_code lookup
    async with engine.connect() as conn:
        if engine.dialect.name == "sqlite":
            plan_rows = (
                await conn.execute(
                    text("EXPLAIN QUERY PLAN SELECT id, feed_name FROM feed_registry WHERE feed_code = 'NSE_TEST'")
                )
            ).fetchall()
            plan_text = " ".join(str(r) for r in plan_rows).upper()
            assert "INDEX" in plan_text, f"Expected index lookup in SQLite query plan, got: {plan_text}"

    # 2. Concurrent readers and writers
    async def _db_rw_op(idx: int) -> str:
        async with AsyncSessionLocal() as session:
            if idx % 3 == 0:
                p_id = f"DB_PERF_{tag}_{idx}"
                session.add(
                    Portfolio(
                        portfolio_id=p_id,
                        portfolio_code=p_id,
                        portfolio_name=f"DB Perf Portfolio {idx}",
                        short_name="DBP",
                        base_currency="USD",
                        lifecycle_status=PortfolioLifecycleStatus.ACTIVE,
                        portfolio_type=PortfolioTypeEnum.DISCRETIONARY,
                        creation_source=CreationSourceEnum.MANUAL_ADMINISTRATION,
                        market_scope=MarketScopeEnum.UNITED_STATES,
                        created_by="PERF_TEST",
                    )
                )
                await session.commit()
            else:
                await session.execute(select(Portfolio).limit(15))
                await session.execute(select(FeedRegistry).limit(15))
        return "OK"

    report = await run_async_workload(
        test_id="DB_CONCURRENT_RW",
        category="DATABASE_PERFORMANCE",
        operation=_db_rw_op,
        concurrency=4,
        total_operations=18,
        workload_profile="NORMAL",
        dataset_tier="SMALL",
    )
    assert report.failed_operations == 0
    cmp = compare_against_performance_baseline(report, baselines["DB_CONCURRENT_READ_WRITE"])
    assert cmp["passed"] is True, f"Database concurrent RW regression: {cmp}"

    # 3. Connection cleanup after exception
    with pytest.raises(RuntimeError):
        async with AsyncSessionLocal() as broken_session:
            await broken_session.execute(select(Portfolio).limit(1))
            raise RuntimeError("Simulated mid-session failure")

    # Pool/engine must remain immediately usable with zero leaked lock
    async with AsyncSessionLocal() as healthy_session:
        res = await healthy_session.execute(select(Portfolio).limit(1))
        assert res is not None
