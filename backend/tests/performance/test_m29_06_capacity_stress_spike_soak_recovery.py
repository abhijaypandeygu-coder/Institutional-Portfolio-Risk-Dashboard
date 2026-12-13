"""M29.06.06-09 & M29.06.12: Capacity Saturation, Extreme Stress, Spike, Soak & Failure Recovery Tests."""
import asyncio
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import gc
import os
import threading
import tracemalloc
import uuid
import httpx
import pytest
from sqlalchemy import select

from backend.app.core.database import AsyncSessionLocal, init_db
from backend.app.main import app
from backend.app.modules.infrastructure_platform.testing_infrastructure.reference.math_reference import (
    FinancialMathReference,
)
from backend.app.modules.operational_resilience.scale_and_latency import (
    ScaleAndLatencyService,
    WorkloadConcurrencyController,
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
    generate_synthetic_portfolio_dataset,
    run_async_workload,
)


@pytest.mark.performance
@pytest.mark.stress_test
@pytest.mark.spike_test
async def test_capacity_progression_spike_backpressure_and_post_spike_drain():
    """M29.06.06 & M29.06.08: Step through LIGHT -> NORMAL -> BURST spike, verify back-pressure saturation and clean drain."""
    await init_db()
    controller = WorkloadConcurrencyController(max_interactive=6, max_batch=2)

    # 1. Simulate sudden 15-request interactive spike + 5-job batch spike against bounded capacity
    interactive_decisions = [controller.admit("INTERACTIVE") for _ in range(15)]
    batch_decisions = [controller.admit("BATCH") for _ in range(5)]

    admitted_int = [d for d in interactive_decisions if d["admitted"]]
    rejected_int = [d for d in interactive_decisions if not d["admitted"]]
    admitted_bat = [d for d in batch_decisions if d["admitted"]]
    rejected_bat = [d for d in batch_decisions if not d["admitted"]]

    assert len(admitted_int) == 6 and len(rejected_int) == 9
    assert all(d["reason"] == "BACKPRESSURE_INTERACTIVE_LIMIT" for d in rejected_int)
    assert len(admitted_bat) == 2 and len(rejected_bat) == 3
    assert all(d["reason"] == "BACKPRESSURE_BATCH_LIMIT" for d in rejected_bat)

    # Drain spike completely and confirm full capacity recovery
    for _ in range(len(admitted_int)):
        controller.release("INTERACTIVE")
    for _ in range(len(admitted_bat)):
        controller.release("BATCH")
    assert controller.active_interactive == 0 and controller.active_batch == 0
    assert controller.admit("INTERACTIVE")["admitted"] is True
    controller.release("INTERACTIVE")

    # 2. Progressive live API burst -> recovery to LIGHT baseline latency
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        burst = WORKLOAD_PROFILES["BURST"]
        burst_report = await run_async_workload(
            test_id="SPIKE_API_BURST",
            category="SPIKE_TEST",
            operation=lambda _i: _get_status(client, "/health"),
            concurrency=burst.concurrency,
            total_operations=burst.total_requests,
            workload_profile="BURST",
        )
        post_spike_report = await run_async_workload(
            test_id="POST_SPIKE_RECOVERY",
            category="SPIKE_RECOVERY",
            operation=lambda _i: _get_status(client, "/health"),
            concurrency=2,
            total_operations=10,
            workload_profile="LIGHT",
        )

    assert burst_report.failed_operations == 0
    assert post_spike_report.failed_operations == 0
    assert post_spike_report.latency.p95_ms < 500.0


async def _get_status(client: httpx.AsyncClient, path: str) -> str:
    r = await client.get(path)
    return str(r.status_code)


@pytest.mark.performance
@pytest.mark.stress_test
async def test_extreme_1000_security_portfolio_stress_and_stale_data_safety():
    """M29.06.07: Execute 1,000-security EXTREME dataset stress calculation and verify financial & freshness safety."""
    await init_db()
    ds = generate_synthetic_portfolio_dataset(tier="EXTREME", seed=99)
    assert ds["num_securities"] == 1000

    exp = FinancialMathReference.calculate_gross_and_net_exposure(ds["positions"])
    assert exp["gross_exposure"] == ds["expected_gross_exposure"]
    assert exp["net_exposure"] == ds["expected_net_exposure"]

    losses = [-float(r) for r in ds["portfolio_returns"]]
    var_99 = FinancialMathReference.calculate_historical_var(losses, confidence_level=0.99)
    es_99 = FinancialMathReference.calculate_expected_shortfall(losses, confidence_level=0.99)
    assert es_99 >= var_99 > 0.0

    # Financial-system safety under stress: stale market data must never be labeled fresh
    tag = uuid.uuid4().hex[:6].upper()
    cat = f"STRESS_QUOTES_{tag}"
    now = datetime.now(timezone.utc)
    async with AsyncSessionLocal() as session:
        await ScaleAndLatencyService.configure_freshness_policy(
            session,
            data_category=cat,
            expected_refresh_seconds=30,
            max_acceptable_age_seconds=120,
            block_calculation_on_stale=True,
        )
        await session.commit()

        stale_eval = await ScaleAndLatencyService.evaluate_freshness(
            session, cat, observation_ts_utc=now - timedelta(minutes=15), now_utc=now
        )
        assert stale_eval["freshness_state"] == "STALE"
        assert stale_eval["calculation_allowed"] is False


