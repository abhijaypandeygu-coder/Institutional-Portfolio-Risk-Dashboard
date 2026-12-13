"""Pydantic v2 Schemas for M16 Credit & Counterparty Risk."""
from datetime import datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field

from backend.app.modules.credit_counterparty_risk.models import CounterpartyType


class CounterpartyCreate(BaseModel):
    legal_name: str = Field(..., min_length=1, max_length=256)
    counterparty_type: CounterpartyType
    lei: Optional[str] = Field(default=None, min_length=20, max_length=20)
    credit_rating: Optional[str] = None
    rating_agency: Optional[str] = None
    exposure_limit: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    currency: str = Field(default="USD", min_length=3, max_length=3)


class CounterpartyResponse(CounterpartyCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    counterparty_id: str
    created_at: datetime


class NettingSetCreate(BaseModel):
    counterparty_id: str
    agreement_type: str
    is_legally_enforceable: bool = False
    agreement_scope: Optional[str] = None


class NettingSetResponse(NettingSetCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    netting_set_id: str
    created_at: datetime


class CollateralCreate(BaseModel):
    counterparty_id: str
    netting_set_id: Optional[str] = None
    collateral_type: str = "CASH"
    direction: str = "HELD"
    gross_value: Decimal = Field(..., ge=Decimal("0"))
    haircut_pct: Decimal = Field(default=Decimal("0"), ge=Decimal("0"), le=Decimal("100"))
    currency: str = Field(default="USD", min_length=3, max_length=3)


class CollateralResponse(CollateralCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    collateral_id: str
    effective_value: Decimal
    recorded_at: datetime


class CounterpartyExposureRequest(BaseModel):
    portfolio_id: str
    counterparty_id: str
    netting_set_id: Optional[str] = None
    position_mtms: List[Decimal]
    pfe_addon_pct: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    cva_spread_bps: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    currency: str = Field(default="USD", min_length=3, max_length=3)
    is_internal_estimate: bool = True


class CounterpartyExposureResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    exposure_id: str
    portfolio_id: str
    counterparty_id: str
    netting_set_id: Optional[str] = None
    netting_applied: bool
    currency: str
    gross_positive_exposure: Decimal
    netted_exposure: Decimal
    collateral_effective_value: Decimal
    net_collateralized_exposure: Decimal
    expected_exposure: Optional[Decimal] = None
    potential_future_exposure: Optional[Decimal] = None
    cva_estimate: Optional[Decimal] = None
    limit_breached: bool
    is_internal_estimate: bool
    calculated_at: datetime


class CreditEclRequest(BaseModel):
    portfolio_id: str
    instrument_id: Optional[str] = None
    issuer_id: Optional[str] = None
    currency: str = Field(default="USD", min_length=3, max_length=3)
    pd: Decimal = Field(..., ge=Decimal("0"), le=Decimal("1"))
    lgd: Decimal = Field(..., ge=Decimal("0"), le=Decimal("1"))
    ead: Decimal = Field(..., ge=Decimal("0"))
    discount_rate: Decimal = Field(default=Decimal("0"), ge=Decimal("0"))
    horizon_years: Decimal = Field(default=Decimal("1.0"), gt=Decimal("0"))
    pd_convention: str = "POINT_IN_TIME"
    measure_type: str = "SIMPLIFIED_12M_ECL"


class CreditEclResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    credit_calc_id: str
    portfolio_id: str
    instrument_id: Optional[str] = None
    issuer_id: Optional[str] = None
    currency: str
    pd: Decimal
    lgd: Decimal
    ead: Decimal
    discount_factor: Decimal
    expected_credit_loss: Decimal
    horizon_years: Decimal
    pd_convention: str
    measure_type: str
    calculated_at: datetime
