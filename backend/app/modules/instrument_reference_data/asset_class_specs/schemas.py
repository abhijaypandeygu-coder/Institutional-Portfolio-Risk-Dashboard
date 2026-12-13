"""Pydantic v2 Schemas for M04 Multi-Asset Security Master Extensions."""
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field

from backend.app.modules.instrument_reference_data.asset_class_specs.models import (
    BondType,
    DerivativeType,
    FundType,
    IssuerType,
)


class IssuerCreate(BaseModel):
    legal_name: str = Field(..., min_length=1, max_length=256)
    short_name: Optional[str] = Field(default=None, max_length=128)
    lei: Optional[str] = Field(default=None, min_length=20, max_length=20)
    issuer_type: IssuerType = IssuerType.CORPORATE
    domicile_country: Optional[str] = Field(default=None, min_length=2, max_length=3)
    parent_issuer_id: Optional[str] = None
    sector: Optional[str] = None
    valid_from: Optional[datetime] = None


class IssuerResponse(IssuerCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    issuer_id: str
    valid_from: datetime
    valid_to: Optional[datetime] = None
    knowledge_from: datetime
    created_at: datetime


class EquitySpecCreate(BaseModel):
    instrument_id: str
    issuer_id: Optional[str] = None
    equity_subtype: str = "COMMON_STOCK"
    share_class: Optional[str] = None
    is_depositary_receipt: bool = False
    depositary_bank: Optional[str] = None
    dr_ratio: Optional[Decimal] = None
    underlying_instrument_id: Optional[str] = None
    is_delisted: bool = False
    delisted_date: Optional[date] = None
    delisting_reason: Optional[str] = None
    shares_outstanding: Optional[Decimal] = None


class EquitySpecResponse(EquitySpecCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


class FixedIncomeSpecCreate(BaseModel):
    instrument_id: str
    issuer_id: Optional[str] = None
    bond_type: BondType = BondType.CORPORATE
    coupon_rate: Optional[Decimal] = None
    coupon_frequency: Optional[int] = Field(default=2, ge=0, le=12)
    is_floating_rate: bool = False
    floating_reference_rate: Optional[str] = None
    floating_spread_bps: Optional[Decimal] = None
    day_count_convention: str = "ACT/ACT"
    issue_date: Optional[date] = None
    maturity_date: Optional[date] = None
    face_value: Decimal = Decimal("1000.0000")
    par_currency: str = Field(default="USD", min_length=3, max_length=3)
    is_callable: bool = False
    is_putable: bool = False
    seniority: Optional[str] = None
    accrued_interest_ref: Optional[Decimal] = None
    modified_duration_ref: Optional[Decimal] = None
    convexity_ref: Optional[Decimal] = None


class FixedIncomeSpecResponse(FixedIncomeSpecCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


class CreditRatingCreate(BaseModel):
    instrument_id: Optional[str] = None
    issuer_id: Optional[str] = None
    agency: str = Field(..., min_length=2, max_length=32)
    rating_symbol: str = Field(..., min_length=1, max_length=16)
    outlook: Optional[str] = None
    valid_from: datetime


class CreditRatingResponse(CreditRatingCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    valid_to: Optional[datetime] = None
    knowledge_from: datetime


class DerivativeSpecCreate(BaseModel):
    instrument_id: str
    derivative_type: DerivativeType = DerivativeType.OPTION
    underlying_asset_class: str = "EQUITY"
    underlying_instrument_id: Optional[str] = None
    contract_multiplier: Decimal = Decimal("1")
    tick_size: Optional[Decimal] = None
    strike_price: Optional[Decimal] = None
    option_type: Optional[str] = None
    exercise_style: Optional[str] = None
    expiry_date: Optional[date] = None
    settlement_date: Optional[date] = None
    settlement_type: str = "CASH"
    implied_volatility_obs: Optional[Decimal] = None
    iv_observation_time: Optional[datetime] = None


class DerivativeSpecResponse(DerivativeSpecCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


class FundSpecCreate(BaseModel):
    instrument_id: str
    fund_type: FundType = FundType.ETF
    domicile: Optional[str] = None
    fund_classification: Optional[str] = None
    benchmark_id: Optional[str] = None
    management_fee_bps: Optional[Decimal] = None
    expense_ratio_bps: Optional[Decimal] = None
    distribution_policy: str = "DISTRIBUTING"
    inception_date: Optional[date] = None


class FundSpecResponse(FundSpecCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


class FundNavCreate(BaseModel):
    fund_instrument_id: str
    observation_date: date
    nav_per_share: Decimal
    total_net_assets: Optional[Decimal] = None
    currency: str = Field(..., min_length=3, max_length=3)
    net_flow_amount: Optional[Decimal] = None
    distribution_per_share: Optional[Decimal] = None
    source_provider: str = "MANUAL"


class FundNavResponse(FundNavCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    knowledge_from: datetime


class FundHoldingCreate(BaseModel):
    fund_instrument_id: str
    constituent_instrument_id: str
    weight_pct: Decimal
    quantity: Optional[Decimal] = None
    market_value: Optional[Decimal] = None
    currency: Optional[str] = None
    valid_from: date
    valid_to: Optional[date] = None


class FundHoldingResponse(FundHoldingCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    knowledge_from: datetime
