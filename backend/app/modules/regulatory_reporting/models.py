"""SQLAlchemy 2.x Models for M23 Regulatory Reporting & Recordkeeping."""
import uuid
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RegulatoryReportStatus(str, Enum):
    DRAFT = "DRAFT"
    GENERATED = "GENERATED"
    VALIDATION_FAILED = "VALIDATION_FAILED"
    UNDER_REVIEW = "UNDER_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    READY_FOR_SUBMISSION = "READY_FOR_SUBMISSION"
    SUBMITTED = "SUBMITTED"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    CORRECTED = "CORRECTED"
    RESUBMITTED = "RESUBMITTED"
    ARCHIVED = "ARCHIVED"


class RegulatoryObligation(Base):
    """M23.01 Configurable Regulatory Obligation Registry (Jurisdiction-Specific)."""
    __tablename__ = "m23_regulatory_obligations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    obligation_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"OBL_{uuid.uuid4().hex[:8].upper()}"
    )
    obligation_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    framework_name: Mapped[str] = mapped_column(String(128), nullable=False)
    jurisdiction: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    regulatory_authority: Mapped[str] = mapped_column(String(128), nullable=False)
    legal_entity: Mapped[str] = mapped_column(String(128), nullable=False)
    reporting_frequency: Mapped[str] = mapped_column(String(32), nullable=False)
    retention_days: Mapped[int] = mapped_column(Integer, nullable=False)
    compliance_owner: Mapped[str] = mapped_column(String(64), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class RegulatoryTemplate(Base):
    """M23.02 Versioned Regulatory Report Template."""
    __tablename__ = "m23_regulatory_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    template_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"TMPL_{uuid.uuid4().hex[:8].upper()}"
    )
    obligation_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m23_regulatory_obligations.obligation_id", ondelete="CASCADE"), nullable=False
    )
    template_code: Mapped[str] = mapped_column(String(64), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    required_fields: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    approval_status: Mapped[str] = mapped_column(String(32), default="APPROVED", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class RegulatoryReportRun(Base):
    """M23.04-07 Regulatory Report Artifact, Approval, Submission & Retention."""
    __tablename__ = "m23_regulatory_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"REG_{uuid.uuid4().hex[:10].upper()}"
    )
    obligation_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    template_id: Mapped[str] = mapped_column(String(64), nullable=False)
    template_schema_version: Mapped[str] = mapped_column(String(32), nullable=False)
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    reporting_period: Mapped[str] = mapped_column(String(32), nullable=False)
    cutoff_date: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD", nullable=False)

    reported_values: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    estimated_fields: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    unavailable_fields: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    evidence_references: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    validation_passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    validation_errors: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)

    prepared_by: Mapped[str] = mapped_column(String(64), nullable=False)
    approved_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    submitted_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    submission_evidence_ref: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    resubmission_of_report_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    legal_hold: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
