"""M21 Formal Methodology Governance Service: Completeness, SOD, Immutability, Impact & Eligibility."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.risk_governance.methodologies.models import (
    IndependentImplementationReview,
    MethodologyChangelogEntry,
    MethodologyRegistry,
    MethodologyVersionSpec,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def compute_spec_checksum(payload: Dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class FormalMethodologyService:
    """Enforces formal specification completeness, SOD, version immutability, and calculation eligibility."""

    @staticmethod
    async def register_methodology_and_draft(
        db: AsyncSession,
        methodology_id: str,
        metric_id: str,
        metric_name: str,
        category: str,
        owning_module: str,
        owner: str,
        intended_use: str,
        prohibited_use: str,
        version_number: str,
        business_definition: str,
        formula_latex: str,
        variable_definitions: Dict[str, str],
        input_specification: Dict[str, Any],
        output_specification: Dict[str, Any],
        unit_conventions: Dict[str, str],
        sign_convention: str,
        assumptions: List[str],
        limitations: List[str],
        implementation_ref: str,
        test_suite_ref: str,
        author: str,
        downstream_dependencies: Optional[List[str]] = None,
        use_classification: str = "PRODUCTION_APPROVED",
    ) -> MethodologyVersionSpec:
        reg = (
            await db.execute(
                select(MethodologyRegistry).where(MethodologyRegistry.methodology_id == methodology_id)
            )
        ).scalar_one_or_none()
        if reg is None:
            reg = MethodologyRegistry(
                methodology_id=methodology_id,
                metric_id=metric_id,
                metric_name=metric_name,
                category=category.upper(),
                owning_module=owning_module.upper(),
                owner=owner,
                intended_use=intended_use,
                prohibited_use=prohibited_use,
                use_classification=use_classification.upper(),
                downstream_dependencies=downstream_dependencies or [],
            )
            db.add(reg)

        checksum = compute_spec_checksum({
            "methodology_id": methodology_id,
            "version_number": version_number,
            "formula_latex": formula_latex,
            "variable_definitions": variable_definitions,
            "assumptions": assumptions,
            "limitations": limitations,
        })
        spec = MethodologyVersionSpec(
            methodology_id=methodology_id,
            version_number=version_number,
            status="DRAFT",
            document_checksum=checksum,
            business_definition=business_definition,
            formula_latex=formula_latex,
            variable_definitions=variable_definitions,
            input_specification=input_specification,
            output_specification=output_specification,
            unit_conventions=unit_conventions,
            sign_convention=sign_convention,
            assumptions=assumptions,
            limitations=limitations,
            implementation_ref=implementation_ref,
            test_suite_ref=test_suite_ref,
            author=author,
        )
        db.add(spec)
        await db.flush()
        await db.refresh(spec)
        return spec

    @staticmethod
    async def submit_for_review(
        db: AsyncSession, methodology_id: str, version_number: str
    ) -> MethodologyVersionSpec:
        spec = (
            await db.execute(
                select(MethodologyVersionSpec).where(
                    MethodologyVersionSpec.methodology_id == methodology_id,
                    MethodologyVersionSpec.version_number == version_number,
                )
            )
        ).scalar_one()

        if not spec.formula_latex.strip() or not spec.variable_definitions:
            raise ValueError("Specification incomplete: formula_latex and variable_definitions are required.")
        if not spec.assumptions or not spec.limitations:
            raise ValueError("Specification incomplete: explicit assumptions and limitations are required.")
        if not spec.implementation_ref.strip() or not spec.test_suite_ref.strip():
            raise ValueError("Specification incomplete: implementation_ref and test_suite_ref are required.")

        spec.status = "UNDER_INDEPENDENT_REVIEW"
        await db.flush()
        await db.refresh(spec)
        return spec

    @staticmethod
    async def record_independent_review(
        db: AsyncSession,
        methodology_id: str,
        version_number: str,
        reviewer_id: str,
        reference_method: str,
        outcome: str,
        findings: Optional[List[str]] = None,
    ) -> IndependentImplementationReview:
        spec = (
            await db.execute(
                select(MethodologyVersionSpec).where(
                    MethodologyVersionSpec.methodology_id == methodology_id,
                    MethodologyVersionSpec.version_number == version_number,
                )
            )
        ).scalar_one()
        if reviewer_id == spec.author:
            raise ValueError("Separation of duties: methodology author cannot perform independent review.")

        rev = IndependentImplementationReview(
            methodology_id=methodology_id,
            version_number=version_number,
            reviewer_id=reviewer_id,
            reference_method=reference_method,
            outcome=outcome.upper(),
            findings=findings or [],
        )
        db.add(rev)
        await db.flush()
        await db.refresh(rev)
        return rev

    @staticmethod
    async def approve_methodology_version(
        db: AsyncSession,
        methodology_id: str,
        version_number: str,
        approver_id: str,
        change_category: str = "NEW_SPECIFICATION",
        reason: str = "Initial formal methodology approval",
        conditional_restrictions: Optional[str] = None,
    ) -> MethodologyVersionSpec:
        reg = (
            await db.execute(
                select(MethodologyRegistry).where(MethodologyRegistry.methodology_id == methodology_id)
            )
        ).scalar_one()
        spec = (
            await db.execute(
                select(MethodologyVersionSpec).where(
                    MethodologyVersionSpec.methodology_id == methodology_id,
                    MethodologyVersionSpec.version_number == version_number,
                )
            )
        ).scalar_one()
        rev = (
            await db.execute(
                select(IndependentImplementationReview).where(
                    IndependentImplementationReview.methodology_id == methodology_id,
                    IndependentImplementationReview.version_number == version_number,
                )
            )
        ).scalar_one_or_none()

        if rev is None or rev.outcome not in {"PASS", "PASS_WITH_CONDITIONS"}:
            raise ValueError("Cannot approve methodology without a passing independent implementation review.")
        if approver_id == spec.author or approver_id == rev.reviewer_id:
            raise ValueError("Separation of duties: approver must be independent of author and reviewer.")

        prev_ver = reg.current_approved_version
        new_status = "CONDITIONALLY_APPROVED" if conditional_restrictions else "APPROVED"
        spec.status = new_status
        spec.conditional_restrictions = conditional_restrictions
        spec.approved_at = utc_now()

        reg.current_approved_version = version_number
        reg.lifecycle_status = new_status
        if conditional_restrictions:
            reg.use_classification = "CONDITIONALLY_APPROVED"

        db.add(
            MethodologyChangelogEntry(
                methodology_id=methodology_id,
                previous_version=prev_ver,
                new_version=version_number,
                change_category=change_category.upper(),
                reason=reason,
                affected_downstream_metrics=reg.downstream_dependencies,
                approver_id=approver_id,
            )
        )
        await db.flush()
        await db.refresh(spec)
        return spec

    @staticmethod
    async def update_draft_formula(
        db: AsyncSession, methodology_id: str, version_number: str, new_formula_latex: str
    ) -> MethodologyVersionSpec:
        spec = (
            await db.execute(
                select(MethodologyVersionSpec).where(
                    MethodologyVersionSpec.methodology_id == methodology_id,
                    MethodologyVersionSpec.version_number == version_number,
                )
            )
        ).scalar_one()
        if spec.status in {"APPROVED", "CONDITIONALLY_APPROVED", "RETIRED"}:
            raise ValueError(f"Immutable version {version_number} ({spec.status}) cannot be modified in place.")
        spec.formula_latex = new_formula_latex
        await db.flush()
        await db.refresh(spec)
        return spec

    @staticmethod
    async def validate_calculation_eligibility(
        db: AsyncSession, methodology_id: str, version_number: str, production_mode: bool = True
    ) -> Dict[str, Any]:
        reg = (
            await db.execute(
                select(MethodologyRegistry).where(MethodologyRegistry.methodology_id == methodology_id)
            )
        ).scalar_one_or_none()
        spec = (
            await db.execute(
                select(MethodologyVersionSpec).where(
                    MethodologyVersionSpec.methodology_id == methodology_id,
                    MethodologyVersionSpec.version_number == version_number,
                )
            )
        ).scalar_one_or_none()
        if reg is None or spec is None:
            return {"eligible": False, "reason": "Unknown methodology or version."}
        if spec.status in {"REJECTED", "RETIRED", "DRAFT", "UNDER_INDEPENDENT_REVIEW"}:
            return {"eligible": False, "reason": f"Methodology version status is '{spec.status}'."}
        if production_mode and reg.use_classification == "RESEARCH_ONLY":
            return {"eligible": False, "reason": "RESEARCH_ONLY methodology cannot run in production mode."}
        return {
            "eligible": True,
            "methodology_id": methodology_id,
            "version_number": version_number,
            "use_classification": reg.use_classification,
            "conditional_restrictions": spec.conditional_restrictions,
        }
