"""SQLAlchemy 2.x Models for M07-M08 Portfolio Accounting Data Coverage."""
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, Optional

from sqlalchemy import Date, DateTime, Index, Integer, JSON, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AccountingDomain(str, Enum):
    HOLDING = "HOLDING"
    FLOW = "FLOW"
    FEE_EXPENSE = "FEE_EXPENSE"
    NAV = "NAV"
    CASH = "CASH"
    DISTRIBUTION = "DISTRIBUTION"


class RecordOrigin(str, Enum):
    EXTERNAL_BROKER_RECORD = "EXTERNAL_BROKER_RECORD"
    IMPORTED_ACCOUNTING_RECORD = "IMPORTED_ACCOUNTING_RECORD"
    INTERNAL_AUTHORITATIVE_LEDGER = "INTERNAL_AUTHORITATIVE_LEDGER"
    CALCULATED_SNAPSHOT = "CALCULATED_SNAPSHOT"
    RECONCILIATION_DIFFERENCE = "RECONCILIATION_DIFFERENCE"


class AccountingStagingRecord(Base):
    """
    Normalized external/imported accounting data staging record.
    Does NOT replace M08 authoritative ledger; preserves record origin and keeps
    missing numeric fields as NULL (never coerced to zero).
    """
    __tablename__ = "m08_accounting_staging_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    staging_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"STG_{uuid.uuid4().hex[:12].upper()}"
    )
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    account_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    domain: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    subtype: Mapped[str] = mapped_column(String(64), nullable=False)  # e.g. DEPOSIT, MANAGEMENT_FEE, SETTLED_CASH, DIVIDEND
    record_origin: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    source_provider: Mapped[str] = mapped_column(String(64), nullable=False)
    external_reference_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    instrument_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)

    # Nullable Decimal fields — missing values MUST remain None, never 0
    quantity: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 6), nullable=True)
    gross_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)
    net_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)
    cost_basis: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)
    market_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)
    tax_withheld: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)
    total_liabilities: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)

    validation_status: Mapped[str] = mapped_column(String(32), default="VALIDATED", nullable=False)
    reconciliation_status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False)
    payload_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        Index("ix_m08_stg_lookup", "portfolio_id", "domain", "effective_date"),
    )


class AccountingReconciliationDiff(Base):
    """Explicit reconciliation differences between external/imported and internal M08 ledger."""
    __tablename__ = "m08_accounting_reconciliation_diffs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    diff_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"DIFF_{uuid.uuid4().hex[:10].upper()}"
    )
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    domain: Mapped[str] = mapped_column(String(32), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    external_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)
    internal_ledger_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)
    difference_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 4), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # MATCHED, DISCREPANCY, MISSING_INTERNAL, MISSING_EXTERNAL
    notes: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
