"""M08 Authoritative Accounting Ledger SQLAlchemy 2.x Models (NUMERIC/Decimal, UTC-aware)."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AccountingPosition(Base):
    """M08.01 Trade-date & Settlement-date Position Registry."""
    __tablename__ = "m08_authoritative_positions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    position_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"POS_{uuid.uuid4().hex[:8].upper()}"
    )
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    account_id: Mapped[str] = mapped_column(String(64), nullable=False, default="ACC_MAIN")
    instrument_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    instrument_type: Mapped[str] = mapped_column(String(32), nullable=False, default="EQUITY")
    local_currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    reporting_currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    trade_date_qty: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False, default=Decimal("0"))
    settled_qty: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False, default=Decimal("0"))
    unsettled_buy_qty: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False, default=Decimal("0"))
    unsettled_sell_qty: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False, default=Decimal("0"))
    reserved_qty: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False, default=Decimal("0"))
    average_cost: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False, default=Decimal("0"))
    carrying_value: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False, default=Decimal("0"))
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="OPEN")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AccountingTrade(Base):
    """M08.03 Immutable Trade Capture & Correction/Reversal Registry."""
    __tablename__ = "m08_authoritative_trades"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trade_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"TRD_{uuid.uuid4().hex[:8].upper()}"
    )
    external_trade_id: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    account_id: Mapped[str] = mapped_column(String(64), nullable=False, default="ACC_MAIN")
    instrument_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    transaction_type: Mapped[str] = mapped_column(String(32), nullable=False)  # BUY, SELL, SHORT, COVER, REVERSAL
    quantity: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    execution_price: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    gross_consideration: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    commission_and_fees: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False, default=Decimal("0"))
    net_consideration: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    trade_currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    trade_date: Mapped[date] = mapped_column(Date, nullable=False)
    settlement_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="EXECUTED_UNSETTLED")
    original_trade_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    correction_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class SettlementRecord(Base):
    """M08.04 Settlement Lifecycle Record."""
    __tablename__ = "m08_settlement_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    settlement_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"STL_{uuid.uuid4().hex[:8].upper()}"
    )
    trade_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    expected_qty: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    settled_qty: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False, default=Decimal("0"))
    expected_cash: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    settled_cash: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False, default=Decimal("0"))
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PENDING")  # PENDING, PARTIALLY_SETTLED, SETTLED, FAILED
    settled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class AccountingLot(Base):
    """M08.11 Tax/Accounting Lot for FIFO Realized P&L."""
    __tablename__ = "m08_accounting_lots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    lot_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"LOT_{uuid.uuid4().hex[:8].upper()}"
    )
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    instrument_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    acquisition_trade_id: Mapped[str] = mapped_column(String(64), nullable=False)
    open_qty: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    remaining_qty: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    unit_cost: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class RealizedPnlRecord(Base):
    """M08.11 Realized P&L Record."""
    __tablename__ = "m08_realized_pnl_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pnl_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"PNL_{uuid.uuid4().hex[:8].upper()}"
    )
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    instrument_id: Mapped[str] = mapped_column(String(64), nullable=False)
    disposal_trade_id: Mapped[str] = mapped_column(String(64), nullable=False)
    lot_id: Mapped[str] = mapped_column(String(64), nullable=False)
    closed_qty: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    cost_basis: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    proceeds: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    fees: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False, default=Decimal("0"))
    realized_pnl: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    cost_basis_method: Mapped[str] = mapped_column(String(32), nullable=False, default="FIFO")
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    posted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class CashAccountBalance(Base):
    """M08.06 Multi-Currency Segregated Cash Balance (Settled vs Unsettled vs Restricted)."""
    __tablename__ = "m08_cash_balances"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    cash_account_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"CSH_{uuid.uuid4().hex[:8].upper()}"
    )
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    cash_category: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # AVAILABLE, UNSETTLED, RESTRICTED, RESERVED, COLLATERAL
    balance: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False, default=Decimal("0"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class LedgerPostingEntry(Base):
    """M08.05 Immutable Accounting Ledger Posting with Idempotency Key."""
    __tablename__ = "m08_ledger_postings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entry_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"LDG_{uuid.uuid4().hex[:8].upper()}"
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    debit_credit: Mapped[str] = mapped_column(String(16), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    source_ref: Mapped[str] = mapped_column(String(64), nullable=False)
    reversal_of_entry_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    posted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class NavSnapshotRecord(Base):
    """M08.09 Auditable NAV & Fee Snapshot."""
    __tablename__ = "m08_nav_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    nav_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"NAV_{uuid.uuid4().hex[:8].upper()}"
    )
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    valuation_date: Mapped[date] = mapped_column(Date, nullable=False)
    reporting_currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    total_assets: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    total_liabilities: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    accrued_fees: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False, default=Decimal("0"))
    nav: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    units_outstanding: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 6), nullable=True)
    nav_per_unit: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 6), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="CALCULATED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class CollateralAndFundingRecord(Base):
    """M08.12 Collateral & Funding Encumbrance Ledger."""
    __tablename__ = "m08_collateral_funding"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    record_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"COL_{uuid.uuid4().hex[:8].upper()}"
    )
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    record_kind: Mapped[str] = mapped_column(String(32), nullable=False)  # COLLATERAL_POSTED, COLLATERAL_RECEIVED, FUNDING
    counterparty: Mapped[str] = mapped_column(String(128), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    market_value: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    haircut_pct: Mapped[Decimal] = mapped_column(Numeric(8, 4), nullable=False, default=Decimal("0"))
    adjusted_value: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    encumbered: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class DerivativeContractLedger(Base):
    """M08.13-M08.14 Derivative & OTC Contract Ledger (separates Notional from Market Value)."""
    __tablename__ = "m08_derivative_contracts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    contract_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"DRV_{uuid.uuid4().hex[:8].upper()}"
    )
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    instrument_type: Mapped[str] = mapped_column(String(32), nullable=False)  # OPTION, FUTURE, FX_FORWARD, IRS_SWAP
    underlying_id: Mapped[str] = mapped_column(String(64), nullable=False)
    counterparty: Mapped[str] = mapped_column(String(128), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    notional_amount: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    market_value: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    multiplier: Mapped[Decimal] = mapped_column(Numeric(16, 4), nullable=False, default=Decimal("1"))
    expiry_date: Mapped[date] = mapped_column(Date, nullable=False)
    confirmation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="CONFIRMED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
