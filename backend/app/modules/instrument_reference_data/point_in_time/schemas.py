"""Pydantic v2 Schemas for M05 Bitemporal Point-in-Time Data."""
from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class FinancialStatementPitCreate(BaseModel):
    instrument_id: str
    fiscal_period: str = Field(..., min_length=4, max_length=16)
    statement_type: str = "INCOME_STATEMENT"
    currency: str = Field(default="USD", min_length=3, max_length=3)
    metrics_json: Dict[str, Any] = Field(default_factory=dict)
    is_restatement: bool = False
    source_provider: str = "SEC_EDGAR"
    valid_from: date
    valid_to: Optional[date] = None
    source_publication_time: datetime
    knowledge_from: Optional[datetime] = None


class FinancialStatementPitResponse(FinancialStatementPitCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    record_id: str
    revision_number: int
    source_ingestion_time: datetime
    knowledge_from: datetime
    knowledge_to: Optional[datetime] = None


class ClassificationPitCreate(BaseModel):
    instrument_id: str
    classification_scheme: str = "GICS"
    sector: Optional[str] = None
    industry: Optional[str] = None
    style_factor: Optional[str] = None
    country_of_risk: Optional[str] = None
    valid_from: date
    valid_to: Optional[date] = None
    knowledge_from: Optional[datetime] = None


class ClassificationPitResponse(ClassificationPitCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    knowledge_from: datetime
    knowledge_to: Optional[datetime] = None


class UniverseInstrumentSummary(BaseModel):
    instrument_id: str
    canonical_name: str
    asset_class: str
    lifecycle_status: str
    effective_from: datetime
    effective_to: Optional[datetime] = None
    included_delisted: bool = True
