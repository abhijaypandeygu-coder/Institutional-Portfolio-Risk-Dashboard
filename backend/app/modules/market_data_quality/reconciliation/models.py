"""SQLAlchemy 2.x Models for M03.05-M03.08 Reconciliation Engine."""
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List

from sqlalchemy import Date, DateTime, Integer, JSON, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ReconciliationRunRecord(Base):
    """Persisted reconciliation run across Positions, Cash, Trades, Prices/Rates, NAV, or CA."""
    __tablename__ = "m03_reconciliation_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"REC_{uuid.uuid4().hex[:10].upper()}"
    )
    reconciliation_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # POSITION, CASH, TRADE, PRICE, NAV, CORPORATE_ACTION
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    external_source: Mapped[str] = mapped_column(String(64), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    overall_status: Mapped[str] = mapped_column(String(32), nullable=False)  # MATCHED, BREAKS_DETECTED
    total_items: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    matched_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    break_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    breaks_detail: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    summary_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
