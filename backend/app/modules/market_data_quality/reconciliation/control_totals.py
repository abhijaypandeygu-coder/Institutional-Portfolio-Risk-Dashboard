"""M03.01-M03.09: Control Totals, Roll-Forwards, NAV/P&L Bridges, Exception Routing & Sign-Off."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, Date, DateTime, Integer, Numeric, String, Text, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ReconciliationControlDefinition(Base):
    """M03.01 Versioned Reconciliation Control Registry."""
    __tablename__ = "m03_recon_controls"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    control_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"RCTL_{uuid.uuid4().hex[:8].upper()}"
    )
    control_name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    source_module: Mapped[str] = mapped_column(String(32), nullable=False)
    target_module: Mapped[str] = mapped_column(String(32), nullable=False)
    abs_tolerance: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False, default=Decimal("0.01"))
    rel_tolerance_pct: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False, default=Decimal("0.01"))
    owner: Mapped[str] = mapped_column(String(64), nullable=False)
    reviewer: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ACTIVE")


class ReconciliationControlTotalResult(Base):
    """M03.02-M03.07 Persisted Expected-vs-Actual Control Total & Bridge Result."""
    __tablename__ = "m03_control_total_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"CTOT_{uuid.uuid4().hex[:8].upper()}"
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    expected_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 6), nullable=True)
    actual_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 6), nullable=True)
    difference: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 6), nullable=True)
    tolerance: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    is_timing_difference: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # MATCHED, MATCHED_WITHIN_TOLERANCE, BREAK, TIMING_DIFFERENCE, MISSING_DATA
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ReconciliationExceptionTicket(Base):
    """M03.08 Automatically Routed Reconciliation Exception."""
    __tablename__ = "m03_recon_exceptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    exception_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"REXC_{uuid.uuid4().hex[:8].upper()}"
    )
    run_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False)
    routed_module: Mapped[str] = mapped_column(String(32), nullable=False)
    assigned_owner: Mapped[str] = mapped_column(String(64), nullable=False)
    diagnostic_hypothesis: Mapped[str] = mapped_column(Text, nullable=False)
    difference: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 6), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="OPEN"
    )  # OPEN, ASSIGNED, ACCEPTED_RISK, RESOLVED, CLOSED
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ReconciliationSignoffRecord(Base):
    """M03.09 Reconciliation Review, Sign-Off & Period Closure Record."""
    __tablename__ = "m03_recon_signoffs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    signoff_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"RSGN_{uuid.uuid4().hex[:8].upper()}"
    )
    run_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False)
    period_label: Mapped[str] = mapped_column(String(64), nullable=False)
    reviewer_id: Mapped[str] = mapped_column(String(64), nullable=False)
    approver_id: Mapped[str] = mapped_column(String(64), nullable=False)
    decision: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # APPROVED, APPROVED_WITH_EXCEPTIONS, REJECTED
    conditions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    period_closed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    signed_off_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ControlTotalsService:
    """Executes roll-forwards, NAV/P&L bridges, source-to-calc checks, routing, and sign-off."""

    ROUTING_MAP = {
        "TRADE": "M08",
        "POSITION": "M08",
        "CASH": "M08",
        "NAV": "M08/M09",
        "PNL": "M08/M10",
        "VALUATION": "M09",
        "EXPOSURE": "M11",
        "LIMIT": "M18",
        "SOURCE_TO_CALC": "M20",
    }

    @classmethod
    async def _evaluate_and_route(
        cls,
        db: AsyncSession,
        category: str,
        portfolio_id: str,
        currency: str,
        expected: Optional[Decimal],
        actual: Optional[Decimal],
        tolerance: Decimal,
        is_timing_difference: bool = False,
        owner: str = "ops-recon",
    ) -> ReconciliationControlTotalResult:
        if expected is None or actual is None:
            status = "MISSING_DATA"
            diff = None
        else:
            diff = actual - expected
            if is_timing_difference and abs(diff) > tolerance:
                status = "TIMING_DIFFERENCE"
            elif diff == Decimal("0"):
                status = "MATCHED"
            elif abs(diff) <= tolerance:
                status = "MATCHED_WITHIN_TOLERANCE"
            else:
                status = "BREAK"

        rec = ReconciliationControlTotalResult(
            category=category.upper(),
            portfolio_id=portfolio_id,
            currency=currency.upper(),
            expected_value=expected,
            actual_value=actual,
            difference=diff,
            tolerance=tolerance,
            is_timing_difference=is_timing_difference,
            status=status,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)

        if status in {"BREAK", "MISSING_DATA"}:
            routed_mod = cls.ROUTING_MAP.get(category.upper(), "M03")
            db.add(
                ReconciliationExceptionTicket(
                    run_id=rec.run_id,
                    category=category.upper(),
                    severity="HIGH" if status == "BREAK" else "CRITICAL",
                    routed_module=routed_mod,
                    assigned_owner=owner,
                    diagnostic_hypothesis=f"Hypothesis: {category.upper()} variance or missing input detected; requires {routed_mod} investigation.",
                    difference=diff,
                )
            )
            await db.flush()
        return rec

    @classmethod
    async def reconcile_position_rollforward(
        cls,
        db: AsyncSession,
        portfolio_id: str,
        opening_qty: Decimal,
        buys_qty: Decimal,
        sells_qty: Decimal,
        corporate_actions_qty: Decimal,
        transfers_qty: Decimal,
        actual_closing_qty: Optional[Decimal],
        tolerance: Decimal = Decimal("0"),
        is_timing_difference: bool = False,
    ) -> ReconciliationControlTotalResult:
        expected = opening_qty + buys_qty - sells_qty + corporate_actions_qty + transfers_qty
        return await cls._evaluate_and_route(
            db,
            category="POSITION",
            portfolio_id=portfolio_id,
            currency="QTY",
            expected=expected,
            actual=actual_closing_qty,
            tolerance=tolerance,
            is_timing_difference=is_timing_difference,
        )

    @classmethod
    async def reconcile_cash_rollforward(
        cls,
        db: AsyncSession,
        portfolio_id: str,
        currency: str,
        opening_cash: Decimal,
        deposits: Decimal,
        withdrawals: Decimal,
        sale_proceeds: Decimal,
        purchase_payments: Decimal,
        income: Decimal,
        fees: Decimal,
        fx_movements: Decimal,
        actual_closing_cash: Optional[Decimal],
        tolerance: Decimal = Decimal("0.01"),
    ) -> ReconciliationControlTotalResult:
        expected = (
            opening_cash + deposits - withdrawals + sale_proceeds - purchase_payments + income - fees + fx_movements
        )
        return await cls._evaluate_and_route(
            db,
            category="CASH",
            portfolio_id=portfolio_id,
            currency=currency,
            expected=expected,
            actual=actual_closing_cash,
            tolerance=tolerance,
        )

    @classmethod
    async def reconcile_nav_bridge(
        cls,
        db: AsyncSession,
        portfolio_id: str,
        currency: str,
        opening_nav: Decimal,
        contributions: Decimal,
        withdrawals: Decimal,
        realized_pnl: Decimal,
        unrealized_pnl: Decimal,
        income: Decimal,
        fees: Decimal,
        fx_impact: Decimal,
        actual_closing_nav: Optional[Decimal],
        tolerance: Decimal = Decimal("1.00"),
    ) -> ReconciliationControlTotalResult:
        expected = (
            opening_nav + contributions - withdrawals + realized_pnl + unrealized_pnl + income - fees + fx_impact
        )
        return await cls._evaluate_and_route(
            db,
            category="NAV",
            portfolio_id=portfolio_id,
            currency=currency,
            expected=expected,
            actual=actual_closing_nav,
            tolerance=tolerance,
        )

    @classmethod
    async def reconcile_source_to_calculation(
        cls,
        db: AsyncSession,
        portfolio_id: str,
        input_count: int,
        rejected_count: int,
        processed_count: int,
        excluded_count: int,
    ) -> Dict[str, Any]:
        expected_eligible = input_count - rejected_count
        actual_accounted = processed_count + excluded_count
        complete = expected_eligible == actual_accounted
        if not complete:
            await cls._evaluate_and_route(
                db,
                category="SOURCE_TO_CALC",
                portfolio_id=portfolio_id,
                currency="CNT",
                expected=Decimal(expected_eligible),
                actual=Decimal(actual_accounted),
                tolerance=Decimal("0"),
            )
        return {
            "portfolio_id": portfolio_id,
            "expected_eligible": expected_eligible,
            "actual_accounted": actual_accounted,
            "complete": complete,
        }

    @staticmethod
    async def signoff_reconciliation(
        db: AsyncSession,
        run_id: str,
        portfolio_id: str,
        period_label: str,
        reviewer_id: str,
        approver_id: str,
        decision: str,
        conditions: Optional[str] = None,
        close_period: bool = False,
    ) -> ReconciliationSignoffRecord:
        if reviewer_id == approver_id:
            raise ValueError("Separation of duties: reviewer cannot sign off as independent approver.")
        run = (
            await db.execute(
                select(ReconciliationControlTotalResult).where(
                    ReconciliationControlTotalResult.run_id == run_id
                )
            )
        ).scalar_one()
        if run.status == "MISSING_DATA":
            raise ValueError("Cannot sign off a reconciliation with MISSING_DATA.")

        open_critical = (
            await db.execute(
                select(ReconciliationExceptionTicket).where(
                    ReconciliationExceptionTicket.run_id == run_id,
                    ReconciliationExceptionTicket.severity == "CRITICAL",
                    ReconciliationExceptionTicket.status == "OPEN",
                )
            )
        ).scalars().all()
        if open_critical and decision.upper() == "APPROVED":
            raise ValueError("Cannot unconditionally APPROVE while CRITICAL exceptions remain OPEN.")

        rec = ReconciliationSignoffRecord(
            run_id=run_id,
            portfolio_id=portfolio_id,
            period_label=period_label,
            reviewer_id=reviewer_id,
            approver_id=approver_id,
            decision=decision.upper(),
            conditions=conditions,
            period_closed=close_period,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec
