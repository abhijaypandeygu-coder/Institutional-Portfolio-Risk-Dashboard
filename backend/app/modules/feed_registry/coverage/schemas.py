"""Pydantic v2 Schemas for the Unified Data Coverage Registry."""
from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field

from backend.app.modules.feed_registry.coverage.models import (
    CoverageQualityStatus,
    CoverageStatus,
    LicenseStatus,
    UpdateFrequency,
)


class CoverageEntryCreate(BaseModel):
    asset_class: str = Field(..., min_length=2, max_length=32)
    geography: str = Field(..., min_length=2, max_length=32)
    market_venue: Optional[str] = Field(default=None, max_length=64)
    instrument_id: Optional[str] = Field(default=None, max_length=64)
    currency: Optional[str] = Field(default=None, min_length=3, max_length=3)

    dataset_name: str = Field(..., min_length=2, max_length=64)
    provider_code: str = Field(..., min_length=2, max_length=64)
    feed_id: Optional[UUID] = None

    coverage_status: CoverageStatus = CoverageStatus.SUPPORTED
    quality_status: CoverageQualityStatus = CoverageQualityStatus.VERIFIED
    license_status: LicenseStatus = LicenseStatus.LICENSED
    entitlement_scope: Optional[str] = Field(default=None, max_length=128)

    update_frequency: UpdateFrequency = UpdateFrequency.DAILY
    delay_seconds: int = Field(default=0, ge=0)
    staleness_threshold_seconds: Optional[int] = Field(default=None, ge=1)

    earliest_observation: Optional[datetime] = None
    latest_observation: Optional[datetime] = None
    historical_coverage_available: bool = False
    current_coverage_available: bool = False

    supported_fields: List[str] = Field(default_factory=list)
    unsupported_fields: List[str] = Field(default_factory=list)
    authoritative_fields: List[str] = Field(default_factory=list)
    is_authoritative_provider: bool = False

    notes: Optional[str] = Field(default=None, max_length=512)
    metadata_json: Dict[str, Any] = Field(default_factory=dict)


class CoverageEntryResponse(CoverageEntryCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    coverage_id: str
    last_checked_at: datetime
    created_at: datetime
    updated_at: datetime


class CoverageFieldRuleCreate(BaseModel):
    asset_class: str = Field(..., min_length=2, max_length=32)
    geography: str = Field(..., min_length=2, max_length=32)
    dataset_name: str = Field(..., min_length=2, max_length=64)
    field_name: str = Field(..., min_length=1, max_length=64)
    authoritative_provider: str = Field(..., min_length=2, max_length=64)
    fallback_providers: List[str] = Field(default_factory=list)
    require_licensed: bool = True


class CoverageFieldRuleResponse(CoverageFieldRuleCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    rule_id: str
    is_active: bool
    created_at: datetime


class FieldAuthorityResolution(BaseModel):
    asset_class: str
    geography: str
    dataset_name: str
    field_name: str
    resolved_provider: Optional[str] = None
    coverage_status: CoverageStatus
    license_status: Optional[LicenseStatus] = None
    reason: str


class CoverageMatrixSummary(BaseModel):
    total_entries: int
    supported_count: int
    partially_supported_count: int
    not_supported_count: int
    not_available_count: int
    stale_count: int
    delayed_count: int
    restricted_count: int
    invalid_count: int
    asset_classes: List[str]
    geographies: List[str]
    providers: List[str]
