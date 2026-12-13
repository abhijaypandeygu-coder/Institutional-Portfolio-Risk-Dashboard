"""FastAPI Router for M03.01 Rule Registry & Eligibility."""
from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.market_data_quality.rule_registry.schemas import (
    DataQualityRuleCreate,
    DataQualityRuleResponse,
    DataQualityRuleVersionResponse,
    EligibilityAssessmentResponse,
    EligibilityEvaluateRequest,
)
from backend.app.modules.market_data_quality.rule_registry.service import RuleRegistryService

router = APIRouter(prefix="/api/v1/data-quality", tags=["M03.01 Data Quality Rules & Eligibility"])


@router.post("/rules", response_model=DataQualityRuleVersionResponse)
async def create_or_version_rule(
    payload: DataQualityRuleCreate, db: AsyncSession = Depends(get_db)
):
    return await RuleRegistryService.upsert_rule(db, payload)


@router.get("/rules", response_model=List[DataQualityRuleResponse])
async def list_rules(db: AsyncSession = Depends(get_db)):
    return await RuleRegistryService.list_rules(db)


@router.post("/eligibility/evaluate", response_model=EligibilityAssessmentResponse)
async def evaluate_eligibility(
    payload: EligibilityEvaluateRequest, db: AsyncSession = Depends(get_db)
):
    return await RuleRegistryService.evaluate_eligibility(db, payload)
