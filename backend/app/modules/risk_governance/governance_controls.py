"""M21.05, M21.07 & M21.08: Model-Risk Escalation, Periodic Reapproval & Defined Fallback Behavior."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, Date, DateTime, Integer, String, Text, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ModelRiskIssue(Base):
    """M21.05 Model-Risk Issue & Escalation Record."""
    __tablename__ = "m21_model_risk_issues"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    issue_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"MRI_{uuid.uuid4().hex[:8].upper()}"
    )
    model_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False)
    origin: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False)  # LOW, MODERATE, HIGH, CRITICAL
    description: Mapped[str] = mapped_column(Text, nullable=False)
    assigned_owner: Mapped[str] = mapped_column(String(64), nullable=False)
    remediation_action: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    risk_restriction_applied: Mapped[str] = mapped_column(
        String(32), nullable=False, default="NONE"
    )  # NONE, RESTRICTED, SUSPENDED
    accepted_risk_justification: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="OPEN"
    )  # OPEN, REMEDIATION_IN_PROGRESS, ACCEPTED_RISK, CLOSED
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ModelReviewSchedule(Base):
    """M21.07 Periodic Model Reapproval & Overdue Governance."""
    __tablename__ = "m21_model_review_schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    schedule_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"REV_{uuid.uuid4().hex[:8].upper()}"
    )
    model_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    risk_tier: Mapped[str] = mapped_column(String(32), nullable=False)  # HIGH, MEDIUM, LOW
    review_frequency_days: Mapped[int] = mapped_column(Integer, nullable=False)
    last_review_date: Mapped[date] = mapped_column(Date, nullable=False)
    next_review_date: Mapped[date] = mapped_column(Date, nullable=False)
    assigned_reviewer: Mapped[str] = mapped_column(String(64), nullable=False)
    reapproval_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="CURRENT"
    )  # CURRENT, OVERDUE, REAPPROVED, SUSPENDED


class ModelFallbackPolicy(Base):
    """M21.08 Governed Fallback Policy Registry."""
    __tablename__ = "m21_fallback_policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    policy_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"FBP_{uuid.uuid4().hex[:8].upper()}"
    )
    model_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    trigger_condition: Mapped[str] = mapped_column(String(64), nullable=False)
    fallback_type: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # APPROVED_ALTERNATIVE, SIMPLER_METHOD, LAST_KNOWN_GOOD, BLOCKED
    alternative_model_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    max_staleness_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    approval_status: Mapped[str] = mapped_column(String(32), nullable=False, default="APPROVED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ModelFallbackEvent(Base):
    """M21.08 Fallback Execution & Controlled Recovery Record."""
    __tablename__ = "m21_fallback_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"FBE_{uuid.uuid4().hex[:8].upper()}"
    )
    model_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    policy_id: Mapped[str] = mapped_column(String(64), nullable=False)
    trigger_reason: Mapped[str] = mapped_column(Text, nullable=False)
    result_state: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # FALLBACK_ACTIVE, STALE, BLOCKED, RECOVERED
    is_prior_lkg: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    lkg_age_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    recovery_approved_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    activated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    recovered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class RiskModelGovernanceControlsService:
    """Executes M21.05 escalation, M21.07 reapproval, and M21.08 fallback/recovery rules."""

    @staticmethod
    async def raise_model_issue(
        db: AsyncSession,
        model_id: str,
        model_version: str,
        origin: str,
        severity: str,
        description: str,
        assigned_owner: str,
    ) -> ModelRiskIssue:
        sev = severity.upper()
        restriction = "SUSPENDED" if sev == "CRITICAL" else ("RESTRICTED" if sev == "HIGH" else "NONE")
        issue = ModelRiskIssue(
            model_id=model_id,
            model_version=model_version,
            origin=origin.upper(),
            severity=sev,
            description=description,
            assigned_owner=assigned_owner,
            risk_restriction_applied=restriction,
        )
        db.add(issue)
        await db.flush()
        await db.refresh(issue)
        return issue

    @staticmethod
    async def resolve_model_issue(
        db: AsyncSession,
        issue_id: str,
        outcome_status: str,
        remediation_action: Optional[str] = None,
        accepted_risk_justification: Optional[str] = None,
    ) -> ModelRiskIssue:
        issue = (
            await db.execute(select(ModelRiskIssue).where(ModelRiskIssue.issue_id == issue_id))
        ).scalar_one()
        st = outcome_status.upper()
        if st == "ACCEPTED_RISK" and not (accepted_risk_justification and accepted_risk_justification.strip()):
            raise ValueError("ACCEPTED_RISK requires explicit justification.")
        issue.status = st
        issue.remediation_action = remediation_action
        issue.accepted_risk_justification = accepted_risk_justification
        await db.flush()
        await db.refresh(issue)
        return issue

    @staticmethod
    async def schedule_periodic_review(
        db: AsyncSession,
        model_id: str,
        risk_tier: str,
        review_frequency_days: int,
        last_review_date: date,
        next_review_date: date,
        assigned_reviewer: str,
    ) -> ModelReviewSchedule:
        sched = ModelReviewSchedule(
            model_id=model_id,
            risk_tier=risk_tier.upper(),
            review_frequency_days=review_frequency_days,
            last_review_date=last_review_date,
            next_review_date=next_review_date,
            assigned_reviewer=assigned_reviewer,
        )
        db.add(sched)
        await db.flush()
        await db.refresh(sched)
        return sched

    @staticmethod
    async def evaluate_overdue_reviews(db: AsyncSession, as_of_date: date) -> List[ModelReviewSchedule]:
        rows = (await db.execute(select(ModelReviewSchedule))).scalars().all()
        overdue: List[ModelReviewSchedule] = []
        for r in rows:
            if as_of_date > r.next_review_date and r.reapproval_status == "CURRENT":
                r.reapproval_status = "OVERDUE"
                overdue.append(r)
        await db.flush()
        return overdue

    @staticmethod
    async def register_fallback_policy(
        db: AsyncSession,
        model_id: str,
        trigger_condition: str,
        fallback_type: str,
        alternative_model_id: Optional[str] = None,
        max_staleness_minutes: int = 60,
        approval_status: str = "APPROVED",
    ) -> ModelFallbackPolicy:
        pol = ModelFallbackPolicy(
            model_id=model_id,
            trigger_condition=trigger_condition.upper(),
            fallback_type=fallback_type.upper(),
            alternative_model_id=alternative_model_id,
            max_staleness_minutes=max_staleness_minutes,
            approval_status=approval_status.upper(),
        )
        db.add(pol)
        await db.flush()
        await db.refresh(pol)
        return pol

    @staticmethod
    async def activate_fallback(
        db: AsyncSession,
        policy_id: str,
        trigger_reason: str,
        lkg_age_minutes: Optional[int] = None,
    ) -> ModelFallbackEvent:
        pol = (
            await db.execute(
                select(ModelFallbackPolicy).where(ModelFallbackPolicy.policy_id == policy_id)
            )
        ).scalar_one()
        if pol.approval_status != "APPROVED":
            raise ValueError("Cannot activate an unapproved fallback policy.")

        is_lkg = pol.fallback_type == "LAST_KNOWN_GOOD"
        if is_lkg:
            if lkg_age_minutes is None or lkg_age_minutes > pol.max_staleness_minutes:
                state = "BLOCKED"
            else:
                state = "STALE"
        elif pol.fallback_type == "BLOCKED":
            state = "BLOCKED"
        else:
            state = "FALLBACK_ACTIVE"

        evt = ModelFallbackEvent(
            model_id=pol.model_id,
            policy_id=pol.policy_id,
            trigger_reason=trigger_reason,
            result_state=state,
            is_prior_lkg=is_lkg,
            lkg_age_minutes=lkg_age_minutes,
        )
        db.add(evt)
        await db.flush()
        await db.refresh(evt)
        return evt

    @staticmethod
    async def recover_from_fallback(
        db: AsyncSession, event_id: str, recovery_approved_by: str, verification_passed: bool
    ) -> ModelFallbackEvent:
        if not verification_passed:
            raise ValueError("Cannot recover model from fallback until verification checks pass.")
        evt = (
            await db.execute(select(ModelFallbackEvent).where(ModelFallbackEvent.event_id == event_id))
        ).scalar_one()
        evt.result_state = "RECOVERED"
        evt.recovery_approved_by = recovery_approved_by
        evt.recovered_at = utc_now()
        await db.flush()
        await db.refresh(evt)
        return evt
