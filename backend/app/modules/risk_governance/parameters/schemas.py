"""Pydantic v2 Schemas for M20 Risk Parameter Governance."""
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator


class RiskParameterConfigCreate(BaseModel):
    config_family_id: Optional[str] = None
    portfolio_scope: str = Field(..., min_length=1, max_length=64)
    methodology: str = Field(..., min_length=2, max_length=64)
    confidence_level: Decimal = Field(..., gt=Decimal("0"), lt=Decimal("1"))
    holding_horizon_days: int = Field(..., ge=1, le=252)
    lookback_observations: int = Field(..., ge=10, le=5000)
    min_observations_required: int = Field(default=30, ge=5)
    return_frequency: str = "DAILY"
    weighting_scheme: str = "EQUAL"
    ewma_lambda: Optional[Decimal] = Field(default=None, gt=Decimal("0"), lt=Decimal("1"))
    missing_data_policy: str = "FAIL_UNAVAILABLE"
    distribution_assumption: str = "EMPIRICAL"
    allow_sqrt_t_scaling: bool = False
    scaling_justification: Optional[str] = None
    effective_date: date
    created_by: str = Field(default="risk_architect", max_length=64)
    change_reason: str = Field(default="Initial configuration", max_length=512)

    @model_validator(mode="after")
    def validate_scaling_governance(self) -> "RiskParameterConfigCreate":
        if self.allow_sqrt_t_scaling and not (self.scaling_justification and self.scaling_justification.strip()):
            raise ValueError(
                "Square-root-of-time scaling requires an explicit scaling_justification."
            )
        return self


class RiskParameterConfigResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    config_id: str
    config_family_id: str
    portfolio_scope: str
    methodology: str
    confidence_level: Decimal
    holding_horizon_days: int
    lookback_observations: int
    min_observations_required: int
    return_frequency: str
    weighting_scheme: str
    ewma_lambda: Optional[Decimal] = None
    missing_data_policy: str
    distribution_assumption: str
    allow_sqrt_t_scaling: bool
    scaling_justification: Optional[str] = None
    effective_date: date
    created_by: str
    approval_status: str
    approved_by: Optional[str] = None
    version: int
    is_active: bool
    created_at: datetime


class RiskParameterApproveRequest(BaseModel):
    approved_by: str = Field(..., min_length=2, max_length=64)
