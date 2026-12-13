"""Pydantic v2 Schemas for M21 Model Inventory & Lifecycle."""
from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class GovernedModelCreate(BaseModel):
    model_code: str = Field(..., min_length=2, max_length=64)
    model_name: str = Field(..., min_length=2, max_length=256)
    model_category: str
    model_owner: str
    model_developer: str
    intended_use: str
    prohibited_use: Optional[str] = None
    applicable_asset_classes: List[str] = Field(default_factory=list)


class GovernedModelResponse(GovernedModelCreate):
    model_config = ConfigDict(from_attributes=True)
    model_id: str
    current_version: int
    created_at: datetime


class ModelVersionCreate(BaseModel):
    change_summary: str
    source_code_revision: str
    parameter_schema: Dict[str, Any] = Field(default_factory=dict)
    limitations: List[str] = Field(default_factory=list)


class ModelValidateRequest(BaseModel):
    validator_id: str
    passed: bool


class ModelApproveRequest(BaseModel):
    approver_id: str
    effective_date: date
    promote_to_production: bool = True


class ModelVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    version_id: str
    model_id: str
    version_number: int
    change_summary: str
    source_code_revision: str
    parameter_schema: Dict[str, Any]
    limitations: List[str]
    status: str
    validation_passed: bool
    validator_id: Optional[str] = None
    approver_id: Optional[str] = None
    effective_date: Optional[date] = None
    created_at: datetime
