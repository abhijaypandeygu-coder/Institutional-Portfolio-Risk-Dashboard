"""Pydantic v2 Schemas for M09 Cross-Asset Pricing, Valuation & Fair Value Hierarchy."""
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, ConfigDict, Field

from backend.app.modules.cross_asset_valuation.models import FairValueLevel


class ValuationModelCreate(BaseModel):
    model_code: str = Field(..., min_length=2, max_length=64)
    model_name: str = Field(..., min_length=2, max_length=256)
    supported_asset_classes: List[str]
    purpose: str
    mathematical_formula: str
    required_inputs: List[str] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    model_version: str = "1.0.0"


class ValuationModelResponse(ValuationModelCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    model_id: str
    approval_status: str
    created_at: datetime


class CashValuationRequest(BaseModel):
    balance_local: Decimal
    accrued_interest_local: Decimal = Decimal("0")
    local_currency: str = Field(..., min_length=3, max_length=3)
    base_currency: str = Field(..., min_length=3, max_length=3)
    is_cash_equivalent: bool = False
    is_restricted: bool = False
    as_of: Optional[datetime] = None


class CurveBuildRequest(BaseModel):
    tenor_points: List[Tuple[float, float]]
    query_tenors: List[float]
    interpolation: str = "LINEAR"
    compounding: str = "CONTINUOUS"


class CurveBootstrapRequest(BaseModel):
    par_quotes: List[Tuple[float, float]]
    frequency: int = Field(default=1, ge=1, le=12)


class BondPriceRequest(BaseModel):
    instrument_id: Optional[str] = None
    face_value: float = Field(default=100.0, gt=0)
    coupon_rate: float = Field(default=0.05, ge=0)
    years_to_maturity: float = Field(..., ge=0)
    yield_to_maturity: float
    frequency: int = Field(default=2, ge=0, le=12)
    credit_spread: float = 0.0
    accrued_fraction_of_period: float = Field(default=0.0, ge=0, lt=1)
    day_count_convention: str = "ACT/ACT"


class OptionPriceRequest(BaseModel):
    model: str = "BLACK_SCHOLES_MERTON"  # BLACK_SCHOLES_MERTON, BLACK_76, BINOMIAL_CRR
    spot_or_forward: float = Field(..., gt=0)
    strike: float = Field(..., gt=0)
    time_to_expiry_years: float = Field(..., ge=0)
    risk_free_rate: float
    volatility: float = Field(..., gt=0)
    option_type: str = Field(..., pattern="^(CALL|PUT|call|put)$")
    exercise_style: str = "EUROPEAN"
    dividend_yield: float = 0.0
    steps: int = Field(default=100, ge=5, le=1000)


class ImpliedVolRequest(BaseModel):
    market_price: float = Field(..., ge=0)
    spot: float = Field(..., gt=0)
    strike: float = Field(..., gt=0)
    time_to_expiry_years: float = Field(..., gt=0)
    risk_free_rate: float
    option_type: str = Field(..., pattern="^(CALL|PUT|call|put)$")
    dividend_yield: float = 0.0


class FxForwardPriceRequest(BaseModel):
    spot_dom_per_for: float = Field(..., gt=0)
    contractual_forward_rate: float = Field(..., gt=0)
    foreign_notional: float = Field(..., gt=0)
    domestic_rate: float
    foreign_rate: float
    time_to_maturity_years: float = Field(..., ge=0)
    buy_foreign_currency: bool = True


class FxSwapPriceRequest(BaseModel):
    spot_dom_per_for: float = Field(..., gt=0)
    near_rate: float = Field(..., gt=0)
    far_rate: float = Field(..., gt=0)
    foreign_notional: float = Field(..., gt=0)
    domestic_rate: float
    foreign_rate: float
    near_years: float = Field(..., ge=0)
    far_years: float = Field(..., gt=0)
    buy_for_near_sell_for_far: bool = True


class FairValueAssessmentCreate(BaseModel):
    instrument_id: str
    valuation_date: date
    fair_value_level: FairValueLevel
    accounting_policy: str = "IFRS_13"
    observable_inputs: List[str] = Field(default_factory=list)
    unobservable_inputs: List[str] = Field(default_factory=list)
    rationale: str


class FairValueAssessmentResponse(FairValueAssessmentCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    assessment_id: str
    approval_status: str
    created_at: datetime


class IpvVerifyRequest(BaseModel):
    instrument_id: str
    valuation_date: date
    currency: str = Field(..., min_length=3, max_length=3)
    primary_price: Decimal = Field(..., gt=Decimal("0"))
    primary_source: str
    independent_price: Decimal = Field(..., gt=Decimal("0"))
    independent_source: str
    tolerance_pct: Decimal = Field(default=Decimal("1.0"), ge=Decimal("0"))


class IpvRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    ipv_id: str
    instrument_id: str
    valuation_date: date
    currency: str
    primary_price: Decimal
    primary_source: str
    independent_price: Decimal
    independent_source: str
    abs_difference: Decimal
    rel_difference_pct: Decimal
    tolerance_pct: Decimal
    status: str
    created_at: datetime


class ValuationAdjustmentCreate(BaseModel):
    instrument_id: str
    valuation_id: Optional[str] = None
    adjustment_type: str
    amount: Decimal
    currency: str = Field(..., min_length=3, max_length=3)
    methodology: str
    effective_date: date


class ValuationAdjustmentResponse(ValuationAdjustmentCreate):
    model_config = ConfigDict(from_attributes=True)
    adjustment_id: str
    approval_status: str
    created_at: datetime
