"""SQLAlchemy 2.x Models for M16 Credit & Counterparty Risk."""
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class CounterpartyType(str, Enum):
    BROKER = "BROKER"
    BANK = "BANK"
    CUSTODIAN = "CUSTODIAN"
    CLEARING_MEMBER = "CLEARING_MEMBER"
    DERIVATIVE_COUNTERPARTY = "DERIVATIVE_COUNTERPARTY"
    PRIME_BROKER = "PRIME_BROKER"
    OTHER_FINANCIAL = "OTHER_FINANCIAL"


class CounterpartyMaster(Base):
    """Counterparty Master Entity (Brokers, Banks, Custodians, Prime Brokers, Clearing)."""
    __tablename__ = "m16_counterparties"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    counterparty_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"CPTY_{uuid.uuid4().hex[:10].upper()}"
    )
    legal_name: Mapped[str] = mapped_column(String(256), nullable=False)
    counterparty_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    lei: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    credit_rating: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    rating_agency: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    exposure_limit: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class NettingSet(Base):
    """
    Legal Netting Set. Netting is permitted ONLY when `is_legally_enforceable=True`
    and `agreement_scope` is documented.
    """
    __tablename__ = "m16_netting_sets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    netting_set_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"NSET_{uuid.uuid4().hex[:10].upper()}"
    )
    counterparty_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m16_counterparties.counterparty_id", ondelete="CASCADE"), nullable=False, index=True
    )
    agreement_type: Mapped[str] = mapped_column(String(64), nullable=False)
    is_legally_enforceable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    agreement_scope: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class CollateralRecord(Base):
    """Collateral held/posted against a counterparty or netting set."""
    __tablename__ = "m16_collateral_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    collateral_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"COL_{uuid.uuid4().hex[:10].upper()}"
    )
    counterparty_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    netting_set_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    collateral_type: Mapped[str] = mapped_column(String(32), default="CASH", nullable=False)
    direction: Mapped[str] = mapped_column(String(16), default="HELD", nullable=False)  # HELD, POSTED
    gross_value: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    haircut_pct: Mapped[Decimal] = mapped_column(Numeric(8, 4), default=Decimal("0"), nullable=False)
    effective_value: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class CounterpartyExposureResult(Base):
    """Counterparty exposure (Gross, Netted, Collateralized, EE, PFE, CVA inputs)."""
    __tablename__ = "m16_counterparty_exposures"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exposure_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"CEXP_{uuid.uuid4().hex[:10].upper()}"
    )
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    counterparty_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    netting_set_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    netting_applied: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)

    gross_positive_exposure: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    netted_exposure: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    collateral_effective_value: Mapped[Decimal] = mapped_column(Numeric(24, 4), default=Decimal("0"), nullable=False)
    net_collateralized_exposure: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    expected_exposure: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)
    potential_future_exposure: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)
    cva_estimate: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)

    limit_breached: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_internal_estimate: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class CreditRiskResult(Base):
    """Simplified Expected Credit Loss (ECL = PD * LGD * EAD) with explicit conventions."""
    __tablename__ = "m16_credit_risk_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    credit_calc_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"CRED_{uuid.uuid4().hex[:10].upper()}"
    )
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    instrument_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    issuer_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)

    pd: Mapped[Decimal] = mapped_column(Numeric(10, 8), nullable=False)
    lgd: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)
    ead: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    discount_factor: Mapped[Decimal] = mapped_column(Numeric(10, 8), default=Decimal("1"), nullable=False)
    expected_credit_loss: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)

    horizon_years: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("1.0"), nullable=False)
    pd_convention: Mapped[str] = mapped_column(String(32), default="POINT_IN_TIME", nullable=False)
    measure_type: Mapped[str] = mapped_column(String(32), default="SIMPLIFIED_12M_ECL", nullable=False)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
