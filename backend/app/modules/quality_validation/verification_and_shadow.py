"""M29.06, M29.08, M29.09 & M29.14: Independent Valuation, Reconciliation, Mutation & Shadow Runs."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from sqlalchemy import Boolean, DateTime, Float, Integer, JSON, String, Text, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class IndependentValuationCheck(Base):
    """M29.06 Independent Valuation Verification Record."""
    __tablename__ = "m29_independent_valuation_checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    check_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"VAL_{uuid.uuid4().hex[:8].upper()}"
    )
    instrument_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    production_model: Mapped[str] = mapped_column(String(64), nullable=False)
    reference_method: Mapped[str] = mapped_column(String(64), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    valuation_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    production_value: Mapped[float] = mapped_column(Float, nullable=False)
    reference_value: Mapped[float] = mapped_column(Float, nullable=False)
    absolute_diff: Mapped[float] = mapped_column(Float, nullable=False)
    relative_diff: Mapped[float] = mapped_column(Float, nullable=False)
    tolerance: Mapped[float] = mapped_column(Float, nullable=False)
    classification: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # WITHIN_TOLERANCE, WARNING, MATERIAL_DISCREPANCY
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ReconciliationTestRecord(Base):
    """M29.08 Financial & Risk Reconciliation Test Evidence."""
    __tablename__ = "m29_reconciliation_tests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recon_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"REC_{uuid.uuid4().hex[:8].upper()}"
    )
    recon_type: Mapped[str] = mapped_column(String(32), nullable=False)  # POSITION, CASH, NAV, RISK, DATA_SOURCE
    source_a: Mapped[str] = mapped_column(String(64), nullable=False)
    source_b: Mapped[str] = mapped_column(String(64), nullable=False)
    value_a: Mapped[float] = mapped_column(Float, nullable=False)
    value_b: Mapped[float] = mapped_column(Float, nullable=False)
    difference: Mapped[float] = mapped_column(Float, nullable=False)
    tolerance: Mapped[float] = mapped_column(Float, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)  # MATCHED, BREAK_UNRESOLVED
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class MutationTestRun(Base):
    """M29.09 Mutation Testing Run & Score Record."""
    __tablename__ = "m29_mutation_test_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"MUT_{uuid.uuid4().hex[:8].upper()}"
    )
    target_module: Mapped[str] = mapped_column(String(64), nullable=False)
    target_function: Mapped[str] = mapped_column(String(128), nullable=False)
    total_mutants: Mapped[int] = mapped_column(Integer, nullable=False)
    killed_mutants: Mapped[int] = mapped_column(Integer, nullable=False)
    survived_mutants: Mapped[int] = mapped_column(Integer, nullable=False)
    equivalent_mutants: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    mutation_score_pct: Mapped[float] = mapped_column(Float, nullable=False)
    surviving_details: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ShadowRunExecution(Base):
    """M29.14 Isolated Production Shadow-Run Comparison Record."""
    __tablename__ = "m29_shadow_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    shadow_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"SHD_{uuid.uuid4().hex[:8].upper()}"
    )
    mode: Mapped[str] = mapped_column(String(32), nullable=False)  # CALCULATION, MODEL, VALUATION, RISK_ANALYTICS
    candidate_version: Mapped[str] = mapped_column(String(64), nullable=False)
    production_version: Mapped[str] = mapped_column(String(64), nullable=False)
    input_snapshot_id: Mapped[str] = mapped_column(String(64), nullable=False)
    production_output: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    candidate_output: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    discrepancy_class: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # EXACT_MATCH, WITHIN_TOLERANCE, MATERIAL_DIFFERENCE
    is_non_production: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    approved_for_promotion: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ValidationAndShadowService:
    """Executes independent valuation checks, reconciliations, mutation scoring, and shadow comparisons."""

    @staticmethod
    async def verify_independent_valuation(
        db: AsyncSession,
        instrument_id: str,
        production_model: str,
        reference_method: str,
        production_currency: str,
        reference_currency: str,
        production_timestamp: datetime,
        reference_timestamp: datetime,
        production_value: float,
        reference_value: float,
        tolerance: float = 1e-4,
    ) -> IndependentValuationCheck:
        if production_currency.upper() != reference_currency.upper():
            raise ValueError("Cannot compare valuations with different currencies without normalization.")
        if abs((production_timestamp - reference_timestamp).total_seconds()) > 1.0:
            raise ValueError("Cannot compare valuations from incompatible valuation timestamps.")

        abs_diff = abs(production_value - reference_value)
        denom = max(abs(reference_value), 1e-12)
        rel_diff = abs_diff / denom

        if rel_diff <= tolerance:
            classification = "WITHIN_TOLERANCE"
        elif rel_diff <= tolerance * 5.0:
            classification = "WARNING"
        else:
            classification = "MATERIAL_DISCREPANCY"

        rec = IndependentValuationCheck(
            instrument_id=instrument_id,
            production_model=production_model,
            reference_method=reference_method,
            currency=production_currency.upper(),
            valuation_timestamp=production_timestamp,
            production_value=production_value,
            reference_value=reference_value,
            absolute_diff=abs_diff,
            relative_diff=rel_diff,
            tolerance=tolerance,
            classification=classification,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def record_reconciliation(
        db: AsyncSession,
        recon_type: str,
        source_a: str,
        source_b: str,
        value_a: float,
        value_b: float,
        tolerance: float = 1e-4,
    ) -> ReconciliationTestRecord:
        """Preserve unresolved breaks rather than forcing sides to match."""
        diff = abs(value_a - value_b)
        status = "MATCHED" if diff <= tolerance else "BREAK_UNRESOLVED"
        rec = ReconciliationTestRecord(
            recon_type=recon_type.upper(),
            source_a=source_a,
            source_b=source_b,
            value_a=value_a,
            value_b=value_b,
            difference=diff,
            tolerance=tolerance,
            status=status,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def record_mutation_run(
        db: AsyncSession,
        target_module: str,
        target_function: str,
        total_mutants: int,
        killed_mutants: int,
        equivalent_mutants: int = 0,
        surviving_details: Optional[List[str]] = None,
    ) -> MutationTestRun:
        effective_total = max(total_mutants - equivalent_mutants, 1)
        survived = max(total_mutants - killed_mutants - equivalent_mutants, 0)
        score = round((killed_mutants / effective_total) * 100.0, 2)
        run = MutationTestRun(
            target_module=target_module,
            target_function=target_function,
            total_mutants=total_mutants,
            killed_mutants=killed_mutants,
            survived_mutants=survived,
            equivalent_mutants=equivalent_mutants,
            mutation_score_pct=score,
            surviving_details=surviving_details or [],
        )
        db.add(run)
        await db.flush()
        await db.refresh(run)
        return run

    @staticmethod
    async def execute_shadow_comparison(
        db: AsyncSession,
        mode: str,
        candidate_version: str,
        production_version: str,
        input_snapshot_id: str,
        production_output: Dict[str, float],
        candidate_output: Dict[str, float],
        tolerance: float = 1e-4,
    ) -> ShadowRunExecution:
        """Execute read-only shadow comparison; always labeled non-production."""
        if set(production_output.keys()) != set(candidate_output.keys()):
            discrepancy = "MATERIAL_DIFFERENCE"
        else:
            max_rel = 0.0
            exact = True
            for k, prod_v in production_output.items():
                cand_v = candidate_output[k]
                if prod_v != cand_v:
                    exact = False
                rel = abs(cand_v - prod_v) / max(abs(prod_v), 1e-12)
                if rel > max_rel:
                    max_rel = rel
            if exact:
                discrepancy = "EXACT_MATCH"
            elif max_rel <= tolerance:
                discrepancy = "WITHIN_TOLERANCE"
            else:
                discrepancy = "MATERIAL_DIFFERENCE"

        rec = ShadowRunExecution(
            mode=mode.upper(),
            candidate_version=candidate_version,
            production_version=production_version,
            input_snapshot_id=input_snapshot_id,
            production_output=production_output,
            candidate_output=candidate_output,
            discrepancy_class=discrepancy,
            is_non_production=True,
            approved_for_promotion=False,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec
