"""Comprehensive Tests for M20 Calculation Infrastructure, Determinism, DAG & Walk-Forward."""
from datetime import date, datetime, timedelta, timezone
import numpy as np
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.app.core.database import Base
import backend.app.modules.calculation_engine.models  # noqa: F401

from backend.app.modules.calculation_engine.dag_engine import (
    CyclicDependencyError,
    topological_sort_dag,
)
from backend.app.modules.calculation_engine.determinism import (
    get_environment_manifest,
    simulate_correlated_normal_paths,
)
from backend.app.modules.calculation_engine.lifecycle import validate_transition
from backend.app.modules.calculation_engine.models import (
    CalculationDependencyEdge,
    CalculationStatus,
    ExecutionMode,
)
from backend.app.modules.calculation_engine.numerical import (
    benchmark_workload,
    chunked_portfolio_returns,
)
from backend.app.modules.calculation_engine.schemas import (
    CalculationDefinitionCreate,
    CalculationRunCompleteRequest,
    CalculationRunSubmitRequest,
    IncrementalInvalidateRequest,
    IntradayEventRequest,
    WalkForwardBacktestRequest,
)
from backend.app.modules.calculation_engine.service import CalculationEngineService
from backend.app.modules.calculation_engine.walk_forward import (
    execute_walk_forward_backtest,
    generate_walk_forward_windows,
)


@pytest_asyncio.fixture
async def db_session() -> AsyncSession:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with session_maker() as session:
        yield session
    await engine.dispose()


def test_dag_topological_sort_and_cycle_rejection():
    levels = topological_sort_dag(
        ["MKT", "VAL", "EXP", "VAR", "FAC"],
        [("MKT", "VAL"), ("VAL", "EXP"), ("EXP", "VAR"), ("MKT", "FAC")],
    )
    assert levels[0] == ["MKT"]
    assert set(levels[1]) == {"VAL", "FAC"}
    assert levels[2] == ["EXP"]
    assert levels[3] == ["VAR"]

    with pytest.raises(CyclicDependencyError):
        topological_sort_dag(["A", "B", "C"], [("A", "B"), ("B", "C"), ("C", "A")])


def test_strict_lifecycle_transitions():
    with pytest.raises(ValueError):
        validate_transition(CalculationStatus.FAILED, CalculationStatus.COMPLETED)
    validate_transition(CalculationStatus.FAILED, CalculationStatus.QUEUED)


def test_deterministic_rng_and_vectorized_chunking():
    mu = [0.0005, 0.0003]
    cov = [[0.0004, 0.0001], [0.0001, 0.0002]]
    p1 = simulate_correlated_normal_paths(42, mu, cov, num_paths=5000, num_streams=4)
    p2 = simulate_correlated_normal_paths(42, mu, cov, num_paths=5000, num_streams=4)
    p3 = simulate_correlated_normal_paths(99, mu, cov, num_paths=5000, num_streams=4)

    assert np.array_equal(p1, p2)
    assert not np.array_equal(p1, p3)

    w = np.array([0.6, 0.4])
    ref = p1 @ w
    bench = benchmark_workload(chunked_portfolio_returns, w, p1, chunk_size=1000)
    assert np.allclose(bench["result"], ref, atol=1e-12)
    assert bench["duration_ms"] >= 0.0

    env = get_environment_manifest()
    assert env["rng_bit_generator"] == "PCG64"
    assert "numpy_version" in env