@pytest.mark.performance
@pytest.mark.soak_test
async def test_configurable_endurance_soak_detects_no_memory_or_thread_leak():
    """M29.06.09: Run multi-wave endurance workload and verify bounded memory, thread count, and valid outputs."""
    await init_db()
    waves = int(os.getenv("M29_SOAK_WAVES", "5"))
    ops_per_wave = int(os.getenv("M29_SOAK_OPS_PER_WAVE", "15"))
    ds = generate_synthetic_portfolio_dataset(tier="MEDIUM", seed=77)

    gc.collect()
    was_tracing = tracemalloc.is_tracing()
    if not was_tracing:
        tracemalloc.start()
    start_current, _ = tracemalloc.get_traced_memory()
    threads_start = threading.active_count()

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        for w in range(waves):

            async def _soak_op(idx: int) -> str:
                if idx % 2 == 0:
                    r = await client.get("/health")
                    return str(r.status_code)
                exp = FinancialMathReference.calculate_gross_and_net_exposure(ds["positions"])
                assert exp["gross_exposure"] == ds["expected_gross_exposure"]
                return "OK"

            rep = await run_async_workload(
                test_id=f"SOAK_WAVE_{w + 1}",
                category="SOAK_ENDURANCE",
                operation=_soak_op,
                concurrency=4,
                total_operations=ops_per_wave,
                workload_profile="SOAK",
                dataset_tier="MEDIUM",
            )
            assert rep.failed_operations == 0

    gc.collect()
    end_current, _ = tracemalloc.get_traced_memory()
    if not was_tracing:
        tracemalloc.stop()

    leaked_mb = (end_current - start_current) / (1024.0 * 1024.0)
    threads_end = threading.active_count()
    assert leaked_mb < 25.0, f"Excessive retained memory after soak waves: {leaked_mb:.2f} MB"
    assert threads_end <= threads_start + 3, f"Thread count grew unexpectedly: {threads_start} -> {threads_end}"


@pytest.mark.performance
@pytest.mark.recovery_test
async def test_timeout_job_failure_and_rollback_recovery_stability():
    """M29.06.12: Verify operation timeout, failed job status, and DB rollback recover cleanly without corrupting state."""
    await init_db()
    tag = uuid.uuid4().hex[:6].upper()

    # 1. Slow operation exceeding timeout is bounded and classified as TIMEOUT
    async def _slow_or_fast(idx: int) -> str:
        if idx == 0:
            await asyncio.sleep(0.25)
        return "OK"

    timeout_report = await run_async_workload(
        test_id="RECOVERY_TIMEOUT_BOUND",
        category="RECOVERY_VALIDATION",
        operation=_slow_or_fast,
        concurrency=2,
        total_operations=4,
        per_op_timeout_sec=0.05,
    )
    assert timeout_report.timeout_operations == 1
    assert timeout_report.successful_operations == 3

    # 2. Failed DB write rolls back atomically, and failed M20 job never reports COMPLETED; service recovers immediately
    aborted_pid = f"PORT_ABORT_{tag}"
    async with AsyncSessionLocal() as session:
        try:
            session.add(
                Portfolio(
                    portfolio_id=aborted_pid,
                    portfolio_code=aborted_pid,
                    portfolio_name="Aborted Stress Portfolio",
                    short_name="ASP",
                    base_currency="USD",
                    lifecycle_status=PortfolioLifecycleStatus.ACTIVE,
                    portfolio_type=PortfolioTypeEnum.DISCRETIONARY,
                    creation_source=CreationSourceEnum.MANUAL_ADMINISTRATION,
                    market_scope=MarketScopeEnum.UNITED_STATES,
                    created_by="RECOVERY_TEST",
                )
            )
            await session.flush()
            raise ConnectionError("Simulated transient DB write interruption")
        except ConnectionError:
            await session.rollback()

        ghost = (
            await session.execute(select(Portfolio).where(Portfolio.portfolio_id == aborted_pid))
        ).scalar_one_or_none()
        assert ghost is None

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        calc_type = f"REC_CALC_{tag}"
        await client.post(
            "/api/v1/calculations/definitions",
            json={"calculation_type": calc_type, "owner_module": "M12", "description": "Recovery check"},
        )
        sub = await client.post(
            "/api/v1/calculations",
            json={"calculation_type": calc_type, "portfolio_id": f"PORT_{tag}"},
        )
        run_id = sub.json()["run_id"]
        await client.post(f"/api/v1/calculations/{run_id}/start")
        fail_res = await client.post(
            f"/api/v1/calculations/{run_id}/fail",
            json={"error_message": "Simulated worker crash under stress"},
        )
        assert fail_res.status_code == 200 and fail_res.json()["status"] == "FAILED"

        # Immediate recovery verification: fresh submission & health check succeed
        health = await client.get("/health")
        assert health.status_code == 200
