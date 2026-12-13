"""Pydantic v2 Schemas for M10 Custom Benchmark Construction & Rebalancing."""
from datetime import date
from decimal import Decimal
from typing import Dict, List, Optional
from pydantic import BaseModel, Field

from backend.app.modules.instrument_reference_data.benchmarks.models import IndexReturnType


class CandidateConstituentInput(BaseModel):
    instrument_id: str
    market_cap: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    fundamental_score: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    inverse_vol_score: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    custom_weight_pct: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    sector: Optional[str] = None
    country: Optional[str] = None
    eligible: bool = True


class CustomBenchmarkCreateRequest(BaseModel):
    index_code: str = Field(..., min_length=2, max_length=64)
    index_name: str = Field(..., min_length=2, max_length=256)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    geography: str = "GLOBAL"
    return_convention: IndexReturnType = IndexReturnType.TOTAL_RETURN
    weighting_methodology: str = "MARKET_CAP"  # MARKET_CAP, EQUAL, FUNDAMENTAL, RISK_BASED, CUSTOM
    rebalancing_frequency: str = "QUARTERLY"
    max_constituent_weight_pct: Decimal = Field(default=Decimal("100"), gt=Decimal("0"), le=Decimal("100"))
    min_constituent_weight_pct: Decimal = Field(default=Decimal("0"), ge=Decimal("0"), lt=Decimal("100"))
    effective_from: date
    constituents: List[CandidateConstituentInput]


class BenchmarkRebalanceRequest(BaseModel):
    effective_date: date
    rebalance_type: str = "SCHEDULED_REBALANCE"
    constituents: List[CandidateConstituentInput]


class BenchmarkConstructionResult(BaseModel):
    benchmark_id: str
    index_code: str
    return_convention: str
    weighting_methodology: str
    effective_date: date
    constituent_count: int
    total_weight_pct: Decimal
    weights: Dict[str, Decimal]
    turnover_pct: Optional[Decimal] = None
    additions_count: int = 0
    deletions_count: int = 0