@pytest.mark.asyncio
async def test_orchestration_idempotency_snapshots_and_invalidation(db_session: AsyncSession):
    await CalculationEngineService.register_definition(
        db_session,
        CalculationDefinitionCreate(
            calculation_type="PORTFOLIO_VALUATION",
            owner_module="M09",
            description="Cross-asset portfolio valuation",
        ),
    )

    # Idempotency key prevents duplicate runs
    r1 = await CalculationEngineService.submit_run(
        db_session,
        CalculationRunSubmitRequest(
            calculation_type="PORTFOLIO_VALUATION",
            portfolio_id="PORT_1",
            idempotency_key="IDEMP_VAL_2026_06_01",
            random_seed=123,
            input_references={"price_snap": "SNAP_1"},
            parameters={"currency": "USD"},
        ),
    )
    r1_dup = await CalculationEngineService.submit_run(
        db_session,
        CalculationRunSubmitRequest(
            calculation_type="PORTFOLIO_VALUATION",
            portfolio_id="PORT_1",
            idempotency_key="IDEMP_VAL_2026_06_01",
        ),
    )
    assert r1.run_id == r1_dup.run_id

    # Downstream VaR depends on r1; unrelated run r_unrel does not
    r_var = await CalculationEngineService.submit_run(
        db_session,
        CalculationRunSubmitRequest(
            calculation_type="PORTFOLIO_VAR",
            portfolio_id="PORT_1",
            upstream_run_ids=[r1.run_id],
        ),
    )
    r_unrel = await CalculationEngineService.submit_run(
        db_session,
        CalculationRunSubmitRequest(
            calculation_type="PORTFOLIO_VALUATION",
            portfolio_id="PORT_OTHER",
        ),
    )

    # Downstream blocked until upstream completes
    with pytest.raises(ValueError, match="Blocked by upstream dependency"):
        await CalculationEngineService.start_run(db_session, r_var.run_id)

    await CalculationEngineService.start_run(db_session, r1.run_id)
    snap1 = await CalculationEngineService.complete_run(
        db_session,
        r1.run_id,
        CalculationRunCompleteRequest(outputs_summary={"nav": 1000000.0}),
    )
    assert snap1.is_immutable is True

    # Now r_var can start and complete
    await CalculationEngineService.start_run(db_session, r_var.run_id)
    snap_var = await CalculationEngineService.complete_run(
        db_session,
        r_var.run_id,
        CalculationRunCompleteRequest(outputs_summary={"var_95": 25000.0}),
    )

    # Complete unrelated run
    await CalculationEngineService.start_run(db_session, r_unrel.run_id)
    snap_unrel = await CalculationEngineService.complete_run(
        db_session,
        r_unrel.run_id,
        CalculationRunCompleteRequest(outputs_summary={"nav": 500000.0}),
    )

    # Compare snapshots
    cmp = await CalculationEngineService.compare_snapshots(
        db_session, snap1.snapshot_id, snap_var.snapshot_id
    )
    assert cmp["outputs_identical"] is False

    # Selective invalidation from r1 marks r1 and r_var STALE, leaving r_unrel COMPLETED
    inv = await CalculationEngineService.invalidate_downstream(
        db_session,
        IncrementalInvalidateRequest(changed_run_ids=[r1.run_id], reason="FX rate revised"),
    )
    assert set(inv["invalidated_run_ids"]) == {r1.run_id, r_var.run_id}
    await db_session.refresh(r_unrel)
    assert r_unrel.status == CalculationStatus.COMPLETED.value

    # Intraday event gating
    now = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
    stale_ev = await CalculationEngineService.evaluate_intraday_event(
        db_session,
        IntradayEventRequest(
            portfolio_id="PORT_1",
            instrument_id="AAPL",
            calculation_type="INTRADAY_VAR",
            event_timestamp=now - timedelta(minutes=10),
            max_staleness_seconds=60,
            portfolio_instruments=["AAPL", "MSFT"],
            reference_time=now,
        ),
    )
    assert stale_ev["accepted"] is False

    ok_ev = await CalculationEngineService.evaluate_intraday_event(
        db_session,
        IntradayEventRequest(
            portfolio_id="PORT_1",
            instrument_id="AAPL",
            calculation_type="INTRADAY_VAR",
            event_timestamp=now - timedelta(seconds=5),
            max_staleness_seconds=60,
            portfolio_instruments=["AAPL", "MSFT"],
            reference_time=now,
        ),
    )
    assert ok_ev["accepted"] is True


@pytest.mark.asyncio
async def test_walk_forward_rolling_expanding_and_embargo(db_session: AsyncSession):
    # Verify embargo prevents overlap between train_end and test_start
    wins_roll = generate_walk_forward_windows(
        total_obs=20, train_window_size=6, test_window_size=3, window_mode="ROLLING", embargo_periods=2
    )
    for w in wins_roll:
        assert w["test_start"] - w["train_end"] == 2
        assert w["train_end"] - w["train_start"] == 6

    wins_exp = generate_walk_forward_windows(
        total_obs=20, train_window_size=6, test_window_size=3, window_mode="EXPANDING", embargo_periods=1
    )
    assert wins_exp[0]["train_start"] == 0 and wins_exp[1]["train_start"] == 0
    assert wins_exp[1]["train_end"] > wins_exp[0]["train_end"]

    bt = await execute_walk_forward_backtest(
        db_session,
        WalkForwardBacktestRequest(
            model_code="MEAN_FORECAST",
            window_mode="ROLLING",
            start_date=date(2025, 1, 1),
            end_date=date(2025, 12, 31),
            train_window_size=5,
            test_window_size=2,
            embargo_periods=1,
            observations=[1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0],
        ),
    )
    assert bt.is_research_isolated is True
    assert bt.evaluation_metrics["window_count"] == 2
