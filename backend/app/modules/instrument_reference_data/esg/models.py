"""SQLAlchemy 2.x Models for ESG & Sustainability Reference Data."""
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import Date, DateTime, Index, Integer, JSON, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class EsgObservation(Base):
    """
    Optional, provider-attributed ESG & Sustainability observation.
    Scores from different providers carry explicit methodology metadata and are never
    treated as directly comparable without methodology normalization.
    """
    __tablename__ = "m04_esg_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    observation_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"ESG_{uuid.uuid4().hex[:12].upper()}"
    )
    instrument_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    issuer_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)

    provider_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    methodology_name: Mapped[str] = mapped_column(String(128), nullable=False)
    methodology_version: Mapped[str] = mapped_column(String(32), default="1.0", nullable=False)
    score_scale: Mapped[str] = mapped_column(String(32), default="0-100", nullable=False)

    observation_period: Mapped[str] = mapped_column(String(16), nullable=False)  # e.g. 2025, 2025-Q4
    publication_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    knowledge_from: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    knowledge_to: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Aggregate Scores
    esg_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    esg_rating: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    environmental_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    social_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    governance_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)

    # Environmental (E)
    scope_1_emissions_tco2e: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 4), nullable=True)
    scope_2_emissions_tco2e: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 4), nullable=True)
    scope_3_emissions_tco2e: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 4), nullable=True)
    carbon_intensity: Mapped[Optional[Decimal]] = mapped_column(Numeric(16, 4), nullable=True)
    energy_consumption_mwh: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 4), nullable=True)
    climate_exposure_indicators: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    # Social (S)
    workforce_diversity_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    human_rights_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    social_indicators: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    # Governance (G)
    board_independence_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    shareholder_rights_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 4), nullable=True)
    controversy_level: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    controversy_flags: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)

    coverage_status: Mapped[str] = mapped_column(String(32), default="AVAILABLE", nullable=False)
    confidence_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 4), nullable=True)

    __table_args__ = (
        Index("ix_esg_inst_prov_period", "instrument_id", "provider_code", "observation_period"),
    )
