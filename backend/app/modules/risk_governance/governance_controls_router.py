"""M21 Risk-Model Governance Controls Router (Escalation, Reapproval & Fallback)."""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.risk_governance.governance_controls import (
    ModelFallbackEvent,
    ModelFallbackPolicy,
    ModelReviewSchedule,
    ModelRiskIssue,
)
from backend.app.modules.risk_governance.model_inventory.models import GovernedModel

router = APIRouter(prefix="/api/v1/risk-models", tags=["M21 Risk-Model Governance Controls"])


@router.get("/governance/overview")
async def get_risk_model_governance_overview(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    total_models = (await db.execute(select(func.count(GovernedModel.id)))).scalar_one()
    open_issues = (
        await db.execute(
            select(func.count(ModelRiskIssue.id)).where(ModelRiskIssue.status != "CLOSED")
        )
    ).scalar_one()
    overdue_reviews = (
        await db.execute(
            select(func.count(ModelReviewSchedule.id)).where(
                ModelReviewSchedule.reapproval_status == "OVERDUE"
            )
        )
    ).scalar_one()
    fallback_policies = (await db.execute(select(func.count(ModelFallbackPolicy.id)))).scalar_one()
    active_fallbacks = (
        await db.execute(
            select(func.count(ModelFallbackEvent.id)).where(
                ModelFallbackEvent.result_state.in_(["FALLBACK_ACTIVE", "STALE", "BLOCKED"])
            )
        )
    ).scalar_one()

    return {
        "total_registered_models": total_models,
        "open_model_risk_issues": open_issues,
        "overdue_periodic_reviews": overdue_reviews,
        "configured_fallback_policies": fallback_policies,
        "active_fallback_events": active_fallbacks,
    }


@router.get("/issues")
async def list_model_risk_issues(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(ModelRiskIssue))).scalars().all()
    return [
        {
            "issue_id": r.issue_id,
            "model_id": r.model_id,
            "model_version": r.model_version,
            "severity": r.severity,
            "risk_restriction_applied": r.risk_restriction_applied,
            "assigned_owner": r.assigned_owner,
            "status": r.status,
        }
        for r in rows
    ]


@router.get("/reviews/schedule")
async def list_review_schedules(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(ModelReviewSchedule))).scalars().all()
    return [
        {
            "schedule_id": r.schedule_id,
            "model_id": r.model_id,
            "risk_tier": r.risk_tier,
            "next_review_date": r.next_review_date.isoformat(),
            "assigned_reviewer": r.assigned_reviewer,
            "reapproval_status": r.reapproval_status,
        }
        for r in rows
    ]


@router.get("/fallback/events")
async def list_fallback_events(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(ModelFallbackEvent))).scalars().all()
    return [
        {
            "event_id": r.event_id,
            "model_id": r.model_id,
            "policy_id": r.policy_id,
            "result_state": r.result_state,
            "is_prior_lkg": r.is_prior_lkg,
            "lkg_age_minutes": r.lkg_age_minutes,
        }
        for r in rows
    ]
