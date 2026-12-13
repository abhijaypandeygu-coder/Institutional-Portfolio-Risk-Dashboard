"""M28.04, M30.07-M30.11: Alerting, Incidents, Idempotency, Maintenance & Capacity Planning."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, DateTime, Float, Integer, JSON, String, Text, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class OperationalAlert(Base):
    """M28.04 Deduplicated Operational Alert with Escalation State."""
    __tablename__ = "m28_operational_alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    alert_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"ALT_{uuid.uuid4().hex[:8].upper()}"
    )
    fingerprint: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    rule_name: Mapped[str] = mapped_column(String(128), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False)  # INFO, WARNING, HIGH, CRITICAL
    affected_service: Mapped[str] = mapped_column(String(128), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="TRIGGERED"
    )  # TRIGGERED, ACKNOWLEDGED, ESCALATED, RESOLVED
    occurrence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    acknowledged_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    triggered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class OperationalIncident(Base):
    """M30.07 Structured Incident & Post-Incident Review Record."""
    __tablename__ = "m30_operational_incidents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    incident_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"INC_{uuid.uuid4().hex[:8].upper()}"
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False)
    affected_services: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="DETECTED")
    owner: Mapped[str] = mapped_column(String(64), nullable=False, default="oncall-sre")
    root_cause: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    postmortem_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    corrective_actions: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    data_loss_occurred: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class OperationalIdempotencyRecord(Base):
    """M30.09 Operation-Scoped Idempotency Guard against duplicate financial/job effects."""
    __tablename__ = "m30_idempotency_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    operation_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    request_fingerprint: Mapped[str] = mapped_column(String(128), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="COMPLETED")
    result_ref: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class MaintenanceWindow(Base):
    """M30.10 Scoped Maintenance Window (avoids unnecessary global lockouts)."""
    __tablename__ = "m30_maintenance_windows"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    maintenance_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"MNT_{uuid.uuid4().hex[:8].upper()}"
    )
    scope: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # READ_ONLY, CALCULATION, INGESTION, FULL
    affected_components: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    rollback_plan: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="SCHEDULED")  # SCHEDULED, ACTIVE, COMPLETED
    approved_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class CapacityForecast(Base):
    """M30.11 Quantitative Capacity Baseline & Assumption-Backed Forecast."""
    __tablename__ = "m30_capacity_forecasts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    forecast_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"CAP_{uuid.uuid4().hex[:8].upper()}"
    )
    dimension: Mapped[str] = mapped_column(String(64), nullable=False)  # DB_STORAGE, MEMORY, QUEUE_DEPTH, CALC_RUNTIME
    current_utilization_pct: Mapped[float] = mapped_column(Float, nullable=False)
    monthly_growth_rate_pct: Mapped[float] = mapped_column(Float, nullable=False)
    projected_days_to_threshold: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    assumptions: Mapped[str] = mapped_column(Text, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class OperationsControlService:
    """Alerting, incidents, idempotency/retry classification, maintenance, and capacity planning."""

    TRANSIENT_ERRORS = {"TIMEOUT", "RATE_LIMIT", "CONNECTION_RESET", "WORKER_UNAVAILABLE"}
    PERMANENT_ERRORS = {"INVALID_INPUT", "SCHEMA_ERROR", "PERMISSION_DENIED", "BUSINESS_RULE_VIOLATION"}

    @staticmethod
    async def trigger_alert(
        db: AsyncSession,
        fingerprint: str,
        rule_name: str,
        severity: str,
        affected_service: str,
        message: str,
    ) -> OperationalAlert:
        """Deduplicate identical active alert fingerprints instead of flooding operators."""
        existing = (
            await db.execute(
                select(OperationalAlert).where(
                    OperationalAlert.fingerprint == fingerprint,
                    OperationalAlert.status.in_(["TRIGGERED", "ACKNOWLEDGED", "ESCALATED"]),
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            existing.occurrence_count += 1
            await db.flush()
            await db.refresh(existing)
            return existing

        alert = OperationalAlert(
            fingerprint=fingerprint,
            rule_name=rule_name,
            severity=severity.upper(),
            affected_service=affected_service,
            message=message,
        )
        db.add(alert)
        await db.flush()
        await db.refresh(alert)
        return alert

    @staticmethod
    async def acknowledge_alert(db: AsyncSession, alert_id: str, actor_id: str) -> OperationalAlert:
        alert = (
            await db.execute(select(OperationalAlert).where(OperationalAlert.alert_id == alert_id))
        ).scalar_one()
        alert.status = "ACKNOWLEDGED"
        alert.acknowledged_by = actor_id
        await db.flush()
        await db.refresh(alert)
        return alert

    @staticmethod
    async def create_incident(
        db: AsyncSession,
        title: str,
        severity: str,
        affected_services: List[str],
        owner: str = "oncall-sre",
    ) -> OperationalIncident:
        inc = OperationalIncident(
            title=title,
            severity=severity.upper(),
            affected_services=affected_services,
            owner=owner,
        )
        db.add(inc)
        await db.flush()
        await db.refresh(inc)
        return inc

    @staticmethod
    async def close_incident_with_postmortem(
        db: AsyncSession,
        incident_id: str,
        root_cause: str,
        postmortem_summary: str,
        corrective_actions: List[str],
        data_loss_occurred: bool = False,
    ) -> OperationalIncident:
        if not corrective_actions:
            raise ValueError("Post-incident review requires at least one corrective action before closure.")
        inc = (
            await db.execute(
                select(OperationalIncident).where(OperationalIncident.incident_id == incident_id)
            )
        ).scalar_one()
        inc.root_cause = root_cause
        inc.postmortem_summary = postmortem_summary
        inc.corrective_actions = corrective_actions
        inc.data_loss_occurred = data_loss_occurred
        inc.status = "CLOSED"
        inc.resolved_at = utc_now()
        await db.flush()
        await db.refresh(inc)
        return inc

    @staticmethod
    async def check_and_register_idempotency(
        db: AsyncSession,
        operation_type: str,
        idempotency_key: str,
        request_fingerprint: str,
        actor_id: str,
        result_ref: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Enforce operation-scoped idempotency; reject same key with different payload fingerprint."""
        existing = (
            await db.execute(
                select(OperationalIdempotencyRecord).where(
                    OperationalIdempotencyRecord.operation_type == operation_type.upper(),
                    OperationalIdempotencyRecord.idempotency_key == idempotency_key,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            if existing.request_fingerprint != request_fingerprint:
                raise ValueError("Idempotency conflict: key reused with a different request fingerprint.")
            return {
                "duplicate": True,
                "status": existing.status,
                "result_ref": existing.result_ref,
            }

        rec = OperationalIdempotencyRecord(
            operation_type=operation_type.upper(),
            idempotency_key=idempotency_key,
            request_fingerprint=request_fingerprint,
            actor_id=actor_id,
            result_ref=result_ref,
        )
        db.add(rec)
        await db.flush()
        return {"duplicate": False, "status": "REGISTERED", "result_ref": result_ref}

    @classmethod
    def classify_retry(cls, error_category: str, attempt: int, max_attempts: int = 3) -> Dict[str, Any]:
        cat = error_category.upper()
        if cat in cls.PERMANENT_ERRORS:
            return {"retryable": False, "classification": "PERMANENT", "backoff_seconds": 0}
        if attempt >= max_attempts:
            return {"retryable": False, "classification": "EXHAUSTED_DEAD_LETTER", "backoff_seconds": 0}
        backoff = min(2 ** attempt, 60)
        return {"retryable": True, "classification": "TRANSIENT", "backoff_seconds": backoff}

    @staticmethod
    async def create_maintenance_window(
        db: AsyncSession,
        scope: str,
        affected_components: List[str],
        reason: str,
        rollback_plan: str,
        approved_by: Optional[str] = None,
    ) -> MaintenanceWindow:
        if not rollback_plan.strip():
            raise ValueError("Maintenance window requires an explicit rollback plan.")
        win = MaintenanceWindow(
            scope=scope.upper(),
            affected_components=affected_components,
            reason=reason,
            rollback_plan=rollback_plan,
            approved_by=approved_by,
            status="ACTIVE" if approved_by else "SCHEDULED",
        )
        db.add(win)
        await db.flush()
        await db.refresh(win)
        return win

    @staticmethod
    async def record_capacity_forecast(
        db: AsyncSession,
        dimension: str,
        current_utilization_pct: float,
        monthly_growth_rate_pct: float,
        assumptions: str,
        threshold_pct: float = 85.0,
    ) -> CapacityForecast:
        if not assumptions.strip():
            raise ValueError("Capacity forecasts must explicitly document underlying assumptions.")
        days_to_threshold: Optional[int] = None
        if monthly_growth_rate_pct > 0 and current_utilization_pct < threshold_pct:
            headroom = threshold_pct - current_utilization_pct
            months = headroom / monthly_growth_rate_pct
            days_to_threshold = max(int(months * 30), 1)
        elif current_utilization_pct >= threshold_pct:
            days_to_threshold = 0

        fc = CapacityForecast(
            dimension=dimension.upper(),
            current_utilization_pct=current_utilization_pct,
            monthly_growth_rate_pct=monthly_growth_rate_pct,
            projected_days_to_threshold=days_to_threshold,
            assumptions=assumptions,
        )
        db.add(fc)
        await db.flush()
        await db.refresh(fc)
        return fc
