"""Pydantic v2 Schemas for M10 Look-Through Holdings Analytics."""
from datetime import date
from decimal import Decimal
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class PortfolioHoldingWeightInput(BaseModel):
    instrument_id: str
    weight_pct: Decimal
    is_pooled_vehicle: bool = False


class LookThroughCalculateRequest(BaseModel):
    portfolio_id: str
    as_of_date: date
    max_depth: int = Field(default=5, ge=1, le=10)
    holdings: List[PortfolioHoldingWeightInput]


class LookThroughResultResponse(BaseModel):
    portfolio_id: str
    as_of_date: date
    original_holdings_count: int
    expanded_exposures: Dict[str, Decimal]
    original_pooled_exposures: Dict[str, Decimal]
    residual_unclassified_weight_pct: Decimal
    lookthrough_coverage_pct: Decimal
    max_depth_reached: int
    circular_relationships_detected: List[str]
    incomplete_funds: List[str]
