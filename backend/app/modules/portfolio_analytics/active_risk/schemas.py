"""Pydantic v2 Schemas for M10 Active Exposure & Tracking Error."""
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class ActiveExposureRequest(BaseModel):
    portfolio_weights: Dict[str, float]
    benchmark_weights: Dict[str, float]


class ExPostTrackingErrorRequest(BaseModel):
    portfolio_returns: List[float]
    benchmark_returns: List[float]
    periods_per_year: int = Field(default=252, ge=1)
    ddof: int = Field(default=1, ge=0, le=1)


class ExAnteTrackingErrorRequest(BaseModel):
    active_weights: List[float]
    covariance_matrix: List[List[float]]
    asset_ids: Optional[List[str]] = None
