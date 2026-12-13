"""M22 Institutional Control Registry, Effectiveness Monitoring & Emergency Controls."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import DateTime, Integer, JSON, String, Text, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class InstitutionalControl(Base):
    """M22 Institutional Control Registry with accountable ownership."""
    __tablename__ = "m22_institutional_controls"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    control_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"CTL_{uuid.uuid4().hex[:8].upper()}"
    )
    control_name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    owning_module: Mapped[str] = mapped_column(String(32), nullable=False)
    control_owner: Mapped[str] = mapped_column(String(64), nullable=False)
    responsible_role: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="HIGH")
    review_frequency: Mapped[str] = mapped_column(String(32), nullable=False, default="MONTHLY")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ACTIVE")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ControlExecutionAndDeficiency(Base):
    """M22.09 Control Execution, Deficiency & Verified Remediation Record."""
    __tablename__ = "m22_control_executions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    execution_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"CEXEC_{uuid.uuid4().hex[:8].upper()}"
    )
    control_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)  # EFFECTIVE, EFFECTIVE_WITH_EXCEPTION, FAILED
    evidence_ref: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    deficiency_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="NONE"
    )  # NONE, OPEN, REMEDIATION_PLANNED, VERIFIED_CLOSED
    remediation_plan: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verified_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class EmergencyControlActivation(Base):
    """M22.07 Controlled Emergency Procedure & Break-Glass Activation."""
    __tablename__ = "m22_emergency_activations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    activation_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"EMG_{uuid.uuid4().hex[:8].upper()}"
    )
    procedure_name: Mapped[str] = mapped_column(String(128), nullable=False)
    trigger_reason: Mapped[str] = mapped_column(Text, nullable=False)
    affected_scope: Mapped[str] = mapped_column(String(128), nullable=False)
    initiator_id: Mapped[str] = mapped_column(String(64), nullable=False)
    approver_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="REQUESTED"
    )  # REQUESTED, ACTIVE, EXPIRED, CLOSED
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    post_event_reviewer_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    retrospective_review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class InstitutionalControlService:
    """Manages control registry, deficiency verification, and time-limited emergency activations."""

    @staticmethod
    async def register_control(
        db: AsyncSession,
        control_name: str,
        category: str,
        owning_module: str,
        control_owner: str,
        responsible_role: str,
        severity: str = "HIGH",
        review_frequency: str = "MONTHLY",
    ) -> InstitutionalControl:
        if not control_owner.strip() or control_owner.lower() in {"admin", "administrator"}:
            raise ValueError("Controls must have an explicit accountable owner, not a generic administrator.")
        ctl = InstitutionalControl(
            control_name=control_name,
            category=category.upper(),
            owning_module=owning_module.upper(),
            control_owner=control_owner,
            responsible_role=responsible_role,
            severity=severity.upper(),
            review_frequency=review_frequency.upper(),
        )
        db.add(ctl)
        await db.flush()
        await db.refresh(ctl)
        return ctl

    @staticmethod
    async def record_control_execution(
        db: AsyncSession,
        control_id: str,
        outcome: str,
        evidence_ref: Optional[str] = None,
        remediation_plan: Optional[str] = None,
    ) -> ControlExecutionAndDeficiency:
        out = outcome.upper()
        if out == "EFFECTIVE" and not (evidence_ref and evidence_ref.strip()):
            raise ValueError("Control cannot be marked EFFECTIVE without an evidence_ref.")
        rec = ControlExecutionAndDeficiency(
            control_id=control_id,
            outcome=out,
            evidence_ref=evidence_ref,
            deficiency_status="OPEN" if out == "FAILED" else "NONE",
            remediation_plan=remediation_plan,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def verify_deficiency_remediation(
        db: AsyncSession, execution_id: str, verifier_id: str, evidence_ref: str
    ) -> ControlExecutionAndDeficiency:
        rec = (
            await db.execute(
                select(ControlExecutionAndDeficiency).where(
                    ControlExecutionAndDeficiency.execution_id == execution_id
                )
            )
        ).scalar_one()
        if not evidence_ref.strip():
            raise ValueError("Verification of remediation requires evidence_ref.")
        rec.deficiency_status = "VERIFIED_CLOSED"
        rec.outcome = "EFFECTIVE"
        rec.verified_by = verifier_id
        rec.evidence_ref = evidence_ref
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def request_emergency_activation(
        db: AsyncSession,
        procedure_name: str,
        trigger_reason: str,
        affected_scope: str,
        initiator_id: str,
        expires_at: datetime,
    ) -> EmergencyControlActivation:
        if affected_scope.strip().lower() in {"*", "all", "global"}:
            raise ValueError("Emergency break-glass must be narrowly scoped, never global.")
        rec = EmergencyControlActivation(
            procedure_name=procedure_name,
            trigger_reason=trigger_reason,
            affected_scope=affected_scope,
            initiator_id=initiator_id,
            expires_at=expires_at,
            status="REQUESTED",
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def approve_emergency_activation(
        db: AsyncSession, activation_id: str, approver_id: str, now_utc: Optional[datetime] = None
    ) -> EmergencyControlActivation:
        rec = (
            await db.execute(
                select(EmergencyControlActivation).where(
                    EmergencyControlActivation.activation_id == activation_id
                )
            )
        ).scalar_one()
        if approver_id == rec.initiator_id:
            raise ValueError("Separation of duties: initiator cannot approve own emergency activation.")
        curr = now_utc or utc_now()
        exp = rec.expires_at if rec.expires_at.tzinfo else rec.expires_at.replace(tzinfo=timezone.utc)
        if curr >= exp:
            rec.status = "EXPIRED"
            await db.flush()
            raise ValueError("Emergency activation expired.")
        rec.approver_id = approver_id
        rec.status = "ACTIVE"
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def close_emergency_with_review(
        db: AsyncSession, activation_id: str, reviewer_id: str, notes: str
    ) -> EmergencyControlActivation:
        rec = (
            await db.execute(
                select(EmergencyControlActivation).where(
                    EmergencyControlActivation.activation_id == activation_id
                )
            )
        ).scalar_one()
        if reviewer_id == rec.initiator_id:
            raise ValueError("Retrospective reviewer must be independent of emergency initiator.")
        if not notes.strip():
            raise ValueError("Retrospective review notes are required before emergency closure.")
        rec.post_event_reviewer_id = reviewer_id
        rec.retrospective_review_notes = notes
        rec.status = "CLOSED"
        await db.flush()
        await db.refresh(rec)
        return rec
