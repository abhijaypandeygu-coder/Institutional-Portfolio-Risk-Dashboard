"""Pydantic v2 Schemas for M03.04 Source-of-Truth & Conflict Resolution."""
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class SourceAuthorityCreate(BaseModel):
    dataset_name: str
    field_name: str
    asset_class: str = "ALL"
    primary_provider: str
    fallback_providers: List[str] = Field(default_factory=list)
    allow_historical_fallback: bool = False
    conflict_tolerance_pct: Decimal = Field(default=Decimal("0.5"), ge=Decimal("0"))
    effective_date: date


class SourceAuthorityResponse(SourceAuthorityCreate):
    model_config = ConfigDict(from_attributes=True)
    authority_id: str
    approval_status: str
    created_at: datetime


class CandidateObservation(BaseModel):
    provider: str
    value: Decimal
    currency: str
    is_stale: bool = False
    is_historical_reference: bool = False
    is_valid: bool = True


class ResolveSourceRequest(BaseModel):
    dataset_name: str
    field_name: str
    asset_class: str = "ALL"
    instrument_id: Optional[str] = None
    require_realtime: bool = True
    observations: List[CandidateObservation]


class SourceConflictResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    conflict_id: str
    dataset_name: str
    field_name: str
    instrument_id: Optional[str] = None
    selected_provider: Optional[str] = None
    conflict_reason: str
    detected_at: datetime
