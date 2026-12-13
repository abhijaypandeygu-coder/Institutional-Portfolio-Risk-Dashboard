"""SQLAlchemy 2.x Models for Benchmarks & Index Histories (Survivorship-Bias-Free)."""
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class IndexReturnType(str, Enum):
    PRICE_RETURN = "PRICE_RETURN"
    TOTAL_RETURN = "TOTAL_RETURN"
    GROSS_TOTAL_RETURN = "GROSS_TOTAL_RETURN"
    NET_TOTAL_RETURN = "NET_TOTAL_RETURN"


class BenchmarkMaster(Base):
    """Index definition and methodology metadata."""
    __tablename__ = "m04_benchmark_masters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    benchmark_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"BMK_{uuid.uuid4().hex[:10].upper()}"
    )
    index_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    index_name: Mapped[str] = mapped_column(String(256), nullable=False)
    index_provider: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    classification: Mapped[str] = mapped_column(String(64), default="EQUITY_BROAD", nullable=False)
    geography: Mapped[str] = mapped_column(String(32), default="GLOBAL", nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    weighting_methodology: Mapped[str] = mapped_column(String(64), default="FLOAT_MARKET_CAP", nullable=False)
    rebalancing_frequency: Mapped[str] = mapped_column(String(32), default="QUARTERLY", nullable=False)
    methodology_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class BenchmarkLevel(Base):
    """Historical index levels (Price Return, Total Return, Gross/Net TR)."""
    __tablename__ = "m04_benchmark_levels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    benchmark_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m04_benchmark_masters.benchmark_id", ondelete="CASCADE"), nullable=False, index=True
    )
    return_type: Mapped[str] = mapped_column(String(32), default=IndexReturnType.TOTAL_RETURN.value, nullable=False)
    observation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    level_value: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    quality_status: Mapped[str] = mapped_column(String(32), default="VERIFIED", nullable=False)
    source_provider: Mapped[str] = mapped_column(String(64), default="INDEX_VENDOR", nullable=False)
    knowledge_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        Index("ix_bmk_level_lookup", "benchmark_id", "return_type", "observation_date"),
    )


class BenchmarkReturn(Base):
    """Index return series."""
    __tablename__ = "m04_benchmark_returns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    benchmark_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m04_benchmark_masters.benchmark_id", ondelete="CASCADE"), nullable=False, index=True
    )
    return_type: Mapped[str] = mapped_column(String(32), default=IndexReturnType.TOTAL_RETURN.value, nullable=False)
    observation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    period_type: Mapped[str] = mapped_column(String(16), default="DAILY", nullable=False)
    return_value: Mapped[Decimal] = mapped_column(Numeric(18, 10), nullable=False)
    knowledge_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class BenchmarkConstituent(Base):
    """Bitemporal point-in-time constituent membership and weight (survivorship-bias-free)."""
    __tablename__ = "m04_benchmark_constituents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    benchmark_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m04_benchmark_masters.benchmark_id", ondelete="CASCADE"), nullable=False, index=True
    )
    instrument_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    weight_pct: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)
    shares_in_index: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)
    valid_from: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    valid_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    knowledge_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    knowledge_to: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_delisted_at_exit: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    __table_args__ = (
        Index("ix_bmk_const_pit", "benchmark_id", "valid_from", "valid_to"),
    )


class BenchmarkRebalancing(Base):
    """Benchmark reconstitution and rebalancing history & snapshots."""
    __tablename__ = "m04_benchmark_rebalancings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rebalance_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"REB_{uuid.uuid4().hex[:10].upper()}"
    )
    benchmark_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m04_benchmark_masters.benchmark_id", ondelete="CASCADE"), nullable=False, index=True
    )
    effective_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    rebalance_type: Mapped[str] = mapped_column(String(32), default="SCHEDULED_REBALANCE", nullable=False)
    additions_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    deletions_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    turnover_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    snapshot_summary: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    knowledge_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
