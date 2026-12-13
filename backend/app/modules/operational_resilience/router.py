"""M30 Operational Resilience & M28 Observability API Router."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.infrastructure_platform.authorization.dependencies import (
    require_permission,
)
from backend.app.modules.operational_resilience.registry_ha import (
    OperationalService,
    ResilienceRegistryService,
    SloMeasurementRecord,
)
from backend.app.modules.operational_resilience.backup_dr import (
    BackupAndDrService,
    BackupRecord,
    DisasterRecoveryPlan,
    RestoreTestRun,
)
from backend.app.modules.operational_resilience.alerts_incidents_ops import (
    CapacityForecast,
    MaintenanceWindow,
    OperationalAlert,
    OperationalIncident,
    OperationsControlService,
)

router = APIRouter(tags=["M30 Operational Resilience & M28 Observability"])


# --- M28.01 Distinct Health Endpoints ---

@router.get("/health/dependencies")
async def get_dependency_health(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    """Dependency health probe without exposing sensitive internal infrastructure details."""
    return await ResilienceRegistryService.evaluate_platform_health(db)


@router.get("/health/details")
async def get_detailed_health(
    admin_user=Depends(require_permission("admin.roles.read")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Authorized operational diagnostics combining dependency health, backups, and alerts."""
    health = await ResilienceRegistryService.evaluate_platform_health(db)
    active_alerts = (
        await db.execute(
            select(func.count(OperationalAlert.id)).where(
                OperationalAlert.status.in_(["TRIGGERED", "ACKNOWLEDGED", "ESCALATED"])
            )
        )
    ).scalar_one()
    open_incidents = (
        await db.execute(
            select(func.count(OperationalIncident.id)).where(OperationalIncident.status != "CLOSED")
        )
    ).scalar_one()
    return {
        **health,
        "active_alerts": active_alerts,
        "open_incidents": open_incidents,
        "checked_by": getattr(admin_user, "username", "operator"),
    }


# --- M30 Operational Resilience Overview & Domain Endpoints ---

@router.get("/api/v1/operations/overview")
async def get_operations_overview(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    health = await ResilienceRegistryService.evaluate_platform_health(db)
    verified_backups = (
        await db.execute(
            select(func.count(BackupRecord.id)).where(BackupRecord.integrity_verified == True)  # noqa: E712
        )
    ).scalar_one()
    failed_backups = (
        await db.execute(
            select(func.count(BackupRecord.id)).where(BackupRecord.status == "FAILED")
        )
    ).scalar_one()
    passed_restores = (
        await db.execute(
            select(func.count(RestoreTestRun.id)).where(RestoreTestRun.status == "PASSED")
        )
    ).scalar_one()
    active_alerts = (
        await db.execute(
            select(func.count(OperationalAlert.id)).where(
                OperationalAlert.status.in_(["TRIGGERED", "ACKNOWLEDGED", "ESCALATED"])
            )
        )
    ).scalar_one()
    open_incidents = (
        await db.execute(
            select(func.count(OperationalIncident.id)).where(OperationalIncident.status != "CLOSED")
        )
    ).scalar_one()
    active_maintenance = (
        await db.execute(
            select(func.count(MaintenanceWindow.id)).where(MaintenanceWindow.status == "ACTIVE")
        )
    ).scalar_one()
    dr_plans = (await db.execute(select(func.count(DisasterRecoveryPlan.id)))).scalar_one()

    return {
        "overall_status": health["overall_status"],
        "total_services": health["total_services"],
        "degraded_services": len(health["degraded_services"]),
        "unavailable_services": len(health["unavailable_services"]),
        "verified_backups": verified_backups,
        "failed_backups": failed_backups,
        "passed_restore_tests": passed_restores,
        "dr_plans_count": dr_plans,
        "active_alerts": active_alerts,
        "open_incidents": open_incidents,
        "active_maintenance_windows": active_maintenance,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/api/v1/operations/services")
async def list_operational_services(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(OperationalService))).scalars().all()
    return [
        {
            "service_id": r.service_id,
            "service_name": r.service_name,
            "module_ownership": r.module_ownership,
            "category": r.category,
            "criticality": r.criticality,
            "deployment_stage": r.deployment_stage,
            "rto_minutes": r.rto_minutes,
            "rpo_minutes": r.rpo_minutes,
            "status": r.status,
        }
        for r in rows
    ]


@router.get("/api/v1/operations/backups")
async def list_backups(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(BackupRecord))).scalars().all()
    return [
        {
            "backup_id": r.backup_id,
            "backup_type": r.backup_type,
            "scope": r.scope,
            "status": r.status,
            "integrity_verified": r.integrity_verified,
            "size_bytes": r.size_bytes,
            "encrypted": r.encrypted,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/api/v1/operations/restore-tests")
async def list_restore_tests(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(RestoreTestRun))).scalars().all()
    return [
        {
            "test_id": r.test_id,
            "backup_id": r.backup_id,
            "target_environment": r.target_environment,
            "achieved_rto_minutes": r.achieved_rto_minutes,
            "achieved_rpo_minutes": r.achieved_rpo_minutes,
            "status": r.status,
            "executed_at": r.executed_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/api/v1/operations/disaster-recovery/plans")
async def list_dr_plans(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(DisasterRecoveryPlan))).scalars().all()
    return [
        {
            "plan_id": r.plan_id,
            "service_name": r.service_name,
            "scenario": r.scenario,
            "rto_target_minutes": r.rto_target_minutes,
            "rpo_target_minutes": r.rpo_target_minutes,
            "rto_rpo_approved": r.rto_rpo_approved,
            "recovery_order": r.recovery_order,
        }
        for r in rows
    ]


@router.get("/api/v1/operations/alerts")
async def list_operational_alerts(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(OperationalAlert))).scalars().all()
    return [
        {
            "alert_id": r.alert_id,
            "rule_name": r.rule_name,
            "severity": r.severity,
            "affected_service": r.affected_service,
            "status": r.status,
            "occurrence_count": r.occurrence_count,
            "triggered_at": r.triggered_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/api/v1/operations/incidents")
async def list_operational_incidents(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(OperationalIncident))).scalars().all()
    return [
        {
            "incident_id": r.incident_id,
            "title": r.title,
            "severity": r.severity,
            "status": r.status,
            "owner": r.owner,
            "data_loss_occurred": r.data_loss_occurred,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/api/v1/operations/maintenance")
async def list_maintenance_windows(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(MaintenanceWindow))).scalars().all()
    return [
        {
            "maintenance_id": r.maintenance_id,
            "scope": r.scope,
            "affected_components": r.affected_components,
            "status": r.status,
            "approved_by": r.approved_by,
        }
        for r in rows
    ]


@router.get("/api/v1/operations/capacity/forecasts")
async def list_capacity_forecasts(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(CapacityForecast))).scalars().all()
    return [
        {
            "forecast_id": r.forecast_id,
            "dimension": r.dimension,
            "current_utilization_pct": r.current_utilization_pct,
            "monthly_growth_rate_pct": r.monthly_growth_rate_pct,
            "projected_days_to_threshold": r.projected_days_to_threshold,
            "assumptions": r.assumptions,
        }
        for r in rows
    ]
