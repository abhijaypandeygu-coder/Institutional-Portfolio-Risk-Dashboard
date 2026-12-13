"""M26.06-M26.08 ABAC Policy Engine, Separation of Duties & Privileged Break-Glass Access."""
import uuid
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Set
from sqlalchemy import Boolean, DateTime, Integer, JSON, String, Text, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class PolicyDecision(str, Enum):
    PERMIT = "PERMIT"
    DENY = "DENY"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    INDETERMINATE = "INDETERMINATE"


class AbacPolicy(Base):
    """M26.06 Attribute-Based Access Control Policy."""
    __tablename__ = "m26_abac_policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    policy_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"ABAC_{uuid.uuid4().hex[:8].upper()}"
    )
    policy_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    effect: Mapped[str] = mapped_column(String(16), default=PolicyDecision.PERMIT.value, nullable=False)
    require_mfa: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    enforce_portfolio_scope: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    allowed_roles: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    denied_classifications: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class SodConflictRule(Base):
    """M26.07 Incompatible Permission / Responsibility Separation-of-Duties Rule."""
    __tablename__ = "m26_sod_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"SOD_{uuid.uuid4().hex[:8].upper()}"
    )
    rule_name: Mapped[str] = mapped_column(String(128), nullable=False)
    permission_a: Mapped[str] = mapped_column(String(64), nullable=False)
    permission_b: Mapped[str] = mapped_column(String(64), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class PrivilegedAccessRequest(Base):
    """M26.08 Time-Limited Privileged & Break-Glass Access Request."""
    __tablename__ = "m26_privileged_access_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"PRIV_{uuid.uuid4().hex[:10].upper()}"
    )
    requester_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    target_role_or_scope: Mapped[str] = mapped_column(String(128), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    is_break_glass: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False)
    approved_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    retrospective_review_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class AbacAndSodService:
    """Default-deny ABAC policy evaluator, permission-based SOD checker, and break-glass controller."""

    @staticmethod
    async def create_abac_policy(
        db: AsyncSession,
        policy_code: str,
        resource_type: str,
        action: str,
        allowed_roles: List[str],
        effect: PolicyDecision = PolicyDecision.PERMIT,
        require_mfa: bool = False,
        enforce_portfolio_scope: bool = True,
        denied_classifications: Optional[List[str]] = None,
    ) -> AbacPolicy:
        pol = AbacPolicy(
            policy_code=policy_code.upper(),
            resource_type=resource_type.upper(),
            action=action.upper(),
            effect=effect.value,
            require_mfa=require_mfa,
            enforce_portfolio_scope=enforce_portfolio_scope,
            allowed_roles=[r.upper() for r in allowed_roles],
            denied_classifications=[c.upper() for c in (denied_classifications or [])],
        )
        db.add(pol)
        await db.flush()
        await db.refresh(pol)
        return pol

    @staticmethod
    async def evaluate_access(
        db: AsyncSession,
        subject_status: str,
        subject_roles: List[str],
        mfa_verified: bool,
        assigned_portfolios: List[str],
        resource_type: str,
        action: str,
        portfolio_id: Optional[str] = None,
        data_classification: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Default-deny ABAC evaluation.
        Returns PERMIT only if an active policy explicitly permits and all contextual checks pass.
        """
        if subject_status.upper() != "ACTIVE":
            return {
                "allowed": False,
                "decision": PolicyDecision.DENY.value,
                "reason": f"Subject account is not ACTIVE ({subject_status}).",
            }

        policies = list(
            (
                await db.execute(
                    select(AbacPolicy).where(
                        AbacPolicy.resource_type == resource_type.upper(),
                        AbacPolicy.action == action.upper(),
                        AbacPolicy.is_active == True,  # noqa: E712
                    )
                )
            )
            .scalars()
            .all()
        )
        if not policies:
            return {
                "allowed": False,
                "decision": PolicyDecision.NOT_APPLICABLE.value,
                "reason": "Default-deny: no matching ABAC policy found.",
            }

        subj_roles_upper = {r.upper() for r in subject_roles}
        for pol in policies:
            if pol.allowed_roles and not (subj_roles_upper & set(pol.allowed_roles)):
                continue
            if pol.require_mfa and not mfa_verified:
                return {
                    "allowed": False,
                    "decision": PolicyDecision.DENY.value,
                    "matched_policy": pol.policy_code,
                    "reason": "MFA assurance required by policy.",
                }
            if pol.enforce_portfolio_scope and portfolio_id is not None:
                if portfolio_id not in assigned_portfolios:
                    return {
                        "allowed": False,
                        "decision": PolicyDecision.DENY.value,
                        "matched_policy": pol.policy_code,
                        "reason": f"Portfolio {portfolio_id} outside user's authorized scope.",
                    }
            if data_classification and data_classification.upper() in pol.denied_classifications:
                return {
                    "allowed": False,
                    "decision": PolicyDecision.DENY.value,
                    "matched_policy": pol.policy_code,
                    "reason": f"Data classification {data_classification} restricted for {action}.",
                }
            if pol.effect == PolicyDecision.DENY.value:
                return {
                    "allowed": False,
                    "decision": PolicyDecision.DENY.value,
                    "matched_policy": pol.policy_code,
                    "reason": "Explicit DENY policy matched.",
                }
            return {
                "allowed": True,
                "decision": PolicyDecision.PERMIT.value,
                "matched_policy": pol.policy_code,
                "reason": "Permitted by ABAC policy.",
            }

        return {
            "allowed": False,
            "decision": PolicyDecision.DENY.value,
            "reason": "Default-deny: subject roles do not satisfy any matching policy.",
        }

    @staticmethod
    async def register_sod_rule(
        db: AsyncSession, rule_name: str, permission_a: str, permission_b: str, rationale: str
    ) -> SodConflictRule:
        rule = SodConflictRule(
            rule_name=rule_name,
            permission_a=permission_a.lower(),
            permission_b=permission_b.lower(),
            rationale=rationale,
        )
        db.add(rule)
        await db.flush()
        await db.refresh(rule)
        return rule

    @staticmethod
    async def check_permission_conflicts(
        db: AsyncSession, permissions: List[str]
    ) -> List[Dict[str, str]]:
        """Evaluate actual permissions (not merely role names) against SOD conflict rules."""
        perm_set: Set[str] = {p.lower() for p in permissions}
        rules = list(
            (await db.execute(select(SodConflictRule).where(SodConflictRule.is_active == True)))  # noqa: E712
            .scalars()
            .all()
        )
        conflicts: List[Dict[str, str]] = []
        for r in rules:
            if r.permission_a in perm_set and r.permission_b in perm_set:
                conflicts.append({
                    "rule_id": r.rule_id,
                    "rule_name": r.rule_name,
                    "conflicting_permissions": f"{r.permission_a} + {r.permission_b}",
                    "rationale": r.rationale,
                })
        return conflicts

    @staticmethod
    async def request_privileged_access(
        db: AsyncSession,
        requester_id: str,
        target_role_or_scope: str,
        reason: str,
        is_break_glass: bool = False,
        duration_minutes: int = 60,
    ) -> PrivilegedAccessRequest:
        if duration_minutes > 480:
            raise ValueError("Privileged access duration cannot exceed 480 minutes (8 hours).")
        now = datetime.now(timezone.utc)
        req = PrivilegedAccessRequest(
            requester_id=requester_id,
            target_role_or_scope=target_role_or_scope,
            reason=reason,
            is_break_glass=is_break_glass,
            duration_minutes=duration_minutes,
            status="ACTIVE_BREAK_GLASS" if is_break_glass else "PENDING",
            expires_at=(now + timedelta(minutes=duration_minutes)) if is_break_glass else None,
            retrospective_review_required=is_break_glass,
        )
        db.add(req)
        await db.flush()
        await db.refresh(req)
        return req

    @staticmethod
    async def approve_privileged_access(
        db: AsyncSession, request_id: str, approver_id: str
    ) -> PrivilegedAccessRequest:
        req = (
            await db.execute(
                select(PrivilegedAccessRequest).where(
                    PrivilegedAccessRequest.request_id == request_id
                )
            )
        ).scalar_one()
        if approver_id == req.requester_id:
            raise ValueError("Separation of duties: requester cannot approve their own privilege escalation.")
        req.approved_by = approver_id
        req.status = "ACTIVE"
        req.expires_at = datetime.now(timezone.utc) + timedelta(minutes=req.duration_minutes)
        await db.flush()
        await db.refresh(req)
        return req
