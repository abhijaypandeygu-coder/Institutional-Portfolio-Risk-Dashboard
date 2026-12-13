"""Pydantic v2 Schemas for M03.10 Data Overrides."""
from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class DataOverrideCreate(BaseModel):
    override_type: str = Field(default="MANUAL_OVERRIDE", pattern="^(AUTOMATED_RULE|MANUAL_OVERRIDE)$")
    dataset_name: str
    record_identifier: str
    field_name: str
    scope: str = "SINGLE_RECORD"
    original_value: str
    proposed_value: str
    currency_or_unit: Optional[str] = None
    reason: str
    supporting_evidence: Optional[str] = None
    requested_by: str = Field(..., min_length=2, max_length=64)
    effective_date: date
    expiry_date: Optional[date] = None
    impacted_datasets: List[str] = Field(default_factory=list)


class OverrideActionRequest(BaseModel):
    actor: str = Field(..., min_length=2, max_length=64)
    recalculation_run_id: Optional[str] = None


class DataOverrideResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    override_id: str
    override_type: str
    dataset_name: str
    record_identifier: str
    field_name: str
    scope: str
    original_value: str
    proposed_value: str
    currency_or_unit: Optional[str] = None
    reason: str
    requested_by: str
    approved_by: Optional[str] = None
    status: str
    effective_date: date
    expiry_date: Optional[date] = None
    impacted_datasets: List[str]
    recalculation_run_id: Optional[str] = None
    created_at: datetime
