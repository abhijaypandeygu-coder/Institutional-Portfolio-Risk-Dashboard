"""SQLAlchemy 2.x Models for M14 Derivatives, Greeks & Margin Risk."""
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Optional

from sqlalchemy import Boolean, DateTime, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MarginSource(str, Enum):
    BROKER_REPORTED = "BROKER_REPORTED"
    EXCHANGE_CLEARINGHOUSE = "EXCHANGE_CLEARINGHOUSE"
    INTERNAL_ESTIMATE = "INTERNAL_ESTIMATE"


class DerivativeSensitivityResult(Base):
    """Persisted derivative Greeks calculation with full contract & market provenance."""
    __tablename__ = "m14_derivative_sensitivities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    calc_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"GRK_{uuid.uuid4().hex[:10].upper()}"
    )
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    instrument_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    underlying_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    pricing_model: Mapped[str] = mapped_column(String(64), default="BLACK_SCHOLES_MERTON_V1", nullable=False)

    position_value: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    delta: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    gamma: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    vega: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    theta_daily: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    rho: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    vanna: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    volga: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class MarginRequirementRecord(Base):
    """
    Distinct Margin Risk record.
    Explicitly separates BROKER_REPORTED / EXCHANGE_CLEARINGHOUSE from INTERNAL_ESTIMATE.
    """
    __tablename__ = "m14_margin_requirements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    margin_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"MRG_{uuid.uuid4().hex[:10].upper()}"
    )
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    margin_source: Mapped[str] = mapped_column(String(32), nullable=False)  # BROKER_REPORTED, EXCHANGE_CLEARINGHOUSE, INTERNAL_ESTIMATE
    is_actual_external_margin: Mapped[bool] = mapped_column(Boolean, nullable=False)
    provider_or_exchange: Mapped[str] = mapped_column(String(64), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)

    initial_margin: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    maintenance_margin: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    variation_margin: Mapped[Decimal] = mapped_column(Numeric(24, 4), default=Decimal("0"), nullable=False)
    posted_collateral: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    margin_utilization_pct: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    available_margin: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    margin_deficit: Mapped[Decimal] = mapped_column(Numeric(24, 4), default=Decimal("0"), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
