"""SQLAlchemy 2.x Models for M10 Performance Attribution Runs."""
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict

from sqlalchemy import DateTime, Integer, JSON, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AttributionRunRecord(Base):
    """Persisted single-period or Carino-linked Brinson attribution run."""
    __tablename__ = "m10_attribution_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    attribution_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"ATTR_{uuid.uuid4().hex[:10].upper()}"
    )
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    benchmark_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    methodology: Mapped[str] = mapped_column(String(32), nullable=False)
    linking_methodology: Mapped[str] = mapped_column(String(32), default="SINGLE_PERIOD", nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)

    active_return: Mapped[Decimal] = mapped_column(Numeric(16, 8), nullable=False)
    allocation_effect: Mapped[Decimal] = mapped_column(Numeric(16, 8), nullable=False)
    selection_effect: Mapped[Decimal] = mapped_column(Numeric(16, 8), nullable=False)
    interaction_effect: Mapped[Decimal] = mapped_column(Numeric(16, 8), nullable=False)
    attribution_residual: Mapped[Decimal] = mapped_column(Numeric(16, 8), nullable=False)

    details_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
