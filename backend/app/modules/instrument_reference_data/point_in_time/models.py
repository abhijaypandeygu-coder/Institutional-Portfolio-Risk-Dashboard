"""SQLAlchemy 2.x Models for M05 Bitemporal Point-in-Time Data."""
import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Index,
    Integer,
    JSON,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class FinancialStatementPit(Base):
    """
    Bitemporal financial statement / fundamentals record.
    Never silently overwrites prior knowledge; preserves restatement & revision lineage.
    """
    __tablename__ = "m05_financial_statements_pit"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    record_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"FSPIT_{uuid.uuid4().hex[:12].upper()}"
    )
    instrument_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    fiscal_period: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # e.g. 2025-Q4, 2025-FY
    statement_type: Mapped[str] = mapped_column(String(32), default="INCOME_STATEMENT", nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)
    metrics_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    revision_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_restatement: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source_provider: Mapped[str] = mapped_column(String(64), default="SEC_EDGAR", nullable=False)

    valid_from: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    valid_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    source_publication_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source_ingestion_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    knowledge_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)
    knowledge_to: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, index=True)

    __table_args__ = (
        Index("ix_fs_pit_lookup", "instrument_id", "fiscal_period", "knowledge_from", "knowledge_to"),
    )


class ClassificationPit(Base):
    """Bitemporal security and factor classification history."""
    __tablename__ = "m05_classifications_pit"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    instrument_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    classification_scheme: Mapped[str] = mapped_column(String(32), default="GICS", nullable=False)
    sector: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    industry: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    style_factor: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    country_of_risk: Mapped[Optional[str]] = mapped_column(String(3), nullable=True)

    valid_from: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    valid_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    knowledge_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    knowledge_to: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
