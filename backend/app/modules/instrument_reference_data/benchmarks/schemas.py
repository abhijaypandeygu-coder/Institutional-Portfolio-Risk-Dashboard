"""Pydantic v2 Schemas for Benchmarks & Index Histories."""
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field

from backend.app.modules.instrument_reference_data.benchmarks.models import IndexReturnType


class BenchmarkMasterCreate(BaseModel):
    index_code: str = Field(..., min_length=2, max_length=64)
    index_name: str = Field(..., min_length=2, max_length=256)
    index_provider: str = Field(..., min_length=2, max_length=64)
    classification: str = "EQUITY_BROAD"
    geography: str = "GLOBAL"
    currency: str = Field(default="USD", min_length=3, max_length=3)
    weighting_methodology: str = "FLOAT_MARKET_CAP"
    rebalancing_frequency: str = "QUARTERLY"
    methodology_metadata: Dict[str, Any] = Field(default_factory=dict)
    effective_from: date
    effective_to: Optional[date] = None


class BenchmarkMasterResponse(BenchmarkMasterCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    benchmark_id: str
    is_active: bool
    created_at: datetime


class BenchmarkLevelCreate(BaseModel):
    benchmark_id: str
    return_type: IndexReturnType = IndexReturnType.TOTAL_RETURN
    observation_date: date
    level_value: Decimal
    source_provider: str = "INDEX_VENDOR"
    quality_status: str = "VERIFIED"


class BenchmarkLevelResponse(BenchmarkLevelCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    knowledge_from: datetime


class BenchmarkReturnCreate(BaseModel):
    benchmark_id: str
    return_type: IndexReturnType = IndexReturnType.TOTAL_RETURN
    observation_date: date
    period_type: str = "DAILY"
    return_value: Decimal


class BenchmarkReturnResponse(BenchmarkReturnCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    knowledge_from: datetime


class BenchmarkConstituentCreate(BaseModel):
    benchmark_id: str
    instrument_id: str
    weight_pct: Decimal = Field(..., ge=Decimal("0"), le=Decimal("100"))
    shares_in_index: Optional[Decimal] = None
    valid_from: date
    valid_to: Optional[date] = None
    knowledge_from: Optional[datetime] = None
    is_delisted_at_exit: bool = False


class BenchmarkConstituentResponse(BenchmarkConstituentCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    knowledge_from: datetime
    knowledge_to: Optional[datetime] = None


class BenchmarkRebalancingCreate(BaseModel):
    benchmark_id: str
    effective_date: date
    rebalance_type: str = "SCHEDULED_REBALANCE"
    additions_count: int = 0
    deletions_count: int = 0
    turnover_pct: Optional[Decimal] = None
    snapshot_summary: Dict[str, Any] = Field(default_factory=dict)


class BenchmarkRebalancingResponse(BenchmarkRebalancingCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    rebalance_id: str
    knowledge_from: datetime


class BenchmarkQualityValidationResponse(BaseModel):
    benchmark_id: str
    as_of_date: date
    constituent_count: int
    total_weight_pct: Decimal
    is_weight_valid: bool
    issues: List[str]
