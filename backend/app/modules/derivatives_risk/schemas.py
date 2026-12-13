"""Pydantic v2 Schemas for M14 Derivatives, Greeks & Margin Risk."""
from datetime import datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field

from backend.app.modules.derivatives_risk.models import MarginSource


class GreeksCalculationRequest(BaseModel):
    portfolio_id: str
    instrument_id: str
    underlying_id: Optional[str] = None
    currency: str = Field(default="USD", min_length=3, max_length=3)
    spot: float = Field(..., gt=0)
    strike: float = Field(..., gt=0)
    time_to_expiry_years: float = Field(..., ge=0)
    risk_free_rate: float
    implied_vol: float = Field(..., gt=0)
    option_type: str = Field(..., pattern="^(CALL|PUT|call|put)$")
    dividend_yield: float = 0.0
    quantity: float = 1.0
    contract_multiplier: float = 1.0


class GreeksCalculationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    calc_id: str
    portfolio_id: str
    instrument_id: str
    currency: str
    pricing_model: str
    position_value: Decimal
    delta: Decimal
    gamma: Decimal
    vega: Decimal
    theta_daily: Decimal
    rho: Decimal
    vanna: Optional[Decimal] = None
    volga: Optional[Decimal] = None
    calculated_at: datetime


class NonlinearRepricingRequest(BaseModel):
    spot: float = Field(..., gt=0)
    strike: float = Field(..., gt=0)
    time_to_expiry_years: float = Field(..., ge=0)
    risk_free_rate: float
    implied_vol: float = Field(..., gt=0)
    option_type: str
    spot_shock_pct: float
    vol_shock_abs: float = 0.0
    rate_shock_abs: float = 0.0
    dividend_yield: float = 0.0
    quantity: float = 1.0
    contract_multiplier: float = 1.0


class MarginRequirementCreate(BaseModel):
    portfolio_id: str
    margin_source: MarginSource
    provider_or_exchange: str
    currency: str = Field(default="USD", min_length=3, max_length=3)
    initial_margin: Decimal = Field(..., ge=Decimal("0"))
    maintenance_margin: Decimal = Field(..., ge=Decimal("0"))
    variation_margin: Decimal = Decimal("0")
    posted_collateral: Decimal = Field(..., ge=Decimal("0"))


class MarginRequirementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    margin_id: str
    portfolio_id: str
    margin_source: str
    is_actual_external_margin: bool
    provider_or_exchange: str
    currency: str
    initial_margin: Decimal
    maintenance_margin: Decimal
    variation_margin: Decimal
    posted_collateral: Decimal
    margin_utilization_pct: Decimal
    available_margin: Decimal
    margin_deficit: Decimal
    recorded_at: datetime


class MarginStressRequest(BaseModel):
    portfolio_id: str
    base_initial_margin: Decimal = Field(..., ge=Decimal("0"))
    posted_collateral: Decimal = Field(..., ge=Decimal("0"))
    spot_shock_pct: float = 0.0
    vol_shock_pct: float = 0.0
    liquidity_haircut_pct: float = 0.0
    concentration_addon_pct: float = 0.0
    currency: str = "USD"
