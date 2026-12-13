"""M21 Formal Methodology Governance Models."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, DateTime, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class MethodologyRegistry(Base):
    """M21.01 Centralized Methodology Registry."""
    __tablename__ = "m21_methodology_registry"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    methodology_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    metric_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    metric_name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    owning_module: Mapped[str] = mapped_column(String(32), nullable=False)
    owner: Mapped[str] = mapped_column(String(64), nullable=False)
    intended_use: Mapped[str] = mapped_column(Text, nullable=False)
    prohibited_use: Mapped[str] = mapped_column(Text, nullable=False)
    use_classification: Mapped[str] = mapped_column(
        String(32), nullable=False, default="PRODUCTION_APPROVED"
    )  # PRODUCTION_APPROVED, CONDITIONALLY_APPROVED, RESEARCH_ONLY, RETIRED
    current_approved_version: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    lifecycle_status: Mapped[str] = mapped_column(String(32), nullable=False, default="DRAFT")
    downstream_dependencies: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class MethodologyVersionSpec(Base):
    """M21.02 & M21.07 Immutable Versioned Formal Methodology Specification."""
    __tablename__ = "m21_methodology_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    methodology_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version_number: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="DRAFT"
    )  # DRAFT, UNDER_INDEPENDENT_REVIEW, APPROVED, CONDITIONALLY_APPROVED, REJECTED, RETIRED
    document_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    business_definition: Mapped[str] = mapped_column(Text, nullable=False)
    formula_latex: Mapped[str] = mapped_column(Text, nullable=False)
    variable_definitions: Mapped[Dict[str, str]] = mapped_column(JSON, default=dict, nullable=False)
    input_specification: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    output_specification: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    unit_conventions: Mapped[Dict[str, str]] = mapped_column(JSON, default=dict, nullable=False)
    sign_convention: Mapped[str] = mapped_column(String(64), nullable=False)
    assumptions: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    limitations: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    implementation_ref: Mapped[str] = mapped_column(String(256), nullable=False)
    test_suite_ref: Mapped[str] = mapped_column(String(256), nullable=False)
    author: Mapped[str] = mapped_column(String(64), nullable=False)
    conditional_restrictions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class IndependentImplementationReview(Base):
    """M21.06 Independent Mathematical & Software Implementation Review."""
    __tablename__ = "m21_independent_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    review_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"REV_{uuid.uuid4().hex[:8].upper()}"
    )
    methodology_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version_number: Mapped[str] = mapped_column(String(32), nullable=False)
    reviewer_id: Mapped[str] = mapped_column(String(64), nullable=False)
    reviewer_role: Mapped[str] = mapped_column(String(64), nullable=False, default="INDEPENDENT_VALIDATOR")
    reference_method: Mapped[str] = mapped_column(String(128), nullable=False)
    findings: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)  # PASS, PASS_WITH_CONDITIONS, FAIL
    reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class MethodologyChangelogEntry(Base):
    """M21.08 & M21.09 Formal Methodology Changelog & Impact Record."""
    __tablename__ = "m21_methodology_changelog"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    change_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"CHG_{uuid.uuid4().hex[:8].upper()}"
    )
    methodology_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    previous_version: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    new_version: Mapped[str] = mapped_column(String(32), nullable=False)
    change_category: Mapped[str] = mapped_column(String(64), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    affected_downstream_metrics: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    approver_id: Mapped[str] = mapped_column(String(64), nullable=False)
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
