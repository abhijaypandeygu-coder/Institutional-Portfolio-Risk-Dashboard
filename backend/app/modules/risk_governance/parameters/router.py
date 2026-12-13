"""FastAPI Router for M20 Risk Parameter Governance."""
from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.risk_governance.parameters.schemas import (
    RiskParameterApproveRequest,
    RiskParameterConfigCreate,
    RiskParameterConfigResponse,
)
from backend.app.modules.risk_governance.parameters.service import RiskParameterService

router = APIRouter(prefix="/api/v1/risk/configurations", tags=["M20 Risk Parameter Governance"])


@router.post("", response_model=RiskParameterConfigResponse)
async def create_or_version_configuration(
    payload: RiskParameterConfigCreate, db: AsyncSession = Depends(get_db)
):
    return await RiskParameterService.create_or_version_config(db, payload)


@router.post("/{config_id}/approve", response_model=RiskParameterConfigResponse)
async def approve_configuration(
    config_id: str,
    payload: RiskParameterApproveRequest,
    db: AsyncSession = Depends(get_db),
):
    return await RiskParameterService.approve_config(db, config_id, payload.approved_by)


@router.get("", response_model=List[RiskParameterConfigResponse])
async def list_configurations(
    portfolio_scope: Optional[str] = Query(default=None),
    active_only: bool = Query(default=True),
    db: AsyncSession = Depends(get_db),
):
    return await RiskParameterService.list_configs(
        db, portfolio_scope=portfolio_scope, active_only=active_only
    )
