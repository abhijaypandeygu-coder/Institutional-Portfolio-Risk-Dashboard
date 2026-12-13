"""M29 Quantitative Validation, Independent Verification & Shadow Run Router."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.quality_validation.registry_and_golden import (
    ReferencePortfolioFixture,
    TestCaseRegistryEntry,
)
from backend.app.modules.quality_validation.verification_and_shadow import (
    IndependentValuationCheck,
    MutationTestRun,
    ReconciliationTestRecord,
    ShadowRunExecution,
)

router = APIRouter(prefix="/api/v1/validation", tags=["M29 Testing & Quantitative Validation"])


@router.get("/overview")
async def get_validation_overview(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    total_tests = (await db.execute(select(func.count(TestCaseRegistryEntry.id)))).scalar_one()
    passed_tests = (
        await db.execute(
            select(func.count(TestCaseRegistryEntry.id)).where(
                TestCaseRegistryEntry.status == "PASSED"
            )
        )
    ).scalar_one()
    reference_portfolios = (
        await db.execute(select(func.count(ReferencePortfolioFixture.id)))
    ).scalar_one()
    valuation_discrepancies = (
        await db.execute(
            select(func.count(IndependentValuationCheck.id)).where(
                IndependentValuationCheck.classification == "MATERIAL_DISCREPANCY"
            )
        )
    ).scalar_one()
    unresolved_breaks = (
        await db.execute(
            select(func.count(ReconciliationTestRecord.id)).where(
                ReconciliationTestRecord.status == "BREAK_UNRESOLVED"
            )
        )
    ).scalar_one()
    mutation_runs = (await db.execute(select(func.count(MutationTestRun.id)))).scalar_one()
    shadow_runs = (await db.execute(select(func.count(ShadowRunExecution.id)))).scalar_one()

    return {
        "registered_test_cases": total_tests,
        "passed_test_cases": passed_tests,
        "reference_portfolios": reference_portfolios,
        "material_valuation_discrepancies": valuation_discrepancies,
        "unresolved_reconciliation_breaks": unresolved_breaks,
        "mutation_runs_completed": mutation_runs,
        "shadow_runs_completed": shadow_runs,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/test-cases")
async def list_test_cases(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(TestCaseRegistryEntry))).scalars().all()
    return [
        {
            "test_id": r.test_id,
            "test_name": r.test_name,
            "category": r.category,
            "owning_module": r.owning_module,
            "calculation_name": r.calculation_name,
            "materiality": r.materiality,
            "status": r.status,
        }
        for r in rows
    ]


@router.get("/reference-portfolios")
async def list_reference_portfolios(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(ReferencePortfolioFixture))).scalars().all()
    return [
        {
            "portfolio_code": r.portfolio_code,
            "version": r.version,
            "category": r.category,
            "reporting_currency": r.reporting_currency,
            "dataset_checksum": r.dataset_checksum,
            "freeze_locked": r.freeze_locked,
            "approved_by": r.approved_by,
        }
        for r in rows
    ]


@router.get("/valuation-verifications")
async def list_valuation_verifications(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(IndependentValuationCheck))).scalars().all()
    return [
        {
            "check_id": r.check_id,
            "instrument_id": r.instrument_id,
            "production_model": r.production_model,
            "reference_method": r.reference_method,
            "production_value": r.production_value,
            "reference_value": r.reference_value,
            "relative_diff": r.relative_diff,
            "classification": r.classification,
        }
        for r in rows
    ]


@router.get("/reconciliations")
async def list_reconciliations(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(ReconciliationTestRecord))).scalars().all()
    return [
        {
            "recon_id": r.recon_id,
            "recon_type": r.recon_type,
            "source_a": r.source_a,
            "source_b": r.source_b,
            "difference": r.difference,
            "status": r.status,
        }
        for r in rows
    ]


@router.get("/mutation-runs")
async def list_mutation_runs(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(MutationTestRun))).scalars().all()
    return [
        {
            "run_id": r.run_id,
            "target_module": r.target_module,
            "target_function": r.target_function,
            "total_mutants": r.total_mutants,
            "killed_mutants": r.killed_mutants,
            "survived_mutants": r.survived_mutants,
            "mutation_score_pct": r.mutation_score_pct,
        }
        for r in rows
    ]


@router.get("/shadow-runs")
async def list_shadow_runs(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(ShadowRunExecution))).scalars().all()
    return [
        {
            "shadow_id": r.shadow_id,
            "mode": r.mode,
            "candidate_version": r.candidate_version,
            "production_version": r.production_version,
            "discrepancy_class": r.discrepancy_class,
            "is_non_production": r.is_non_production,
            "approved_for_promotion": r.approved_for_promotion,
        }
        for r in rows
    ]
