"""Pydantic v2 Schemas for M21 Methodology Documentation, Backtesting & Validation."""
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class MethodologyDocCreate(BaseModel):
    methodology_code: str = Field(..., min_length=2, max_length=64)
    methodology_name: str = Field(..., min_length=2, max_length=256)
    purpose: str
    risk_measured: str
    mathematical_definition: str
    formula: str
    input_data: List[str] = Field(default_factory=list)
    loss_convention: str = "POSITIVE_LOSS_L_EQ_NEG_PNL"
    estimation_process: str
    confidence_level_treatment: str
    holding_period_treatment: str
    lookback_configuration: str
    distribution_assumptions: str
    missing_data_treatment: str
    parameter_estimation: str
    portfolio_valuation_requirements: str
    limitations: List[str] = Field(default_factory=list)
    known_weaknesses: List[str] = Field(default_factory=list)
    numerical_implementation: str
    validation_methodology: str
    backtesting_requirements: str
    approval_status: str = "DRAFT"
    change_description: str = "Initial version"
    created_by: str = "risk_architect"


class MethodologyVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    methodology_id: str
    version_number: int
    purpose: str
    risk_measured: str
    mathematical_definition: str
    formula: str
    input_data: List[str]
    loss_convention: str
    estimation_process: str
    confidence_level_treatment: str
    holding_period_treatment: str
    lookback_configuration: str
    distribution_assumptions: str
    missing_data_treatment: str
    parameter_estimation: str
    portfolio_valuation_requirements: str
    limitations: List[str]
    known_weaknesses: List[str]
    numerical_implementation: str
    validation_methodology: str
    backtesting_requirements: str
    approval_status: str
    change_description: str
    created_by: str
    created_at: datetime


class MethodologySummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    methodology_id: str
    methodology_code: str
    methodology_name: str
    current_version: int
    approval_status: str
    created_at: datetime


class VarBacktestRequest(BaseModel):
    portfolio_id: str
    methodology_code: str
    confidence_level: Decimal = Field(..., gt=Decimal("0"), lt=Decimal("1"))
    predicted_var: List[float]
    realized_losses: List[float]
    dates: Optional[List[str]] = None


class VarBacktestResponse(BaseModel):
    backtest_id: str
    portfolio_id: str
    methodology_code: str
    confidence_level: Decimal
    observation_count: int
    exception_count: int
    observed_exception_rate: Decimal
    kupiec_lr_pof: Decimal
    kupiec_p_value: Decimal
    christoffersen_lr_ind: Decimal
    christoffersen_p_value: Decimal
    conditional_coverage_lr_cc: Decimal
    conditional_coverage_p_value: Decimal
    details_json: Dict[str, Any]
    created_at: datetime


class ModelValidationCreate(BaseModel):
    methodology_code: str
    model_version: str
    validation_type: str = "KNOWN_ANSWER"
    passed: bool
    discrepancy_detected: bool = False
    validator_identity: str = "independent_validator"
    evidence_summary: Dict[str, Any] = Field(default_factory=dict)
    limitations_noted: List[str] = Field(default_factory=list)


class ModelValidationResponse(ModelValidationCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    validation_id: str
    created_at: datetime
