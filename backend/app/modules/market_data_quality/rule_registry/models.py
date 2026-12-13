"""SQLAlchemy 2.x Models for M03.01 Data Quality Rule Registry & Eligibility."""
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, JSON, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RuleSeverity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class EligibilityStatus(str, Enum):
    ELIGIBLE = "ELIGIBLE"
    ELIGIBLE_WITH_WARNINGS = "ELIGIBLE_WITH_WARNINGS"
    RESTRICTED = "RESTRICTED"
    QUARANTINED = "QUARANTINED"
    BLOCKED = "BLOCKED"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    UNAVAILABLE = "UNAVAILABLE"


class DataQualityRule(Base):
    """M03.01 Centralized Data Quality Rule Registry."""
    __tablename__ = "m03_dq_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"DQR_{uuid.uuid4().hex[:8].upper()}"
    )
    rule_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    rule_name: Mapped[str] = mapped_column(String(256), nullable=False)
    rule_category: Mapped[str] = mapped_column(String(64), nullable=False)
    dataset_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), default=RuleSeverity.HIGH.value, nullable=False)
    current_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    rule_owner: Mapped[str] = mapped_column(String(64), default="data_governance", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class DataQualityRuleVersion(Base):
    """Immutable versioned configuration for a Data Quality Rule."""
    __tablename__ = "m03_dq_rule_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m03_dq_rules.rule_id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    applicable_asset_classes: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    validation_logic: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    threshold_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    tolerance_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 6), nullable=True)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    execution_frequency: Mapped[str] = mapped_column(String(32), default="INGESTION", nullable=False)
    escalation_policy: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    downstream_impact: Mapped[str] = mapped_column(String(64), default="VALUATION_AND_RISK", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class DataEligibilityAssessment(Base):
    """M03.11 Downstream Calculation Data Eligibility Gate."""
    __tablename__ = "m03_dq_eligibility_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assessment_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"ELIG_{uuid.uuid4().hex[:10].upper()}"
    )
    dataset_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    target_scope: Mapped[str] = mapped_column(String(128), nullable=False)  # e.g. portfolio_id or instrument_id
    use_case: Mapped[str] = mapped_column(String(64), nullable=False)  # LIVE_LIQUIDITY, EOD_VALUATION, FACTOR_RISK
    aggregate_score: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    critical_hard_fail: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    eligibility_status: Mapped[str] = mapped_column(String(32), nullable=False)
    blocking_reasons: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    assessed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
