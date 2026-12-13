"""Pydantic v2 Schemas for M06 Market Reference Data."""
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field

from backend.app.modules.market_reference_data.models import (
    CurveType,
    FxRateType,
    RateCategory,
)


class CurrencyMasterCreate(BaseModel):
    currency_code: str = Field(..., min_length=3, max_length=3)
    currency_name: str = Field(..., min_length=1, max_length=64)
    symbol: Optional[str] = Field(default=None, max_length=8)
    decimal_precision: int = Field(default=2, ge=0, le=8)


class CurrencyMasterResponse(CurrencyMasterCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    is_active: bool
    created_at: datetime


class CurrencyPairCreate(BaseModel):
    pair_code: str = Field(..., min_length=7, max_length=16)
    base_currency: str = Field(..., min_length=3, max_length=3)
    quote_currency: str = Field(..., min_length=3, max_length=3)
    quote_convention: str = "DIRECT"
    pip_precision: int = Field(default=4, ge=0, le=8)


class CurrencyPairResponse(CurrencyPairCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    is_active: bool


class FxRateObservationCreate(BaseModel):
    pair_code: str = Field(..., min_length=7, max_length=16)
    base_currency: str = Field(..., min_length=3, max_length=3)
    quote_currency: str = Field(..., min_length=3, max_length=3)
    rate_type: FxRateType = FxRateType.SPOT
    tenor: str = "SPOT"
    mid_rate: Decimal = Field(..., gt=Decimal("0"))
    bid_rate: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    ask_rate: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    source_provider: str = "ECB"
    observation_timestamp: datetime
    quality_status: str = "VERIFIED"


class FxRateObservationResponse(FxRateObservationCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    knowledge_timestamp: datetime


class CurrencyConversionRequest(BaseModel):
    amount: Decimal
    from_currency: str = Field(..., min_length=3, max_length=3)
    to_currency: str = Field(..., min_length=3, max_length=3)
    as_of: Optional[datetime] = None
    max_staleness_seconds: int = Field(default=86400, ge=1)


class CurrencyConversionResponse(BaseModel):
    original_amount: Decimal
    from_currency: str
    to_currency: str
    converted_amount: Optional[Decimal] = None
    fx_rate_used: Optional[Decimal] = None
    used_inverse_pair: bool = False
    observation_timestamp: Optional[datetime] = None
    source_provider: Optional[str] = None
    status: str  # CONVERTED, STALE_FX_RATE, MISSING_FX_RATE
    reason: Optional[str] = None


class InterestRateCreate(BaseModel):
    rate_code: str = Field(..., min_length=2, max_length=64)
    rate_category: RateCategory = RateCategory.TERM_REFERENCE
    currency: str = Field(..., min_length=3, max_length=3)
    tenor: str = Field(..., min_length=1, max_length=16)
    rate_value: Decimal
    day_count_convention: str = "ACT/360"
    compounding_convention: str = "SIMPLE"
    effective_date: date
    source_provider: str = "FRED"


class InterestRateResponse(InterestRateCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    knowledge_timestamp: datetime


class CurvePointInput(BaseModel):
    tenor_label: str
    tenor_days: int = Field(..., ge=0)
    value: Decimal


class ValuationCurveCreate(BaseModel):
    curve_code: str = Field(..., min_length=2, max_length=64)
    curve_type: CurveType = CurveType.YIELD
    currency: str = Field(..., min_length=3, max_length=3)
    source_provider: str
    expected_tenors: List[str] = Field(default_factory=list)
    methodology_metadata: Dict[str, Any] = Field(default_factory=dict)


class ValuationCurveResponse(ValuationCurveCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    curve_id: str
    current_version: int
    created_at: datetime


class CurveDiagnosticsResponse(BaseModel):
    curve_id: str
    observation_date: date
    present_tenors: List[str]
    missing_tenors: List[str]
    is_stale: bool
    quality_status: str
