"""Pydantic v2 Schemas for M23 Regulatory Reporting & Recordkeeping."""
from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class ObligationCreate(BaseModel):
    obligation_code: str = Field(..., min_length=2, max_length=64)
    framework_name: str
    jurisdiction: str
    regulatory_authority: str
    legal_entity: str
    reporting_frequency: str
    retention_days: int = Field(..., ge=30)
    compliance_owner: str


class ObligationResponse(ObligationCreate):
    model_config = ConfigDict(from_attributes=True)
    obligation_id: str
    is_active: bool
    created_at: datetime


class TemplateCreate(BaseModel):
    obligation_id: str
    template_code: str
    schema_version: str = "1.0.0"
    required_fields: List[str]


class TemplateResponse(TemplateCreate):
    model_config = ConfigDict(from_attributes=True)
    template_id: str
    approval_status: str
    created_at: datetime


class ReportGenerateRequest(BaseModel):
    obligation_id: str
    template_id: str
    portfolio_id: str
    reporting_period: str
    cutoff_date: date
    currency: str = Field(default="USD", min_length=3, max_length=3)
    reported_values: Dict[str, Any] = Field(default_factory=dict)
    estimated_fields: List[str] = Field(default_factory=list)
    unavailable_fields: List[str] = Field(default_factory=list)
    evidence_references: Dict[str, Any] = Field(default_factory=dict)
    prepared_by: str
    resubmission_of_report_id: Optional[str] = None


class ReportApproveRequest(BaseModel):
    approver_id: str


class ReportSubmitRequest(BaseModel):
    submitted_by: str
    submission_evidence_ref: str = Field(..., min_length=3, max_length=256)


class ReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    report_id: str
    obligation_id: str
    template_id: str
    template_schema_version: str
    portfolio_id: str
    reporting_period: str
    cutoff_date: date
    currency: str
    reported_values: Dict[str, Any]
    estimated_fields: List[str]
    unavailable_fields: List[str]
    validation_passed: bool
    validation_errors: List[str]
    status: str
    prepared_by: str
    approved_by: Optional[str] = None
    submitted_by: Optional[str] = None
    submission_evidence_ref: Optional[str] = None
    resubmission_of_report_id: Optional[str] = None
    legal_hold: bool
    created_at: datetime
