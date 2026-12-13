"""M21 Formal Methodology Registry, Specification, Changelog & Eligibility Router."""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.risk_governance.methodologies.models import (
    IndependentImplementationReview,
    MethodologyChangelogEntry,
    MethodologyRegistry,
    MethodologyVersionSpec,
)
from backend.app.modules.risk_governance.methodologies.service import FormalMethodologyService

router = APIRouter(prefix="/api/v1/methodologies", tags=["M21 Formal Methodology Governance"])


class EligibilityCheckRequest(BaseModel):
    methodology_id: str
    version_number: str
    production_mode: bool = True


@router.get("/overview")
async def get_methodology_overview(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    total = (await db.execute(select(func.count(MethodologyRegistry.id)))).scalar_one()
    approved = (
        await db.execute(
            select(func.count(MethodologyRegistry.id)).where(
                MethodologyRegistry.lifecycle_status.in_(["APPROVED", "CONDITIONALLY_APPROVED"])
            )
        )
    ).scalar_one()
    under_review = (
        await db.execute(
            select(func.count(MethodologyVersionSpec.id)).where(
                MethodologyVersionSpec.status == "UNDER_INDEPENDENT_REVIEW"
            )
        )
    ).scalar_one()
    reviews_count = (await db.execute(select(func.count(IndependentImplementationReview.id)))).scalar_one()
    changelog_count = (await db.execute(select(func.count(MethodologyChangelogEntry.id)))).scalar_one()

    return {
        "total_methodologies": total,
        "approved_methodologies": approved,
        "versions_under_review": under_review,
        "independent_reviews_recorded": reviews_count,
        "changelog_entries": changelog_count,
    }


@router.get("")
async def list_methodologies(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(MethodologyRegistry))).scalars().all()
    return [
        {
            "methodology_id": r.methodology_id,
            "metric_id": r.metric_id,
            "metric_name": r.metric_name,
            "category": r.category,
            "owning_module": r.owning_module,
            "owner": r.owner,
            "use_classification": r.use_classification,
            "current_approved_version": r.current_approved_version,
            "lifecycle_status": r.lifecycle_status,
            "downstream_dependencies": r.downstream_dependencies,
        }
        for r in rows
    ]


@router.get("/{methodology_id}/specification")
async def get_methodology_specification(
    methodology_id: str, db: AsyncSession = Depends(get_db)
) -> List[Dict[str, Any]]:
    specs = (
        await db.execute(
            select(MethodologyVersionSpec).where(
                MethodologyVersionSpec.methodology_id == methodology_id
            )
        )
    ).scalars().all()
    if not specs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Methodology not found")
    return [
        {
            "methodology_id": s.methodology_id,
            "version_number": s.version_number,
            "status": s.status,
            "document_checksum": s.document_checksum,
            "business_definition": s.business_definition,
            "formula_latex": s.formula_latex,
            "variable_definitions": s.variable_definitions,
            "unit_conventions": s.unit_conventions,
            "sign_convention": s.sign_convention,
            "assumptions": s.assumptions,
            "limitations": s.limitations,
            "implementation_ref": s.implementation_ref,
            "test_suite_ref": s.test_suite_ref,
            "author": s.author,
        }
        for s in specs
    ]


@router.get("/{methodology_id}/changelog")
async def get_methodology_changelog(
    methodology_id: str, db: AsyncSession = Depends(get_db)
) -> List[Dict[str, Any]]:
    rows = (
        await db.execute(
            select(MethodologyChangelogEntry).where(
                MethodologyChangelogEntry.methodology_id == methodology_id
            )
        )
    ).scalars().all()
    return [
        {
            "change_id": r.change_id,
            "previous_version": r.previous_version,
            "new_version": r.new_version,
            "change_category": r.change_category,
            "reason": r.reason,
            "affected_downstream_metrics": r.affected_downstream_metrics,
            "approver_id": r.approver_id,
            "approved_at": r.approved_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/validate-calculation-eligibility")
async def validate_calculation_eligibility(
    req: EligibilityCheckRequest, db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    return await FormalMethodologyService.validate_calculation_eligibility(
        db,
        methodology_id=req.methodology_id,
        version_number=req.version_number,
        production_mode=req.production_mode,
    )
