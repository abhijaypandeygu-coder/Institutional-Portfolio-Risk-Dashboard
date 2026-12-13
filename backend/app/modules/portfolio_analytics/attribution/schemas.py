"""Pydantic v2 Schemas for M10 Brinson & Carino Attribution."""
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class BrinsonSegmentInput(BaseModel):
    segment_id: str
    wp: float = Field(..., description="Portfolio segment weight (decimal, e.g. 0.40)")
    wb: float = Field(..., description="Benchmark segment weight (decimal, e.g. 0.35)")
    rp: float = Field(..., description="Portfolio segment return (decimal, e.g. 0.05)")
    rb: float = Field(..., description="Benchmark segment return (decimal, e.g. 0.03)")


class SinglePeriodAttributionRequest(BaseModel):
    portfolio_id: str
    benchmark_id: str
    methodology: str = "BRINSON_FACHLER"
    currency: str = Field(default="USD", min_length=3, max_length=3)
    segments: List[BrinsonSegmentInput]
    reported_portfolio_return: Optional[float] = None
    reported_benchmark_return: Optional[float] = None


class MultiPeriodPeriodInput(BaseModel):
    period_label: str
    segments: List[BrinsonSegmentInput]


class MultiPeriodAttributionRequest(BaseModel):
    portfolio_id: str
    benchmark_id: str
    methodology: str = "BRINSON_FACHLER"
    currency: str = Field(default="USD", min_length=3, max_length=3)
    periods: List[MultiPeriodPeriodInput]


class AttributionRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    attribution_id: str
    portfolio_id: str
    benchmark_id: str
    methodology: str
    linking_methodology: str
    currency: str
    active_return: Decimal
    allocation_effect: Decimal
    selection_effect: Decimal
    interaction_effect: Decimal
    attribution_residual: Decimal
    details_json: Dict[str, Any]
    created_at: datetime
