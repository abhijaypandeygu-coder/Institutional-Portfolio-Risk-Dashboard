"""SQLAlchemy 2.x Models for M03.04 Source-of-Truth & Conflict Management."""
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, Date, DateTime, Integer, JSON, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class SourceAuthorityRule(Base):
    """Field-level Source-of-Truth precedence and fallback policy."""
    __tablename__ = "m03_source_authority_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    authority_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"AUTH_{uuid.uuid4().hex[:10].upper()}"
    )
    dataset_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    field_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    asset_class: Mapped[str] = mapped_column(String(32), default="ALL", nullable=False)
    primary_provider: Mapped[str] = mapped_column(String(64), nullable=False)
    fallback_providers: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    allow_historical_fallback: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    conflict_tolerance_pct: Mapped[Decimal] = mapped_column(Numeric(10, 4), default=Decimal("0.5"), nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    approval_status: Mapped[str] = mapped_column(String(32), default="APPROVED", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class SourceConflictRecord(Base):
    """Audit record of conflicting observations across providers."""
    __tablename__ = "m03_source_conflicts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    conflict_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"CONF_{uuid.uuid4().hex[:10].upper()}"
    )
    dataset_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    field_name: Mapped[str] = mapped_column(String(64), nullable=False)
    instrument_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    selected_provider: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    observations_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    conflict_reason: Mapped[str] = mapped_column(Text, nullable=False)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
