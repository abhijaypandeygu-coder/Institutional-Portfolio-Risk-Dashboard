"""SQLAlchemy 2.x Models for the Unified Data Coverage Registry (M01-M03)."""
import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Optional, List, Dict, Any

from sqlalchemy import (
    String,
    Integer,
    Boolean,
    DateTime,
    ForeignKey,
    JSON,
    Index,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class CoverageStatus(str, Enum):
    SUPPORTED = "SUPPORTED"
    PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
    NOT_SUPPORTED = "NOT_SUPPORTED"
    NOT_AVAILABLE = "NOT_AVAILABLE"
    STALE = "STALE"
    DELAYED = "DELAYED"
    RESTRICTED = "RESTRICTED"
    INVALID = "INVALID"


class LicenseStatus(str, Enum):
    LICENSED = "LICENSED"
    TRIAL = "TRIAL"
    PUBLIC_DOMAIN = "PUBLIC_DOMAIN"
    RESTRICTED = "RESTRICTED"
    UNLICENSED = "UNLICENSED"
    EXPIRED = "EXPIRED"


class UpdateFrequency(str, Enum):
    REALTIME = "REALTIME"
    INTRADAY = "INTRADAY"
    DAILY = "DAILY"
    WEEKLY = "WEEKLY"
    MONTHLY = "MONTHLY"
    QUARTERLY = "QUARTERLY"
    ANNUAL = "ANNUAL"
    IRREGULAR = "IRREGULAR"
    EVENT_DRIVEN = "EVENT_DRIVEN"


class CoverageQualityStatus(str, Enum):
    VERIFIED = "VERIFIED"
    DEGRADED = "DEGRADED"
    STALE = "STALE"
    INVALID = "INVALID"
    UNKNOWN = "UNKNOWN"


class DataCoverageEntry(Base):
    """
    Centralized Data Coverage Matrix entry:
    Asset Class x Geography x Instrument x Dataset x Provider x Historical Period
    x Update Frequency x Quality Status x License Status.
    """
    __tablename__ = "m01_data_coverage_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    coverage_id: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
        default=lambda: f"COV_{uuid.uuid4().hex[:12].upper()}",
    )
    asset_class: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    geography: Mapped[str] = mapped_column(String(32), nullable=False, index=True)  # IN, US, GB, EU, APAC, GLOBAL
    market_venue: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    instrument_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    currency: Mapped[Optional[str]] = mapped_column(String(3), nullable=True)

    dataset_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    provider_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    feed_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("feed_registry.id", ondelete="SET NULL"), nullable=True
    )

    coverage_status: Mapped[str] = mapped_column(
        String(32), default=CoverageStatus.SUPPORTED.value, nullable=False, index=True
    )
    quality_status: Mapped[str] = mapped_column(
        String(32), default=CoverageQualityStatus.VERIFIED.value, nullable=False, index=True
    )
    license_status: Mapped[str] = mapped_column(
        String(32), default=LicenseStatus.LICENSED.value, nullable=False, index=True
    )
    entitlement_scope: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    update_frequency: Mapped[str] = mapped_column(
        String(32), default=UpdateFrequency.DAILY.value, nullable=False
    )
    delay_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    staleness_threshold_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    earliest_observation: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    latest_observation: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    historical_coverage_available: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    current_coverage_available: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    supported_fields: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    unsupported_fields: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    authoritative_fields: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    is_authoritative_provider: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    notes: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    metadata_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    last_checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    __table_args__ = (
        Index("ix_cov_matrix_lookup", "asset_class", "geography", "dataset_name", "provider_code"),
    )


class DataCoverageFieldRule(Base):
    """
    Defines authoritative provider precedence for specific fields within a
    (asset_class, geography, dataset_name, field_name) tuple.
    """
    __tablename__ = "m01_data_coverage_field_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_id: Mapped[str] = mapped_column(
        String(64),
        unique=True,
        nullable=False,
        default=lambda: f"COVRULE_{uuid.uuid4().hex[:10].upper()}",
    )
    asset_class: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    geography: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    dataset_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    field_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    authoritative_provider: Mapped[str] = mapped_column(String(64), nullable=False)
    fallback_providers: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    require_licensed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "asset_class", "geography", "dataset_name", "field_name",
            name="uq_cov_field_rule",
        ),
    )
