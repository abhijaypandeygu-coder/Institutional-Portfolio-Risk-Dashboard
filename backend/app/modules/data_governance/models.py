"""SQLAlchemy 2.x Models for M22 Data Governance, Lineage, Certification, Approvals & Change Management."""
import uuid
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class LineageGranularity(str, Enum):
    DATASET = "DATASET"
    BATCH = "BATCH"
    RECORD = "RECORD"
    FIELD = "FIELD"


class CertificationStatus(str, Enum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    CERTIFIED = "CERTIFIED"
    CERTIFIED_WITH_CONDITIONS = "CERTIFIED_WITH_CONDITIONS"
    REJECTED = "REJECTED"
    SUSPENDED = "SUSPENDED"
    EXPIRED = "EXPIRED"
    RETIRED = "RETIRED"


class ApprovalStatus(str, Enum):
    PENDING = "PENDING"
    IN_REVIEW = "IN_REVIEW"
    APPROVED = "APPROVED"
    CONDITIONALLY_APPROVED = "CONDITIONALLY_APPROVED"
    REJECTED = "REJECTED"
    WITHDRAWN = "WITHDRAWN"
    EXPIRED = "EXPIRED"


class ChangeStatus(str, Enum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    IMPACT_ASSESSMENT = "IMPACT_ASSESSMENT"
    APPROVED = "APPROVED"
    IMPLEMENTED = "IMPLEMENTED"
    VERIFIED = "VERIFIED"
    REJECTED = "REJECTED"
    ROLLED_BACK = "ROLLED_BACK"


class GovernedDataset(Base):
    """M22.01/M22.05 Registered Dataset with Business/Technical Ownership."""
    __tablename__ = "m22_governed_datasets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"DS_{uuid.uuid4().hex[:10].upper()}"
    )
    dataset_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    dataset_name: Mapped[str] = mapped_column(String(256), nullable=False)
    data_domain: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source_system: Mapped[str] = mapped_column(String(64), nullable=False)
    business_owner: Mapped[str] = mapped_column(String(64), nullable=False)
    technical_owner: Mapped[str] = mapped_column(String(64), nullable=False)
    data_steward: Mapped[str] = mapped_column(String(64), nullable=False)
    current_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class GovernedDatasetVersion(Base):
    """Immutable versioned dataset snapshot for exact lineage & certification binding."""
    __tablename__ = "m22_dataset_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"DSV_{uuid.uuid4().hex[:10].upper()}"
    )
    dataset_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m22_governed_datasets.dataset_id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    granularity: Mapped[str] = mapped_column(String(16), default=LineageGranularity.BATCH.value, nullable=False)
    source_provider: Mapped[str] = mapped_column(String(64), nullable=False)
    source_batch_or_file: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    source_timestamp: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    ingestion_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    provenance_metadata: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)


class LineageEdge(Base):
    """M22.01/M22.03 Parent-Child Dataset Transformation Lineage Edge."""
    __tablename__ = "m22_lineage_edges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    edge_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"EDGE_{uuid.uuid4().hex[:10].upper()}"
    )
    parent_version_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    child_version_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    transformation_name: Mapped[str] = mapped_column(String(128), nullable=False)
    transformation_version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    source_module: Mapped[str] = mapped_column(String(16), nullable=False)
    granularity: Mapped[str] = mapped_column(String(16), default=LineageGranularity.BATCH.value, nullable=False)
    transformation_config: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class DataGovernancePolicy(Base):
    """M22.04 Versioned Data Governance Policy."""
    __tablename__ = "m22_governance_policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    policy_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"POL_{uuid.uuid4().hex[:8].upper()}"
    )
    policy_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    data_domain: Mapped[str] = mapped_column(String(64), nullable=False)
    retention_days: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    requires_certification: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="APPROVED", nullable=False)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class DataCertification(Base):
    """M22.06 Dataset Certification strictly bound to an exact dataset version_id."""
    __tablename__ = "m22_data_certifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    certification_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"CERT_{uuid.uuid4().hex[:10].upper()}"
    )
    dataset_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    requested_by: Mapped[str] = mapped_column(String(64), nullable=False)
    reviewer_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default=CertificationStatus.DRAFT.value, nullable=False)
    checklist_passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    conditions_or_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    valid_until: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class GovernanceApprovalRequest(Base):
    """M22.12 Reusable Approval Workflow with Backend Separation of Duties."""
    __tablename__ = "m22_approval_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    approval_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"APR_{uuid.uuid4().hex[:10].upper()}"
    )
    workflow_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)  # MODEL_APPROVAL, DATA_CERTIFICATION, CHANGE_REQUEST, REGULATORY_REPORT
    target_entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_entity_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    requester_id: Mapped[str] = mapped_column(String(64), nullable=False)
    approver_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    require_separation_of_duties: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default=ApprovalStatus.PENDING.value, nullable=False)
    justification: Mapped[str] = mapped_column(Text, nullable=False)
    decision_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ChangeManagementRequest(Base):
    """M22.13 Formal Change Management & Impact Assessment Registry."""
    __tablename__ = "m22_change_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    change_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"CHG_{uuid.uuid4().hex[:10].upper()}"
    )
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    change_category: Mapped[str] = mapped_column(String(64), nullable=False)
    requester_id: Mapped[str] = mapped_column(String(64), nullable=False)
    business_justification: Mapped[str] = mapped_column(Text, nullable=False)
    affected_modules: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    affected_datasets: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    affected_models: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    rollback_plan: Mapped[str] = mapped_column(Text, nullable=False)
    is_emergency: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default=ChangeStatus.DRAFT.value, nullable=False)
    approved_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    verified_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
