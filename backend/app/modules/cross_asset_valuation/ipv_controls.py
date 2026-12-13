"""M09.01-M09.09: Price Source Registry, Independence, Outlier/Stale Detection, Overrides & Cutoffs."""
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


class PriceSourceRegistry(Base):
    """M09.01 Price Source Registry with explicit Independence & Upstream Dependency tracking."""
    __tablename__ = "m09_price_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    provider_name: Mapped[str] = mapped_column(String(128), nullable=False)
    source_type: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # EXCHANGE_OFFICIAL, VENDOR, BROKER_QUOTE, EVALUATED, INTERNAL_MODEL
    independence_class: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # INDEPENDENT_EXCHANGE, INDEPENDENT_VENDOR, SAME_UPSTREAM_FEED, INTERNAL_MODEL
    upstream_dependency: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    priority_rank: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    approval_status: Mapped[str] = mapped_column(String(32), nullable=False, default="APPROVED")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class PriceAnomalyEvent(Base):
    """M09.05-M09.06 Outlier & Stale-Price Detection Event (investigative, never auto-discards)."""
    __tablename__ = "m09_price_anomalies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    anomaly_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"ANO_{uuid.uuid4().hex[:8].upper()}"
    )
    instrument_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    anomaly_type: Mapped[str] = mapped_column(String(32), nullable=False)  # OUTLIER, STALE_PRICE
    observed_price: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    reference_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(24, 6), nullable=True)
    deviation_pct: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 6), nullable=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="DETECTED"
    )  # DETECTED, CONFIRMED_VALID, CONFIRMED_INVALID
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ValuationOverrideRequest(Base):
    """M09.08 Controlled Price Override with SOD Approval & Expiry (preserves original price)."""
    __tablename__ = "m09_valuation_overrides"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    override_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"OVR_{uuid.uuid4().hex[:8].upper()}"
    )
    instrument_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    valuation_date: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    original_price: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    proposed_price: Mapped[Decimal] = mapped_column(Numeric(24, 6), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_ref: Mapped[str] = mapped_column(String(256), nullable=False)
    requester_id: Mapped[str] = mapped_column(String(64), nullable=False)
    approver_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="SUBMITTED"
    )  # SUBMITTED, APPROVED, REJECTED, EXPIRED
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class IpvControlsService:
    """Implements source independence, outlier/stale checks, override SOD, and cutoff validation."""

    @staticmethod
    async def register_price_source(
        db: AsyncSession,
        source_code: str,
        provider_name: str,
        source_type: str,
        independence_class: str,
        upstream_dependency: Optional[str] = None,
        priority_rank: int = 10,
        approval_status: str = "APPROVED",
    ) -> PriceSourceRegistry:
        src = PriceSourceRegistry(
            source_code=source_code.upper(),
            provider_name=provider_name,
            source_type=source_type.upper(),
            independence_class=independence_class.upper(),
            upstream_dependency=upstream_dependency.upper() if upstream_dependency else None,
            priority_rank=priority_rank,
            approval_status=approval_status.upper(),
        )
        db.add(src)
        await db.flush()
        await db.refresh(src)
        return src

    @staticmethod
    async def verify_source_independence(
        db: AsyncSession, primary_source_code: str, reference_source_code: str
    ) -> Dict[str, Any]:
        """Never treat two sources sharing the same upstream feed as independent confirmation."""
        p = (
            await db.execute(
                select(PriceSourceRegistry).where(
                    PriceSourceRegistry.source_code == primary_source_code.upper()
                )
            )
        ).scalar_one()
        r = (
            await db.execute(
                select(PriceSourceRegistry).where(
                    PriceSourceRegistry.source_code == reference_source_code.upper()
                )
            )
        ).scalar_one()

        if r.approval_status != "APPROVED":
            return {"independent": False, "reason": f"Reference source '{r.source_code}' is not APPROVED."}
        if p.source_code == r.source_code:
            return {"independent": False, "reason": "Primary and reference source are identical."}
        if (
            p.upstream_dependency
            and r.upstream_dependency
            and p.upstream_dependency == r.upstream_dependency
        ):
            return {
                "independent": False,
                "reason": f"Shared upstream dependency '{p.upstream_dependency}'; not independent.",
            }
        if r.independence_class == "SAME_UPSTREAM_FEED":
            return {"independent": False, "reason": "Reference source is classified as SAME_UPSTREAM_FEED."}
        return {"independent": True, "reason": "Independent approved reference source."}

    @staticmethod
    async def check_price_outlier(
        db: AsyncSession,
        instrument_id: str,
        observed_price: Decimal,
        reference_price: Decimal,
        threshold_pct: Decimal = Decimal("5.0"),
        corporate_action_adjusted: bool = False,
    ) -> Optional[PriceAnomalyEvent]:
        if reference_price <= Decimal("0"):
            raise ValueError("Reference price must be strictly positive.")
        dev_pct = (abs(observed_price - reference_price) / reference_price) * Decimal("100")
        if dev_pct > threshold_pct and not corporate_action_adjusted:
            evt = PriceAnomalyEvent(
                instrument_id=instrument_id,
                anomaly_type="OUTLIER",
                observed_price=observed_price,
                reference_price=reference_price,
                deviation_pct=dev_pct,
                reason=f"Deviation {dev_pct:.2f}% exceeds threshold {threshold_pct:.2f}% (pending review).",
                status="DETECTED",
            )
            db.add(evt)
            await db.flush()
            await db.refresh(evt)
            return evt
        return None

    @staticmethod
    async def check_stale_price(
        db: AsyncSession,
        instrument_id: str,
        observed_price: Decimal,
        price_age_minutes: int,
        max_age_minutes: int,
        is_market_holiday: bool = False,
        market_session_open: bool = True,
    ) -> Dict[str, Any]:
        """Account for market holidays and closed sessions before flagging stale."""
        if is_market_holiday or not market_session_open:
            return {"stale": False, "reason": "Market closed or holiday; prior close remains valid."}
        if price_age_minutes > max_age_minutes:
            evt = PriceAnomalyEvent(
                instrument_id=instrument_id,
                anomaly_type="STALE_PRICE",
                observed_price=observed_price,
                reason=f"Price age {price_age_minutes}m exceeds {max_age_minutes}m active-session threshold.",
                status="DETECTED",
            )
            db.add(evt)
            await db.flush()
            await db.refresh(evt)
            return {"stale": True, "anomaly_id": evt.anomaly_id, "reason": evt.reason}
        return {"stale": False, "reason": "Within active-session freshness threshold."}

    @staticmethod
    async def submit_override(
        db: AsyncSession,
        instrument_id: str,
        valuation_date: date,
        currency: str,
        original_price: Decimal,
        proposed_price: Decimal,
        reason: str,
        evidence_ref: str,
        requester_id: str,
        expires_at: datetime,
    ) -> ValuationOverrideRequest:
        if not reason.strip() or not evidence_ref.strip():
            raise ValueError("Price override requires explicit reason and supporting evidence_ref.")
        req = ValuationOverrideRequest(
            instrument_id=instrument_id,
            valuation_date=valuation_date,
            currency=currency.upper(),
            original_price=original_price,
            proposed_price=proposed_price,
            reason=reason,
            evidence_ref=evidence_ref,
            requester_id=requester_id,
            expires_at=expires_at,
            status="SUBMITTED",
        )
        db.add(req)
        await db.flush()
        await db.refresh(req)
        return req

    @staticmethod
    async def approve_override(
        db: AsyncSession, override_id: str, approver_id: str, now_utc: Optional[datetime] = None
    ) -> ValuationOverrideRequest:
        req = (
            await db.execute(
                select(ValuationOverrideRequest).where(
                    ValuationOverrideRequest.override_id == override_id
                )
            )
        ).scalar_one()
        if approver_id == req.requester_id:
            raise ValueError("Separation of duties: requester cannot approve their own price override.")
        curr = now_utc or utc_now()
        exp = req.expires_at if req.expires_at.tzinfo else req.expires_at.replace(tzinfo=timezone.utc)
        if curr >= exp:
            req.status = "EXPIRED"
            await db.flush()
            raise ValueError("Override request has expired and cannot be approved.")
        req.approver_id = approver_id
        req.status = "APPROVED"
        await db.flush()
        await db.refresh(req)
        return req

    @staticmethod
    def validate_valuation_cutoff(
        exchange: str, observation_ts_utc: datetime, cutoff_ts_utc: datetime
    ) -> Dict[str, Any]:
        """Verify observation timestamp against market-specific UTC valuation cutoff."""
        if observation_ts_utc > cutoff_ts_utc:
            return {
                "accepted": False,
                "exchange": exchange.upper(),
                "late_data": True,
                "reason": "Observation timestamp is after valuation cutoff; defer or route for restatement.",
            }
        return {"accepted": True, "exchange": exchange.upper(), "late_data": False}
