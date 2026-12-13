"""M30.01-M30.05: Capacity Profiles, Targets, Concurrency Back-Pressure, Freshness & Benchmarks."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional

from sqlalchemy import Boolean, DateTime, Float, Integer, JSON, String, Text, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base
from backend.app.modules.infrastructure_platform.testing_infrastructure.services.benchmark_service import (
    PerformanceBenchmarkService,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class CapacityWorkloadProfile(Base):
    """M30.01-M30.02 Configurable Workload Profiles (Development, Expected, Target, Peak, Stress)."""
    __tablename__ = "m30_capacity_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"PRF_{uuid.uuid4().hex[:8].upper()}"
    )
    profile_name: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    profile_tier: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # DEVELOPMENT, EXPECTED, TARGET, PEAK, STRESS
    target_portfolios: Mapped[int] = mapped_column(Integer, nullable=False)
    target_positions_per_portfolio: Mapped[int] = mapped_column(Integer, nullable=False)
    target_instruments: Mapped[int] = mapped_column(Integer, nullable=False)
    target_scenarios: Mapped[int] = mapped_column(Integer, nullable=False)
    target_factors: Mapped[int] = mapped_column(Integer, nullable=False)
    target_concurrent_users: Mapped[int] = mapped_column(Integer, nullable=False)
    target_concurrent_batches: Mapped[int] = mapped_column(Integer, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class CapacityTargetRecord(Base):
    """M30.12 Capacity Target Registry separating Configured Target vs Tested Capacity vs Utilization."""
    __tablename__ = "m30_capacity_targets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    target_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"TGT_{uuid.uuid4().hex[:8].upper()}"
    )
    target_name: Mapped[str] = mapped_column(String(128), nullable=False)
    dimension: Mapped[str] = mapped_column(
        String(64), nullable=False
    )  # PORTFOLIOS, POSITIONS, INSTRUMENTS, HOLDINGS, SCENARIOS, FACTORS
    configured_target: Mapped[float] = mapped_column(Float, nullable=False)
    tested_capacity: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    current_utilization: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    warning_threshold_pct: Mapped[float] = mapped_column(Float, nullable=False, default=80.0)
    critical_threshold_pct: Mapped[float] = mapped_column(Float, nullable=False, default=95.0)
    unit: Mapped[str] = mapped_column(String(32), nullable=False, default="COUNT")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="WITHIN_TARGET")


class DataFreshnessPolicy(Base):
    """M30.05 Per-Category Data & Calculation Freshness Policy."""
    __tablename__ = "m30_freshness_policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    policy_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"FRS_{uuid.uuid4().hex[:8].upper()}"
    )
    data_category: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    expected_refresh_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    max_acceptable_age_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    block_calculation_on_stale: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class BenchmarkExecutionRecord(Base):
    """M30.04 & M29 Persisted Benchmark Execution & Regression Tracking."""
    __tablename__ = "m30_benchmark_executions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    benchmark_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"BMK_{uuid.uuid4().hex[:8].upper()}"
    )
    workflow_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    workload_profile: Mapped[str] = mapped_column(String(64), nullable=False)
    iterations: Mapped[int] = mapped_column(Integer, nullable=False)
    ops_per_sec: Mapped[float] = mapped_column(Float, nullable=False)
    p50_ms: Mapped[float] = mapped_column(Float, nullable=False)
    p95_ms: Mapped[float] = mapped_column(Float, nullable=False)
    p99_ms: Mapped[float] = mapped_column(Float, nullable=False)
    mem_delta_mb: Mapped[float] = mapped_column(Float, nullable=False)
    regression_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class WorkloadConcurrencyController:
    """M30.03 Interactive vs Batch Isolation & Back-Pressure Guard."""

    def __init__(self, max_interactive: int = 20, max_batch: int = 4) -> None:
        self.max_interactive = max_interactive
        self.max_batch = max_batch
        self.active_interactive = 0
        self.active_batch = 0

    def admit(self, workload_kind: str) -> Dict[str, Any]:
        kind = workload_kind.upper()
        if kind == "INTERACTIVE":
            if self.active_interactive >= self.max_interactive:
                return {"admitted": False, "reason": "BACKPRESSURE_INTERACTIVE_LIMIT"}
            self.active_interactive += 1
            return {"admitted": True, "active": self.active_interactive}
        if kind == "BATCH":
            if self.active_batch >= self.max_batch:
                return {"admitted": False, "reason": "BACKPRESSURE_BATCH_LIMIT"}
            self.active_batch += 1
            return {"admitted": True, "active": self.active_batch}
        raise ValueError(f"Unknown workload_kind: {workload_kind}")

    def release(self, workload_kind: str) -> None:
        kind = workload_kind.upper()
        if kind == "INTERACTIVE" and self.active_interactive > 0:
            self.active_interactive -= 1
        elif kind == "BATCH" and self.active_batch > 0:
            self.active_batch -= 1


class ScaleAndLatencyService:
    """Manages capacity targets, freshness evaluation, and persisted M29 benchmarks."""

    @staticmethod
    async def register_capacity_target(
        db: AsyncSession,
        target_name: str,
        dimension: str,
        configured_target: float,
        current_utilization: float = 0.0,
        tested_capacity: Optional[float] = None,
        warning_threshold_pct: float = 80.0,
        critical_threshold_pct: float = 95.0,
    ) -> CapacityTargetRecord:
        pct = (current_utilization / max(configured_target, 1e-9)) * 100.0
        status = (
            "CRITICAL" if pct >= critical_threshold_pct
            else ("WARNING" if pct >= warning_threshold_pct else "WITHIN_TARGET")
        )
        rec = CapacityTargetRecord(
            target_name=target_name,
            dimension=dimension.upper(),
            configured_target=configured_target,
            tested_capacity=tested_capacity,
            current_utilization=current_utilization,
            warning_threshold_pct=warning_threshold_pct,
            critical_threshold_pct=critical_threshold_pct,
            status=status,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def configure_freshness_policy(
        db: AsyncSession,
        data_category: str,
        expected_refresh_seconds: int,
        max_acceptable_age_seconds: int,
        block_calculation_on_stale: bool = True,
    ) -> DataFreshnessPolicy:
        pol = DataFreshnessPolicy(
            data_category=data_category.upper(),
            expected_refresh_seconds=expected_refresh_seconds,
            max_acceptable_age_seconds=max_acceptable_age_seconds,
            block_calculation_on_stale=block_calculation_on_stale,
        )
        db.add(pol)
        await db.flush()
        await db.refresh(pol)
        return pol

    @staticmethod
    async def evaluate_freshness(
        db: AsyncSession, data_category: str, observation_ts_utc: Optional[datetime], now_utc: Optional[datetime] = None
    ) -> Dict[str, Any]:
        pol = (
            await db.execute(
                select(DataFreshnessPolicy).where(
                    DataFreshnessPolicy.data_category == data_category.upper()
                )
            )
        ).scalar_one()
        if observation_ts_utc is None:
            return {"freshness_state": "MISSING", "calculation_allowed": not pol.block_calculation_on_stale}
        curr = now_utc or utc_now()
        obs = observation_ts_utc if observation_ts_utc.tzinfo else observation_ts_utc.replace(tzinfo=timezone.utc)
        age_sec = max((curr - obs).total_seconds(), 0.0)
        if age_sec <= pol.expected_refresh_seconds:
            state = "FRESH"
            allowed = True
        elif age_sec <= pol.max_acceptable_age_seconds:
            state = "DELAYED"
            allowed = True
        else:
            state = "STALE"
            allowed = not pol.block_calculation_on_stale
        return {
            "freshness_state": state,
            "age_seconds": round(age_sec, 2),
            "calculation_allowed": allowed,
        }

    @staticmethod
    async def run_and_persist_benchmark(
        db: AsyncSession,
        workflow_name: str,
        workload_profile: str,
        func: Callable,
        *args,
        warmup_iterations: int = 3,
        measured_iterations: int = 20,
        regression_threshold_pct: float = 25.0,
        **kwargs,
    ) -> BenchmarkExecutionRecord:
        prev = (
            await db.execute(
                select(BenchmarkExecutionRecord)
                .where(BenchmarkExecutionRecord.workflow_name == workflow_name)
                .order_by(BenchmarkExecutionRecord.id.desc())
            )
        ).scalars().first()

        res = PerformanceBenchmarkService.measure_function_performance(
            func,
            *args,
            warmup_iterations=warmup_iterations,
            measured_iterations=measured_iterations,
            **kwargs,
        )
        p95 = res["latency_ms"]["p95"]
        regressed = False
        if prev is not None and prev.p95_ms > 0:
            pct_increase = ((p95 - prev.p95_ms) / prev.p95_ms) * 100.0
            if pct_increase > regression_threshold_pct:
                regressed = True

        rec = BenchmarkExecutionRecord(
            workflow_name=workflow_name,
            workload_profile=workload_profile.upper(),
            iterations=res["iterations"],
            ops_per_sec=res["ops_per_sec"],
            p50_ms=res["latency_ms"]["p50"],
            p95_ms=p95,
            p99_ms=res["latency_ms"]["p99"],
            mem_delta_mb=res["resource_metrics"]["mem_delta_mb"],
            regression_detected=regressed,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec
