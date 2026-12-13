"""Pydantic v2 Schemas for Private Assets & Alternative Investments."""
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field

from backend.app.modules.portfolio_management.private_assets.models import (
    PrivateAssetCategory,
    PrivateCashFlowType,
    ValuationClassification,
)


class PrivateAssetCreate(BaseModel):
    instrument_id: Optional[str] = None
    asset_name: str = Field(..., min_length=1, max_length=256)
    legal_entity: Optional[str] = None
    asset_category: PrivateAssetCategory = PrivateAssetCategory.PRIVATE_EQUITY
    fund_manager: Optional[str] = None
    vintage_year: Optional[int] = Field(default=None, ge=1970, le=2100)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    committed_capital: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    update_frequency: str = "QUARTERLY"
    staleness_threshold_days: int = Field(default=120, ge=1)
    is_illiquid: bool = True


class PrivateAssetResponse(PrivateAssetCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    asset_id: str
    created_at: datetime


class PrivateValuationCreate(BaseModel):
    asset_id: str
    valuation_date: date
    reported_nav: Optional[Decimal] = None
    estimated_value: Optional[Decimal] = None
    valuation_classification: ValuationClassification = ValuationClassification.REPORTED
    valuation_source: str
    valuation_methodology: str
    currency: str = Field(default="USD", min_length=3, max_length=3)


class PrivateValuationResponse(PrivateValuationCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    knowledge_from: datetime


class PrivateCashFlowCreate(BaseModel):
    asset_id: str
    event_type: PrivateCashFlowType
    effective_date: date
    amount: Decimal
    currency: str = Field(default="USD", min_length=3, max_length=3)
    notes: Optional[str] = None


class PrivateCashFlowResponse(PrivateCashFlowCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    knowledge_from: datetime


class PrivateAssetSummaryResponse(BaseModel):
    asset_id: str
    asset_name: str
    asset_category: str
    currency: str
    committed_capital: Optional[Decimal] = None
    called_capital: Decimal
    uncalled_commitment: Optional[Decimal] = None
    total_distributions: Decimal
    latest_valuation_date: Optional[date] = None
    latest_reported_nav: Optional[Decimal] = None
    latest_estimated_value: Optional[Decimal] = None
    valuation_classification: Optional[str] = None
    is_stale: bool
    freshness_days: Optional[int] = None
    valuation_status: str  # AVAILABLE, STALE, UNAVAILABLE
