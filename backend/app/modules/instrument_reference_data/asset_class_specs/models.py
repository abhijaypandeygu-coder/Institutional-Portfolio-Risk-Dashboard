"""SQLAlchemy 2.x Models for M04 Multi-Asset Security Master Extensions."""
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class IssuerType(str, Enum):
    CORPORATE = "CORPORATE"
    SOVEREIGN = "SOVEREIGN"
    MUNICIPAL = "MUNICIPAL"
    SUPRANATIONAL = "SUPRANATIONAL"
    FUND_SPONSOR = "FUND_SPONSOR"
    SPV = "SPV"


class BondType(str, Enum):
    GOVERNMENT = "GOVERNMENT"
    CORPORATE = "CORPORATE"
    TREASURY_BILL = "TREASURY_BILL"
    TREASURY_NOTE = "TREASURY_NOTE"
    SOVEREIGN = "SOVEREIGN"
    MUNICIPAL = "MUNICIPAL"
    FLOATING_RATE = "FLOATING_RATE"
    ZERO_COUPON = "ZERO_COUPON"


class DerivativeType(str, Enum):
    OPTION = "OPTION"
    FUTURE = "FUTURE"
    SWAP = "SWAP"
    FORWARD = "FORWARD"


class FundType(str, Enum):
    ETF = "ETF"
    MUTUAL_FUND = "MUTUAL_FUND"
    INDEX_FUND = "INDEX_FUND"
    MONEY_MARKET = "MONEY_MARKET"
    HEDGE_FUND = "HEDGE_FUND"


class Issuer(Base):
    """Canonical Issuer Entity (distinct from Instrument and Listing)."""
    __tablename__ = "m04_issuers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    issuer_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"ISS_{uuid.uuid4().hex[:12].upper()}"
    )
    legal_name: Mapped[str] = mapped_column(String(256), nullable=False, index=True)
    short_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    lei: Mapped[Optional[str]] = mapped_column(String(20), unique=True, nullable=True, index=True)
    issuer_type: Mapped[str] = mapped_column(String(32), default=IssuerType.CORPORATE.value, nullable=False)
    domicile_country: Mapped[Optional[str]] = mapped_column(String(3), nullable=True)
    parent_issuer_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    sector: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    valid_to: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    knowledge_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    knowledge_to: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class EquitySpec(Base):
    """Equity-specific reference attributes (common, preferred, ADR/GDR, delisted)."""
    __tablename__ = "m04_equity_specs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instrument_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m04_instruments.instrument_id", ondelete="CASCADE"), unique=True, nullable=False
    )
    issuer_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    equity_subtype: Mapped[str] = mapped_column(String(32), default="COMMON_STOCK", nullable=False)  # COMMON_STOCK, PREFERRED_STOCK, ADR, GDR
    share_class: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    is_depositary_receipt: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    depositary_bank: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    dr_ratio: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 6), nullable=True)
    underlying_instrument_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    is_delisted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    delisted_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    delisting_reason: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    shares_outstanding: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class FixedIncomeSpec(Base):
    """Fixed-income instrument specifications (Govt, Corp, T-Bills, Sovereign, Muni, FRN, Zero)."""
    __tablename__ = "m04_fixed_income_specs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instrument_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m04_instruments.instrument_id", ondelete="CASCADE"), unique=True, nullable=False
    )
    issuer_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    bond_type: Mapped[str] = mapped_column(String(32), default=BondType.CORPORATE.value, nullable=False, index=True)
    coupon_rate: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 6), nullable=True)  # e.g. 0.052500 for 5.25%
    coupon_frequency: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 0=zero, 1=annual, 2=semi, 4=quarterly, 12=monthly
    is_floating_rate: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    floating_reference_rate: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    floating_spread_bps: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 4), nullable=True)
    day_count_convention: Mapped[str] = mapped_column(String(32), default="ACT/ACT", nullable=False)
    issue_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    maturity_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    face_value: Mapped[Decimal] = mapped_column(Numeric(20, 4), default=Decimal("1000.0000"), nullable=False)
    par_currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    is_callable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_putable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    seniority: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    accrued_interest_ref: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 6), nullable=True)
    modified_duration_ref: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 6), nullable=True)
    convexity_ref: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 6), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class CouponSchedule(Base):
    """Fixed-income coupon payment schedule."""
    __tablename__ = "m04_coupon_schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instrument_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m04_instruments.instrument_id", ondelete="CASCADE"), nullable=False, index=True
    )
    payment_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    accrual_start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    accrual_end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    coupon_rate: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 6), nullable=True)
    coupon_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 6), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)


