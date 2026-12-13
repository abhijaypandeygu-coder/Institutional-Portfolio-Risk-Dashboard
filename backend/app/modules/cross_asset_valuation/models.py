"""SQLAlchemy 2.x Models for M09 Cross-Asset Pricing, Valuation & Fair Value Hierarchy."""
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, Date, DateTime, Integer, JSON, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ValuationStatus(str, Enum):
    CALCULATED = "CALCULATED"
    MARKET_OBSERVED = "MARKET_OBSERVED"
    MODEL_DERIVED = "MODEL_DERIVED"
    REPORTED_NAV = "REPORTED_NAV"
    ESTIMATED = "ESTIMATED"
    PENDING_VALIDATION = "PENDING_VALIDATION"
    STALE = "STALE"
    EXCEPTION = "EXCEPTION"
    UNAVAILABLE = "UNAVAILABLE"
    UNSUPPORTED = "UNSUPPORTED"


class FairValueLevel(str, Enum):
    LEVEL_1 = "LEVEL_1"
    LEVEL_2 = "LEVEL_2"
    LEVEL_3 = "LEVEL_3"


class ValuationModelRegistry(Base):
    """Formal registry and governance metadata for M09 pricing models."""
    __tablename__ = "m09_valuation_models"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"VMOD_{uuid.uuid4().hex[:8].upper()}"
    )
    model_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(256), nullable=False)
    supported_asset_classes: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    mathematical_formula: Mapped[str] = mapped_column(Text, nullable=False)
    required_inputs: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    limitations: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    model_version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    approval_status: Mapped[str] = mapped_column(String(32), default="APPROVED", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ValuationResultRecord(Base):
    """Immutable versioned cross-asset valuation result with full provenance."""
    __tablename__ = "m09_valuation_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    valuation_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"VALR_{uuid.uuid4().hex[:12].upper()}"
    )
    portfolio_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    instrument_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    asset_class: Mapped[str] = mapped_column(String(32), nullable=False)
    model_code: Mapped[str] = mapped_column(String(64), nullable=False)
    model_version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    valuation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    local_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    local_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 6), nullable=True)
    base_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    fx_rate_used: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 10), nullable=True)
    base_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 6), nullable=True)

    valuation_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    price_source: Mapped[str] = mapped_column(String(64), nullable=False)
    inputs_snapshot: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    outputs_detail: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class FairValueAssessment(Base):
    """Fair-Value Hierarchy (Level 1 / 2 / 3) classification based on input observability."""
    __tablename__ = "m09_fair_value_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assessment_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"FV_{uuid.uuid4().hex[:10].upper()}"
    )
    instrument_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    valuation_date: Mapped[date] = mapped_column(Date, nullable=False)
    fair_value_level: Mapped[str] = mapped_column(String(16), nullable=False)  # LEVEL_1, LEVEL_2, LEVEL_3
    accounting_policy: Mapped[str] = mapped_column(String(32), default="IFRS_13", nullable=False)
    observable_inputs: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    unobservable_inputs: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    approval_status: Mapped[str] = mapped_column(String(32), default="APPROVED", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class IndependentPriceVerification(Base):
    """Independent Price Verification (IPV) comparing primary vs independent price."""
    __tablename__ = "m09_ipv_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ipv_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"IPV_{uuid.uuid4().hex[:10].upper()}"
    )
    instrument_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    valuation_date: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    primary_price: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    primary_source: Mapped[str] = mapped_column(String(64), nullable=False)
    independent_price: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    independent_source: Mapped[str] = mapped_column(String(64), nullable=False)
    abs_difference: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    rel_difference_pct: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)
    tolerance_pct: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # PASSED, EXCEPTION, OVERRIDE_APPROVED
    reviewer_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ValuationAdjustmentRecord(Base):
    """Controlled Valuation Adjustments (Liquidity, Bid/Ask, Credit, Model Uncertainty)."""
    __tablename__ = "m09_valuation_adjustments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    adjustment_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"VADJ_{uuid.uuid4().hex[:10].upper()}"
    )
    instrument_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    valuation_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    adjustment_type: Mapped[str] = mapped_column(String(32), nullable=False)  # LIQUIDITY, BID_ASK, CREDIT, MODEL_UNCERTAINTY
    amount: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    methodology: Mapped[str] = mapped_column(String(256), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    approval_status: Mapped[str] = mapped_column(String(32), default="APPROVED", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
