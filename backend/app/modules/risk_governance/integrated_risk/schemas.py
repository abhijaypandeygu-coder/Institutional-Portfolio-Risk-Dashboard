"""Pydantic v2 Schemas for Cross-Methodology Integrated Portfolio Risk."""
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class RiskMethodComparisonItem(BaseModel):
    methodology: str
    var_amount: Optional[Decimal] = None
    es_amount: Optional[Decimal] = None
    confidence_level: Decimal
    status: str


class IntegratedRiskSummaryResponse(BaseModel):
    portfolio_id: str
    currency: str
    as_of: datetime
    market_risk: Dict[str, Any]
    factor_and_residual_risk: Dict[str, Any]
    derivatives_and_margin: Dict[str, Any]
    liquidity_and_concentration: Dict[str, Any]
    credit_and_counterparty: Dict[str, Any]
    governance_status: Dict[str, Any]
    non_additivity_disclosure: str = (
        "VaR, Expected Shortfall, Margin Requirement, Liquidation Cost, and Credit/Counterparty "
        "Exposure measure distinct economic concepts and are never blindly summed into a single scalar."
    )
    discrepancies: List[str] = Field(default_factory=list)
