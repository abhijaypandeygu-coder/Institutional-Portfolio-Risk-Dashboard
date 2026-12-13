"""M28 Production Operations Router (Deployments, Promotions, Rollbacks & Runbooks)."""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.operational_resilience.production_ops import (
    DeploymentExecutionRecord,
    EnvironmentPromotionGate,
    OperationalRunbookEntry,
    RollbackExecutionRecord,
)

router = APIRouter(prefix="/api/v1/operations", tags=["M28 Production Operations"])


@router.get("/prod-ops/overview")
async def get_prod_ops_overview(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    deployments = (await db.execute(select(func.count(DeploymentExecutionRecord.id)))).scalar_one()
    failed_deployments = (
        await db.execute(
            select(func.count(DeploymentExecutionRecord.id)).where(
                DeploymentExecutionRecord.status == "FAILED"
            )
        )
    ).scalar_one()
    promotions = (await db.execute(select(func.count(EnvironmentPromotionGate.id)))).scalar_one()
    rollbacks = (await db.execute(select(func.count(RollbackExecutionRecord.id)))).scalar_one()
    runbooks = (await db.execute(select(func.count(OperationalRunbookEntry.id)))).scalar_one()

    return {
        "total_deployments": deployments,
        "failed_deployments": failed_deployments,
        "environment_promotions": promotions,
        "rollbacks_executed": rollbacks,
        "runbooks_registered": runbooks,
    }


@router.get("/deployments")
async def list_deployments(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(DeploymentExecutionRecord))).scalars().all()
    return [
        {
            "deployment_id": r.deployment_id,
            "application_version": r.application_version,
            "source_revision": r.source_revision,
            "environment": r.environment,
            "schema_revision": r.schema_revision,
            "health_check_passed": r.health_check_passed,
            "smoke_tests_passed": r.smoke_tests_passed,
            "status": r.status,
            "deployed_at": r.deployed_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/rollbacks")
async def list_rollbacks(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(RollbackExecutionRecord))).scalars().all()
    return [
        {
            "rollback_id": r.rollback_id,
            "failed_deployment_id": r.failed_deployment_id,
            "restored_version": r.restored_version,
            "trigger_reason": r.trigger_reason,
            "destructive_db_rollback_blocked": r.destructive_db_rollback_blocked,
            "status": r.status,
            "executed_at": r.executed_at.isoformat(),
        }
        for r in rows
    ]


@router.get("/runbooks")
async def list_runbooks(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(OperationalRunbookEntry))).scalars().all()
    return [
        {
            "runbook_id": r.runbook_id,
            "category": r.category,
            "title": r.title,
            "owner": r.owner,
            "tested": r.tested,
        }
        for r in rows
    ]
