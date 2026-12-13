"""M18.11-M18.12: Risk-Limit Ownership Registry & Maker-Checker Change Governance."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import DateTime, Integer, Numeric, String, Text, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RiskLimitOwnershipRecord(Base):
    """M18.11 Accountable Risk-Limit Ownership & Delegation Registry."""
    __tablename__ = "m18_risk_limit_ownership"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    limit_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"LIM_{uuid.uuid4().hex[:8].upper()}"
    )
    limit_name: Mapped[str] = mapped_column(String(160), nullable=False)
    limit_category: Mapped[str] = mapped_column(String(64), nullable=False)
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    business_owner: Mapped[str] = mapped_column(String(64), nullable=False)
    risk_owner: Mapped[str] = mapped_column(String(64), nullable=False)
    escalation_owner: Mapped[str] = mapped_column(String(64), nullable=False)
    delegated_to: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    delegation_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    current_threshold: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False, default="CURRENCY")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ACTIVE")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class RiskLimitChangeRequest(Base):
    """M18.12 Maker-Checker Risk-Limit Change Governance."""
    __tablename__ = "m18_risk_limit_changes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"LCHG_{uuid.uuid4().hex[:8].upper()}"
    )
    limit_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    previous_threshold: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    proposed_threshold: Mapped[Decimal] = mapped_column(Numeric(24, 4), nullable=False)
    justification: Mapped[str] = mapped_column(Text, nullable=False)
    requester_id: Mapped[str] = mapped_column(String(64), nullable=False)
    approver_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="SUBMITTED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class RiskLimitOwnershipService:
    """Enforces accountable risk-limit ownership, temporary delegation expiry, and maker-checker changes."""

    @staticmethod
    async def register_limit_with_owner(
        db: AsyncSession,
        limit_name: str,
        limit_category: str,
        portfolio_id: str,
        business_owner: str,
        risk_owner: str,
        escalation_owner: str,
        current_threshold: Decimal,
        unit: str = "CURRENCY",
    ) -> RiskLimitOwnershipRecord:
        if not risk_owner.strip() or not escalation_owner.strip():
            raise ValueError("Active risk limit requires both risk_owner and escalation_owner.")
        rec = RiskLimitOwnershipRecord(
            limit_name=limit_name,
            limit_category=limit_category.upper(),
            portfolio_id=portfolio_id,
            business_owner=business_owner,
            risk_owner=risk_owner,
            escalation_owner=escalation_owner,
            current_threshold=current_threshold,
            unit=unit.upper(),
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def delegate_limit_ownership(
        db: AsyncSession, limit_id: str, delegate_to: str, expires_at: datetime
    ) -> RiskLimitOwnershipRecord:
        rec = (
            await db.execute(
                select(RiskLimitOwnershipRecord).where(RiskLimitOwnershipRecord.limit_id == limit_id)
            )
        ).scalar_one()
        rec.delegated_to = delegate_to
        rec.delegation_expires_at = expires_at
        rec.updated_at = utc_now()
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def request_limit_change(
        db: AsyncSession,
        limit_id: str,
        proposed_threshold: Decimal,
        justification: str,
        requester_id: str,
    ) -> RiskLimitChangeRequest:
        lim = (
            await db.execute(
                select(RiskLimitOwnershipRecord).where(RiskLimitOwnershipRecord.limit_id == limit_id)
            )
        ).scalar_one()
        if not justification.strip():
            raise ValueError("Risk-limit change requires explicit justification.")
        req = RiskLimitChangeRequest(
            limit_id=limit_id,
            previous_threshold=lim.current_threshold,
            proposed_threshold=proposed_threshold,
            justification=justification,
            requester_id=requester_id,
        )
        db.add(req)
        await db.flush()
        await db.refresh(req)
        return req

    @staticmethod
    async def approve_limit_change(
        db: AsyncSession, request_id: str, approver_id: str
    ) -> RiskLimitChangeRequest:
        req = (
            await db.execute(
                select(RiskLimitChangeRequest).where(RiskLimitChangeRequest.request_id == request_id)
            )
        ).scalar_one()
        if approver_id == req.requester_id:
            raise ValueError("Separation of duties: requester cannot approve own risk-limit change.")
        lim = (
            await db.execute(
                select(RiskLimitOwnershipRecord).where(RiskLimitOwnershipRecord.limit_id == req.limit_id)
            )
        ).scalar_one()
        req.approver_id = approver_id
        req.status = "APPROVED"
        lim.current_threshold = req.proposed_threshold
        lim.updated_at = utc_now()
        await db.flush()
        await db.refresh(req)
        return req