class CreditRatingHistory(Base):
    """Bitemporal credit rating history for issuers or fixed-income instruments."""
    __tablename__ = "m04_credit_ratings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instrument_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    issuer_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    agency: Mapped[str] = mapped_column(String(32), nullable=False)  # SP, MOODYS, FITCH, CRISIL, ICRA
    rating_symbol: Mapped[str] = mapped_column(String(16), nullable=False)
    outlook: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    valid_to: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    knowledge_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    knowledge_to: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class DerivativeSpec(Base):
    """
    Derivative contract metadata (Options, Futures, Swaps, Forwards).
    Preserves contract specs and underlying relationships; does NOT perform M09/M14 pricing or Greeks.
    """
    __tablename__ = "m04_derivative_specs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instrument_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m04_instruments.instrument_id", ondelete="CASCADE"), unique=True, nullable=False
    )
    derivative_type: Mapped[str] = mapped_column(String(32), default=DerivativeType.OPTION.value, nullable=False, index=True)
    underlying_asset_class: Mapped[str] = mapped_column(String(32), default="EQUITY", nullable=False)  # EQUITY, INDEX, INTEREST_RATE, CURRENCY
    underlying_instrument_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    contract_multiplier: Mapped[Decimal] = mapped_column(Numeric(18, 6), default=Decimal("1"), nullable=False)
    tick_size: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 8), nullable=True)
    strike_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    option_type: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)  # CALL, PUT
    exercise_style: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)  # AMERICAN, EUROPEAN, BERMUDAN
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    settlement_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    settlement_type: Mapped[str] = mapped_column(String(16), default="CASH", nullable=False)  # CASH, PHYSICAL
    implied_volatility_obs: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 6), nullable=True)
    iv_observation_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class FundSpec(Base):
    """ETFs, Mutual Funds, Index Funds, Money-Market Funds, and Hedge Funds metadata."""
    __tablename__ = "m04_fund_specs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instrument_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m04_instruments.instrument_id", ondelete="CASCADE"), unique=True, nullable=False
    )
    fund_type: Mapped[str] = mapped_column(String(32), default=FundType.ETF.value, nullable=False, index=True)
    domicile: Mapped[Optional[str]] = mapped_column(String(3), nullable=True)
    fund_classification: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    benchmark_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    management_fee_bps: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    expense_ratio_bps: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    distribution_policy: Mapped[str] = mapped_column(String(32), default="DISTRIBUTING", nullable=False)
    inception_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class FundNavObservation(Base):
    """Historical and current Fund NAV observations."""
    __tablename__ = "m04_fund_nav_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fund_instrument_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    observation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    nav_per_share: Mapped[Decimal] = mapped_column(Numeric(20, 6), nullable=False)
    total_net_assets: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    net_flow_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)
    distribution_per_share: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 6), nullable=True)
    source_provider: Mapped[str] = mapped_column(String(64), default="MANUAL", nullable=False)
    knowledge_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class FundHolding(Base):
    """Point-in-time Fund holdings / constituents."""
    __tablename__ = "m04_fund_holdings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    fund_instrument_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    constituent_instrument_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    weight_pct: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)
    quantity: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 6), nullable=True)
    market_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)
    currency: Mapped[Optional[str]] = mapped_column(String(3), nullable=True)
    valid_from: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    valid_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    knowledge_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        Index("ix_fund_holding_pit", "fund_instrument_id", "valid_from", "valid_to"),
    )
