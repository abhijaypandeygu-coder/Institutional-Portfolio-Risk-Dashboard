"""SQLAlchemy 2.x Models for M20 Calculation Engine & Analytics Orchestration."""
import uuid
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class CalculationStatus(str, Enum):
    CREATED = "CREATED"
    QUEUED = "QUEUED"
    VALIDATING = "VALIDATING"
    WAITING_FOR_DEPENDENCIES = "WAITING_FOR_DEPENDENCIES"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    COMPLETED_WITH_WARNINGS = "COMPLETED_WITH_WARNINGS"
    FAILED = "FAILED"
    CANCEL_REQUESTED = "CANCEL_REQUESTED"
    CANCELLED = "CANCELLED"
    STALE = "STALE"
    SUPERSEDED = "SUPERSEDED"


class ExecutionMode(str, Enum):
    BATCH = "BATCH"
    INTRADAY = "INTRADAY"
    INCREMENTAL = "INCREMENTAL"
    FULL_RECALCULATION = "FULL_RECALCULATION"
    REPRODUCTION = "REPRODUCTION"
    BACKTEST = "BACKTEST"


class CalculationDefinition(Base):
    """M20.01 Calculation Registry & Execution Contracts."""
    __tablename__ = "m20_calculation_definitions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    calculation_type: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    owner_module: Mapped[str] = mapped_column(String(16), nullable=False)  # M09..M19
    description: Mapped[str] = mapped_column(Text, nullable=False)
    required_inputs: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    upstream_dependencies: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    default_timeout_seconds: Mapped[int] = mapped_column(Integer, default=300, nullable=False)
    supports_incremental: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class CalculationRun(Base):
    """M20.08 Calculation Run, Attempt, Lifecycle & Resource Control."""
    __tablename__ = "m20_calculation_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"RUN_{uuid.uuid4().hex[:12].upper()}"
    )
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(128), unique=True, nullable=True, index=True)
    parent_run_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    calculation_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    execution_mode: Mapped[str] = mapped_column(String(32), default=ExecutionMode.BATCH.value, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=5, nullable=False)  # 1=highest, 10=lowest

    portfolio_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    instrument_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    valuation_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    model_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    model_version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    methodology_version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    random_seed: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    status: Mapped[str] = mapped_column(String(32), default=CalculationStatus.CREATED.value, nullable=False, index=True)
    attempt_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    max_retries: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    requested_by: Mapped[str] = mapped_column(String(64), default="system", nullable=False)

    input_references: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    output_references: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    parameters: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    warnings: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    invalidation_reason: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)

    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class CalculationDependencyEdge(Base):
    """M20.02 Directed Acyclic Graph (DAG) dependency edge between calculation runs."""
    __tablename__ = "m20_calculation_dependencies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    upstream_run_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m20_calculation_runs.run_id", ondelete="CASCADE"), nullable=False, index=True
    )
    downstream_run_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m20_calculation_runs.run_id", ondelete="CASCADE"), nullable=False, index=True
    )


class CalculationSnapshot(Base):
    """M20.09 Immutable Historical Calculation Snapshot & Reproducibility Manifest."""
    __tablename__ = "m20_calculation_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    snapshot_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"SNAP_{uuid.uuid4().hex[:12].upper()}"
    )
    run_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m20_calculation_runs.run_id", ondelete="CASCADE"), unique=True, nullable=False
    )
    calculation_type: Mapped[str] = mapped_column(String(64), nullable=False)
    portfolio_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    valuation_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    model_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False)
    input_snapshot: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    parameter_config: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    rng_config: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    environment_manifest: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    outputs_summary: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    output_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    is_immutable: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class BacktestRunRecord(Base):
    """M20.10 Backtesting & Walk-Forward Validation Run (Research Isolated)."""
    __tablename__ = "m20_backtest_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    backtest_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"WFBT_{uuid.uuid4().hex[:10].upper()}"
    )
    model_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model_version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    window_mode: Mapped[str] = mapped_column(String(16), nullable=False)  # ROLLING, EXPANDING
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    train_window_size: Mapped[int] = mapped_column(Integer, nullable=False)
    test_window_size: Mapped[int] = mapped_column(Integer, nullable=False)
    embargo_periods: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    is_research_isolated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    windows_summary: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    evaluation_metrics: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
