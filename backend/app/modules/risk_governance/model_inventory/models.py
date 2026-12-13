"""SQLAlchemy 2.x Models for M21 Model Inventory & Version Lifecycle."""
import uuid
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ModelVersionStatus(str, Enum):
    DRAFT = "DRAFT"
    REGISTERED = "REGISTERED"
    UNDER_VALIDATION = "UNDER_VALIDATION"
    VALIDATED = "VALIDATED"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    PRODUCTION = "PRODUCTION"
    SUSPENDED = "SUSPENDED"
    DEPRECATED = "DEPRECATED"
    RETIRED = "RETIRED"


class GovernedModel(Base):
    """M21.01 Centralized Model Inventory Registry."""
    __tablename__ = "m21_governed_models"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    model_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"MDL_{uuid.uuid4().hex[:10].upper()}"
    )
    model_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(256), nullable=False)
    model_category: Mapped[str] = mapped_column(String(64), nullable=False)
    model_owner: Mapped[str] = mapped_column(String(64), nullable=False)
    model_developer: Mapped[str] = mapped_column(String(64), nullable=False)
    intended_use: Mapped[str] = mapped_column(Text, nullable=False)
    prohibited_use: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    applicable_asset_classes: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    current_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class GovernedModelVersion(Base):
    """M21.02 Immutable Model Version with Validation & Approval Gate."""
    __tablename__ = "m21_governed_model_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"MVER_{uuid.uuid4().hex[:10].upper()}"
    )
    model_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m21_governed_models.model_id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    change_summary: Mapped[str] = mapped_column(Text, nullable=False)
    source_code_revision: Mapped[str] = mapped_column(String(64), nullable=False)
    parameter_schema: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    limitations: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)

    status: Mapped[str] = mapped_column(String(32), default=ModelVersionStatus.REGISTERED.value, nullable=False)
    validation_passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    validator_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    approver_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    effective_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
