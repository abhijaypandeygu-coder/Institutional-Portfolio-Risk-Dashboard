"""Pydantic v2 Schemas for ESG & Sustainability Reference Data."""
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class EsgObservationCreate(BaseModel):
    instrument_id: str
    issuer_id: Optional[str] = None
    provider_code: str = Field(..., min_length=2, max_length=64)
    methodology_name: str = Field(..., min_length=2, max_length=128)
    methodology_version: str = "1.0"
    score_scale: str = "0-100"
    observation_period: str
    publication_date: date

    esg_score: Optional[Decimal] = None
    esg_rating: Optional[str] = None
    environmental_score: Optional[Decimal] = None
    social_score: Optional[Decimal] = None
    governance_score: Optional[Decimal] = None

    scope_1_emissions_tco2e: Optional[Decimal] = None
    scope_2_emissions_tco2e: Optional[Decimal] = None
    scope_3_emissions_tco2e: Optional[Decimal] = None
    carbon_intensity: Optional[Decimal] = None
    energy_consumption_mwh: Optional[Decimal] = None
    climate_exposure_indicators: Dict[str, Any] = Field(default_factory=dict)

    workforce_diversity_pct: Optional[Decimal] = None
    human_rights_score: Optional[Decimal] = None
    social_indicators: Dict[str, Any] = Field(default_factory=dict)

    board_independence_pct: Optional[Decimal] = None
    shareholder_rights_score: Optional[Decimal] = None
    controversy_level: Optional[str] = None
    controversy_flags: List[str] = Field(default_factory=list)

    coverage_status: str = "AVAILABLE"
    confidence_score: Optional[Decimal] = Field(default=None, ge=Decimal("0"), le=Decimal("1"))


class EsgObservationResponse(EsgObservationCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    observation_id: str
    knowledge_from: datetime


class EsgProviderComparisonResponse(BaseModel):
    instrument_id: str
    observations: List[EsgObservationResponse]
    has_conflicting_scores: bool
    conflict_note: Optional[str] = None
    is_directly_comparable: bool = False
    comparability_warning: str = (
        "ESG scores from different providers use distinct methodologies and scales; "
        "do not compare directly without methodology normalization."
    )
