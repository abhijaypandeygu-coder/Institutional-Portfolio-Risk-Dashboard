"""Pydantic v2 Schemas for M03.01 Rule Registry & Eligibility."""
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field

from backend.app.modules.market_data_quality.rule_registry.models import RuleSeverity


class DataQualityRuleCreate(BaseModel):
    rule_code: str = Field(..., min_length=2, max_length=64)
    rule_name: str = Field(..., min_length=2, max_length=256)
    rule_category: str
    dataset_name: str
    severity: RuleSeverity = RuleSeverity.HIGH
    rule_owner: str = "data_governance"
    description: str
    applicable_asset_classes: List[str] = Field(default_factory=list)
    validation_logic: Dict[str, Any] = Field(default_factory=dict)
    threshold_value: Optional[Decimal] = None
    tolerance_value: Optional[Decimal] = None
    effective_date: date
    execution_frequency: str = "INGESTION"
    escalation_policy: Optional[str] = None
    downstream_impact: str = "VALUATION_AND_RISK"


class DataQualityRuleVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    rule_id: str
    version_number: int
    description: str
    applicable_asset_classes: List[str]
    threshold_value: Optional[Decimal] = None
    tolerance_value: Optional[Decimal] = None
    effective_date: date
    execution_frequency: str
    downstream_impact: str
    created_at: datetime


class DataQualityRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    rule_id: str
    rule_code: str
    rule_name: str
    rule_category: str
    dataset_name: str
    severity: str
    current_version: int
    enabled: bool
    rule_owner: str
    created_at: datetime


class EligibilityEvaluateRequest(BaseModel):
    dataset_name: str
    target_scope: str
    use_case: str  # LIVE_LIQUIDITY, EOD_VALUATION, FACTOR_RISK
    aggregate_score: Decimal = Field(..., ge=Decimal("0"), le=Decimal("100"))
    critical_hard_fail: bool = False
    is_stale: bool = False
    has_unresolved_breaks: bool = False
    blocking_reasons: List[str] = Field(default_factory=list)


class EligibilityAssessmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    assessment_id: str
    dataset_name: str
    target_scope: str
    use_case: str
    aggregate_score: Decimal
    critical_hard_fail: bool
    eligibility_status: str
    blocking_reasons: List[str]
    assessed_at: datetime
