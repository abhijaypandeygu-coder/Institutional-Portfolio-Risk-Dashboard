"""Institutional Controls, Risk-Limit Ownership & Configuration Control Router."""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.data_governance.config_control import (
    ConfigurationChangeRequest,
    ControlledConfiguration,
)
from backend.app.modules.data_governance.institutional_controls import (
    ControlExecutionAndDeficiency,
    EmergencyControlActivation,
    InstitutionalControl,
)
from backend.app.modules.risk_limits.ownership_governance import (
    RiskLimitChangeRequest,
    RiskLimitOwnershipRecord,
)

router = APIRouter(tags=["Institutional Controls, Limit Ownership & Config Control"])


@router.get("/api/v1/institutional-controls/overview")
async def get_institutional_controls_overview(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    active_controls = (
        await db.execute(
            select(func.count(InstitutionalControl.id)).where(
                InstitutionalControl.status == "ACTIVE"
            )
        )
    ).scalar_one()
    open_deficiencies = (
        await db.execute(
            select(func.count(ControlExecutionAndDeficiency.id)).where(
                ControlExecutionAndDeficiency.deficiency_status == "OPEN"
            )
        )
    ).scalar_one()
    active_emergencies = (
        await db.execute(
            select(func.count(EmergencyControlActivation.id)).where(
                EmergencyControlActivation.status == "ACTIVE"
            )
        )
    ).scalar_one()
    owned_limits = (await db.execute(select(func.count(RiskLimitOwnershipRecord.id)))).scalar_one()
    pending_limit_changes = (
        await db.execute(
            select(func.count(RiskLimitChangeRequest.id)).where(
                RiskLimitChangeRequest.status == "SUBMITTED"
            )
        )
    ).scalar_one()
    controlled_configs = (await db.execute(select(func.count(ControlledConfiguration.id)))).scalar_one()
    pending_config_changes = (
        await db.execute(
            select(func.count(ConfigurationChangeRequest.id)).where(
                ConfigurationChangeRequest.status == "SUBMITTED"
            )
        )
    ).scalar_one()

    return {
        "active_controls": active_controls,
        "open_deficiencies": open_deficiencies,
        "active_emergency_activations": active_emergencies,
        "owned_risk_limits": owned_limits,
        "pending_limit_changes": pending_limit_changes,
        "controlled_configurations": controlled_configs,
        "pending_config_changes": pending_config_changes,
    }


@router.get("/api/v1/institutional-controls")
async def list_institutional_controls(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(InstitutionalControl))).scalars().all()
    return [
        {
            "control_id": r.control_id,
            "control_name": r.control_name,
            "category": r.category,
            "owning_module": r.owning_module,
            "control_owner": r.control_owner,
            "severity": r.severity,
            "status": r.status,
        }
        for r in rows
    ]


@router.get("/api/v1/risk-limits/ownership")
async def list_risk_limit_ownership(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(RiskLimitOwnershipRecord))).scalars().all()
    return [
        {
            "limit_id": r.limit_id,
            "limit_name": r.limit_name,
            "portfolio_id": r.portfolio_id,
            "business_owner": r.business_owner,
            "risk_owner": r.risk_owner,
            "escalation_owner": r.escalation_owner,
            "current_threshold": float(r.current_threshold),
            "unit": r.unit,
            "status": r.status,
        }
        for r in rows
    ]


@router.get("/api/v1/configuration/controlled")
async def list_controlled_configurations(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(ControlledConfiguration))).scalars().all()
    return [
        {
            "config_key": r.config_key,
            "category": r.category,
            "owning_module": r.owning_module,
            "owner": r.owner,
            "current_version": r.current_version,
            "status": r.status,
        }
        for r in rows
    ]
