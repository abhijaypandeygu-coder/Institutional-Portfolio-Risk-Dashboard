"""SQLAlchemy 2.x Models for Private Assets & Alternative Investments."""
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
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class PrivateAssetCategory(str, Enum):
    PRIVATE_EQUITY = "PRIVATE_EQUITY"
    VENTURE_CAPITAL = "VENTURE_CAPITAL"
    REAL_ESTATE = "REAL_ESTATE"
    INFRASTRUCTURE = "INFRASTRUCTURE"
    RENEWABLE_ENERGY = "RENEWABLE_ENERGY"
    HEDGE_FUND = "HEDGE_FUND"
    COMMODITY = "COMMODITY"
    PRIVATE_CREDIT = "PRIVATE_CREDIT"
    OTHER_ALTERNATIVE = "OTHER_ALTERNATIVE"


class ValuationClassification(str, Enum):
    REPORTED = "REPORTED"
    ESTIMATED = "ESTIMATED"


class PrivateCashFlowType(str, Enum):
    COMMITMENT = "COMMITMENT"
    CAPITAL_CALL = "CAPITAL_CALL"
    CONTRIBUTION = "CONTRIBUTION"
    DISTRIBUTION = "DISTRIBUTION"
    FUNDING_ROUND = "FUNDING_ROUND"
    EXIT_EVENT = "EXIT_EVENT"


class PrivateAssetMaster(Base):
    """Master record for Private Equity, VC, Real Assets, and Alternative Investments."""
    __tablename__ = "m07_private_assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    asset_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"PRIV_{uuid.uuid4().hex[:10].upper()}"
    )
    instrument_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    asset_name: Mapped[str] = mapped_column(String(256), nullable=False)
    legal_entity: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    asset_category: Mapped[str] = mapped_column(
        String(32), default=PrivateAssetCategory.PRIVATE_EQUITY.value, nullable=False, index=True
    )
    fund_manager: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    vintage_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    committed_capital: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)
    update_frequency: Mapped[str] = mapped_column(String(32), default="QUARTERLY", nullable=False)
    staleness_threshold_days: Mapped[int] = mapped_column(Integer, default=120, nullable=False)
    is_illiquid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class PrivateAssetValuation(Base):
    """
    Infrequent/irregular private asset valuation snapshots.
    Distinguishes REPORTED vs ESTIMATED and never treats unavailable prices as zero.
    """
    __tablename__ = "m07_private_asset_valuations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    asset_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m07_private_assets.asset_id", ondelete="CASCADE"), nullable=False, index=True
    )
    valuation_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    reported_nav: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)
    estimated_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)
    valuation_classification: Mapped[str] = mapped_column(
        String(16), default=ValuationClassification.REPORTED.value, nullable=False
    )
    valuation_source: Mapped[str] = mapped_column(String(128), nullable=False)
    valuation_methodology: Mapped[str] = mapped_column(String(128), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    knowledge_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class PrivateAssetCashFlow(Base):
    """Capital calls, commitments, contributions, distributions, funding rounds & exits."""
    __tablename__ = "m07_private_asset_cashflows"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    asset_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m07_private_assets.asset_id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    knowledge_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
