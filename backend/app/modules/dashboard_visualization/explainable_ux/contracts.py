"""M25 Typed UX Data Contracts: Value States, Freshness, Timestamps, Explainability & Preferences."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field
from sqlalchemy import DateTime, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ValueState(str, Enum):
    OBSERVED = "OBSERVED"
    CALCULATED = "CALCULATED"
    ESTIMATED = "ESTIMATED"
    DELAYED = "DELAYED"
    STALE = "STALE"
    MISSING = "MISSING"
    UNAVAILABLE = "UNAVAILABLE"
    INVALID = "INVALID"
    PENDING = "PENDING"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    SUPPRESSED = "SUPPRESSED"


class FreshnessState(str, Enum):
    REAL_TIME = "REAL_TIME"
    FRESH = "FRESH"
    DELAYED = "DELAYED"
    STALE = "STALE"
    MISSING = "MISSING"
    UNAVAILABLE = "UNAVAILABLE"
    UNKNOWN = "UNKNOWN"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class ValidationBadgeState(str, Enum):
    VALIDATED = "VALIDATED"
    VALIDATED_WITH_WARNINGS = "VALIDATED_WITH_WARNINGS"
    NOT_VALIDATED = "NOT_VALIDATED"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    PENDING_VALIDATION = "PENDING_VALIDATION"
    EXPIRED_CERTIFICATION = "EXPIRED_CERTIFICATION"
    STALE_INPUT = "STALE_INPUT"
    UNAVAILABLE = "UNAVAILABLE"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class ExplainableMetricEnvelope(BaseModel):
    metric_id: str
    metric_name: str
    owning_module: str
    value: Optional[float] = None
    unit: str
    currency: Optional[str] = None
    sign_convention: str
    value_state: ValueState
    status_reason: Optional[str] = None
    freshness_state: FreshnessState
    exchange_timezone: str = "UTC"
    market_timestamp: Optional[datetime] = None
    ingestion_timestamp: Optional[datetime] = None
    valuation_timestamp: Optional[datetime] = None
    calculation_timestamp: Optional[datetime] = None
    model_id: str
    model_version: str
    methodology: str
    confidence_level: Optional[float] = None
    horizon_days: Optional[int] = None
    lookback_days: Optional[int] = None
    validation_status: ValidationBadgeState
    warning_count: int = 0
    is_additive_decomposition: bool = False
    definition: str
    limitations: List[str] = Field(default_factory=list)


class PortfolioDrilldownNode(BaseModel):
    level: str  # PORTFOLIO, ASSET_CLASS, SECURITY, POSITION, FACTOR
    node_id: str
    label: str
    parent_id: Optional[str] = None
    currency: str
    market_value: Optional[float] = None
    weight_pct: Optional[float] = None
    risk_contribution: Optional[float] = None
    value_state: ValueState
    validation_status: ValidationBadgeState
    is_additive: bool = False


class ScenarioComparisonRow(BaseModel):
    scenario_id: str
    scenario_name: str
    scenario_category: str
    valuation_timestamp: datetime
    model_version: str
    baseline_nav: float
    scenario_nav: Optional[float] = None
    pnl_delta: Optional[float] = None
    var_99_delta: Optional[float] = None
    comparable: bool = True
    comparability_warning: Optional[str] = None
    value_state: ValueState = ValueState.ESTIMATED


class DashboardUserPreference(Base):
    """M25.15 User Display Preferences (never alters authoritative calculation parameters)."""
    __tablename__ = "m25_user_preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    preferred_portfolio_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    preferred_currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    default_horizon_days: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    saved_filters: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
