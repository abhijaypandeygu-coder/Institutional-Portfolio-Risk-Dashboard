"""Pydantic v2 Schemas for M22 Data Governance, Lineage, Approvals & Change Management."""
from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field

from backend.app.modules.data_governance.models import (
    CertificationStatus,
    LineageGranularity,
)


class GovernedDatasetCreate(BaseModel):
    dataset_code: str = Field(..., min_length=2, max_length=64)
    dataset_name: str = Field(..., min_length=2, max_length=256)
    data_domain: str
    source_system: str
    business_owner: str
    technical_owner: str
    data_steward: str


class GovernedDatasetResponse(GovernedDatasetCreate):
    model_config = ConfigDict(from_attributes=True)
    dataset_id: str
    current_version: int
    created_at: datetime


class DatasetVersionCreate(BaseModel):
    dataset_id: str
    granularity: LineageGranularity = LineageGranularity.BATCH
    source_provider: str
    source_batch_or_file: Optional[str] = None
    source_timestamp: Optional[datetime] = None
    provenance_metadata: Dict[str, Any] = Field(default_factory=dict)


class DatasetVersionResponse(DatasetVersionCreate):
    model_config = ConfigDict(from_attributes=True)
    version_id: str
    version_number: int
    ingestion_timestamp: datetime


class LineageEdgeCreate(BaseModel):
    parent_version_id: str
    child_version_id: str
    transformation_name: str
    transformation_version: str = "1.0.0"
    source_module: str
    granularity: LineageGranularity = LineageGranularity.BATCH
    transformation_config: Dict[str, Any] = Field(default_factory=dict)


class LineageEdgeResponse(LineageEdgeCreate):
    model_config = ConfigDict(from_attributes=True)
    edge_id: str
    executed_at: datetime


class CertificationCreate(BaseModel):
    dataset_id: str
    version_id: str
    requested_by: str
    checklist_passed: bool = True
    valid_until: Optional[date] = None
    conditions_or_notes: Optional[str] = None


class CertificationDecisionRequest(BaseModel):
    reviewer_id: str
    decision: CertificationStatus
    notes: Optional[str] = None


class CertificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    certification_id: str
    dataset_id: str
    version_id: str
    requested_by: str
    reviewer_id: Optional[str] = None
    status: str
    checklist_passed: bool
    conditions_or_notes: Optional[str] = None
    valid_until: Optional[date] = None
    created_at: datetime


class ApprovalCreate(BaseModel):
    workflow_type: str
    target_entity_type: str
    target_entity_id: str
    requester_id: str
    require_separation_of_duties: bool = True
    justification: str


class ApprovalDecisionRequest(BaseModel):
    approver_id: str
    approved: bool
    decision_notes: Optional[str] = None


class ApprovalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    approval_id: str
    workflow_type: str
    target_entity_type: str
    target_entity_id: str
    requester_id: str
    approver_id: Optional[str] = None
    require_separation_of_duties: bool
    status: str
    justification: str
    decision_notes: Optional[str] = None
    decided_at: Optional[datetime] = None
    created_at: datetime


class ChangeRequestCreate(BaseModel):
    title: str
    change_category: str
    requester_id: str
    business_justification: str
    affected_modules: List[str] = Field(default_factory=list)
    affected_datasets: List[str] = Field(default_factory=list)
    affected_models: List[str] = Field(default_factory=list)
    rollback_plan: str
    is_emergency: bool = False


class ChangeActionRequest(BaseModel):
    actor_id: str


class ChangeRequestResponse(ChangeRequestCreate):
    model_config = ConfigDict(from_attributes=True)
    change_id: str
    status: str
    approved_by: Optional[str] = None
    verified_by: Optional[str] = None
    created_at: datetime
