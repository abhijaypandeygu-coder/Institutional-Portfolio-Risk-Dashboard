"""SQLAlchemy 2.x Models for M06 Market Reference Data (FX, Rates & Valuation Curves)."""
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional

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


class FxRateType(str, Enum):
    SPOT = "SPOT"
    FORWARD = "FORWARD"
    FIXING = "FIXING"
    REFERENCE = "REFERENCE"


class RateCategory(str, Enum):
    OVERNIGHT = "OVERNIGHT"
    TERM_REFERENCE = "TERM_REFERENCE"
    GOVT_BOND_YIELD = "GOVT_BOND_YIELD"
    SWAP_RATE = "SWAP_RATE"
    BENCHMARK_RATE = "BENCHMARK_RATE"


class CurveType(str, Enum):
    ZERO_COUPON = "ZERO_COUPON"
    DISCOUNT_FACTOR = "DISCOUNT_FACTOR"
    FORWARD = "FORWARD"
    YIELD = "YIELD"
    SWAP = "SWAP"


class CurrencyMaster(Base):
    """ISO 4217 Currency Reference Data."""
    __tablename__ = "m06_currencies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    currency_code: Mapped[str] = mapped_column(String(3), unique=True, nullable=False, index=True)
    currency_name: Mapped[str] = mapped_column(String(64), nullable=False)
    symbol: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    decimal_precision: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class CurrencyPair(Base):
    """Explicit FX Currency Pair and Quote Convention Definition."""
    __tablename__ = "m06_currency_pairs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pair_code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)  # e.g. USD/INR
    base_currency: Mapped[str] = mapped_column(String(3), nullable=False, index=True)
    quote_currency: Mapped[str] = mapped_column(String(3), nullable=False, index=True)
    quote_convention: Mapped[str] = mapped_column(String(32), default="DIRECT", nullable=False)
    pip_precision: Mapped[int] = mapped_column(Integer, default=4, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class FxRateObservation(Base):
    """Historical and Current FX Rate Observations with controlled Decimal precision."""
    __tablename__ = "m06_fx_rate_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pair_code: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    base_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    quote_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    rate_type: Mapped[str] = mapped_column(String(16), default=FxRateType.SPOT.value, nullable=False)
    tenor: Mapped[str] = mapped_column(String(16), default="SPOT", nullable=False)

    mid_rate: Mapped[Decimal] = mapped_column(Numeric(24, 10), nullable=False)
    bid_rate: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 10), nullable=True)
    ask_rate: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 10), nullable=True)

    source_provider: Mapped[str] = mapped_column(String(64), nullable=False)
    observation_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    knowledge_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    quality_status: Mapped[str] = mapped_column(String(32), default="VERIFIED", nullable=False)

    __table_args__ = (
        Index("ix_fx_pair_obs_time", "base_currency", "quote_currency", "rate_type", "observation_timestamp"),
    )


class InterestRateReference(Base):
    """Benchmark, Overnight, Term, Sovereign Yield & Swap Rate Reference Data."""
    __tablename__ = "m06_interest_rate_references"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rate_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    rate_category: Mapped[str] = mapped_column(String(32), default=RateCategory.TERM_REFERENCE.value, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, index=True)
    tenor: Mapped[str] = mapped_column(String(16), nullable=False)
    rate_value: Mapped[Decimal] = mapped_column(Numeric(16, 8), nullable=False)
    day_count_convention: Mapped[str] = mapped_column(String(32), default="ACT/360", nullable=False)
    compounding_convention: Mapped[str] = mapped_column(String(32), default="SIMPLE", nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    source_provider: Mapped[str] = mapped_column(String(64), default="FRED", nullable=False)
    knowledge_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ValuationCurve(Base):
    """Valuation Curve Definition & Version Metadata (Storage separated from M09 pricing)."""
    __tablename__ = "m06_valuation_curves"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    curve_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"CRV_{uuid.uuid4().hex[:10].upper()}"
    )
    curve_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    curve_type: Mapped[str] = mapped_column(String(32), default=CurveType.YIELD.value, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, index=True)
    source_provider: Mapped[str] = mapped_column(String(64), nullable=False)
    expected_tenors: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    methodology_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    current_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ValuationCurvePoint(Base):
    """Observed Curve Tenor Points with version history."""
    __tablename__ = "m06_valuation_curve_points"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    curve_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m06_valuation_curves.curve_id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    observation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    tenor_label: Mapped[str] = mapped_column(String(16), nullable=False)
    tenor_days: Mapped[int] = mapped_column(Integer, nullable=False)
    value: Mapped[Decimal] = mapped_column(Numeric(20, 10), nullable=False)
    knowledge_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
