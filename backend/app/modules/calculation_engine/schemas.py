"""Pydantic v2 Schemas for M20 Calculation Engine & Analytics Orchestration."""
from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field

from backend.app.modules.calculation_engine.models import ExecutionMode


class CalculationDefinitionCreate(BaseModel):
    calculation_type: str = Field(..., min_length=2, max_length=64)
    owner_module: str = Field(..., min_length=2, max_length=16)
    description: str
    required_inputs: List[str] = Field(default_factory=list)
    upstream_dependencies: List[str] = Field(default_factory=list)
    default_timeout_seconds: int = Field(default=300, ge=1)
    supports_incremental: bool = True


class CalculationDefinitionResponse(CalculationDefinitionCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


class CalculationRunSubmitRequest(BaseModel):
    calculation_type: str
    execution_mode: ExecutionMode = ExecutionMode.BATCH
    priority: int = Field(default=5, ge=1, le=10)
    portfolio_id: Optional[str] = None
    instrument_id: Optional[str] = None
    valuation_date: Optional[date] = None
    model_id: Optional[str] = None
    model_version: str = "1.0.0"
    methodology_version: str = "1.0.0"
    random_seed: Optional[int] = None
    idempotency_key: Optional[str] = None
    requested_by: str = "system"
    upstream_run_ids: List[str] = Field(default_factory=list)
    input_references: Dict[str, Any] = Field(default_factory=dict)
    parameters: Dict[str, Any] = Field(default_factory=dict)


class CalculationRunCompleteRequest(BaseModel):
    output_references: Dict[str, Any] = Field(default_factory=dict)
    outputs_summary: Dict[str, Any] = Field(default_factory=dict)
    warnings: List[str] = Field(default_factory=list)
    duration_ms: Optional[int] = None


class CalculationRunFailRequest(BaseModel):
    error_message: str


class CalculationRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    run_id: str
    idempotency_key: Optional[str] = None
    parent_run_id: Optional[str] = None
    calculation_type: str
    execution_mode: str
    priority: int
    portfolio_id: Optional[str] = None
    instrument_id: Optional[str] = None
    valuation_date: Optional[date] = None
    model_id: Optional[str] = None
    model_version: str
    methodology_version: str
    random_seed: Optional[int] = None
    status: str
    attempt_number: int
    warnings: List[str]
    error_message: Optional[str] = None
    invalidation_reason: Optional[str] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    duration_ms: Optional[int] = None
    created_at: datetime


class IntradayEventRequest(BaseModel):
    portfolio_id: str
    instrument_id: str
    calculation_type: str
    event_timestamp: datetime
    max_staleness_seconds: int = Field(default=60, ge=1)
    portfolio_instruments: List[str]
    inputs_complete: bool = True
    reference_time: Optional[datetime] = None


class IncrementalInvalidateRequest(BaseModel):
    changed_run_ids: List[str]
    reason: str


class SnapshotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    snapshot_id: str
    run_id: str
    calculation_type: str
    portfolio_id: Optional[str] = None
    valuation_date: Optional[date] = None
    model_id: Optional[str] = None
    model_version: str
    input_snapshot: Dict[str, Any]
    parameter_config: Dict[str, Any]
    rng_config: Dict[str, Any]
    environment_manifest: Dict[str, Any]
    outputs_summary: Dict[str, Any]
    output_hash: str
    is_immutable: bool
    created_at: datetime


class WalkForwardBacktestRequest(BaseModel):
    model_code: str
    model_version: str = "1.0.0"
    window_mode: str = Field(..., pattern="^(ROLLING|EXPANDING)$")
    start_date: date
    end_date: date
    train_window_size: int = Field(..., ge=5)
    test_window_size: int = Field(..., ge=1)
    embargo_periods: int = Field(default=0, ge=0)
    observations: List[float]


class BacktestRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    backtest_id: str
    model_code: str
    model_version: str
    window_mode: str
    start_date: date
    end_date: date
    train_window_size: int
    test_window_size: int
    embargo_periods: int
    is_research_isolated: bool
    windows_summary: List[Dict[str, Any]]
    evaluation_metrics: Dict[str, Any]
    created_at: datetime
