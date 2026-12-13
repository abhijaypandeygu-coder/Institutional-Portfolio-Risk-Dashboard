"""FastAPI Router for M03.03 Sequence Integrity & Completeness."""
from typing import List
from fastapi import APIRouter
from pydantic import BaseModel, Field

from backend.app.modules.market_data_quality.sequence_completeness.validator import (
    assess_dataset_completeness,
    validate_sequence_stream,
)

router = APIRouter(prefix="/api/v1/data-quality", tags=["M03.03 Sequence & Completeness"])


class SequenceCheckRequest(BaseModel):
    sequence_numbers: List[int]
    scope_type: str = "CHANNEL"
    allow_reset: bool = False


class CompletenessCheckRequest(BaseModel):
    expected_records: int = Field(..., ge=0)
    received_records: int = Field(..., ge=0)
    valid_records: int = Field(..., ge=0)
    rejected_records: int = Field(default=0, ge=0)
    quarantined_records: int = Field(default=0, ge=0)
    economically_valid_records: int = Field(..., ge=0)


@router.post("/sequence/validate")
async def validate_sequence(payload: SequenceCheckRequest):
    return validate_sequence_stream(
        payload.sequence_numbers, payload.scope_type, payload.allow_reset
    )


@router.post("/completeness/assess")
async def assess_completeness(payload: CompletenessCheckRequest):
    return assess_dataset_completeness(**payload.model_dump())
