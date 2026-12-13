"""M30.01-M30.03 & M28.03: Operational Service Registry, Dependency Graph, HA & SLO Tracking."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, DateTime, Float, Integer, JSON, String, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class OperationalService(Base):
    """M30.01 Service & Resilience Registry entry."""
    __tablename__ = "m30_operational_services"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    service_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"SVC_{uuid.uuid4().hex[:8].upper()}"
    )
    service_name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    module_ownership: Mapped[str] = mapped_column(String(32), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    criticality: Mapped[str] = mapped_column(String(32), nullable=False, default="HIGH")  # CRITICAL, HIGH, MEDIUM, LOW
    deployment_stage: Mapped[str] = mapped_column(String(32), nullable=False, default="STAGE_1_LOCAL")
    recovery_priority: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    rto_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    rpo_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=15)
    availability_target_pct: Mapped[float] = mapped_column(Float, nullable=False, default=99.5)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="HEALTHY")  # HEALTHY, DEGRADED, READ_ONLY, UNAVAILABLE
    owner: Mapped[str] = mapped_column(String(64), nullable=False, default="platform-ops")
    last_checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ServiceDependencyEdge(Base):
    """M30.03 Directed dependency between operational services."""
    __tablename__ = "m30_service_dependencies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    upstream_service: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    downstream_service: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    is_critical: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    failure_behavior: Mapped[str] = mapped_column(
        String(32), nullable=False, default="FAIL_CLOSED"
    )  # FAIL_CLOSED, READ_ONLY, DEGRADED, QUEUED


class SloMeasurementRecord(Base):
    """M28.03 Service-Level Objective & Availability tracking."""
    __tablename__ = "m28_slo_measurements"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    slo_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"SLO_{uuid.uuid4().hex[:8].upper()}"
    )
    service_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    indicator: Mapped[str] = mapped_column(String(64), nullable=False)  # AVAILABILITY, LATENCY_P95, FRESHNESS
    target_pct: Mapped[float] = mapped_column(Float, nullable=False)
    scheduled_minutes: Mapped[float] = mapped_column(Float, nullable=False)
    planned_maintenance_minutes: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    unplanned_outage_minutes: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    measured_availability_pct: Mapped[float] = mapped_column(Float, nullable=False)
    error_budget_remaining_pct: Mapped[float] = mapped_column(Float, nullable=False)
    measured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ResilienceRegistryService:
    """Manages service inventory, dependency-aware health, and SLO availability calculations."""

    @staticmethod
    async def register_service(
        db: AsyncSession,
        service_name: str,
        module_ownership: str,
        category: str,
        criticality: str = "HIGH",
        deployment_stage: str = "STAGE_1_LOCAL",
        recovery_priority: int = 10,
        rto_minutes: int = 60,
        rpo_minutes: int = 15,
        availability_target_pct: float = 99.5,
        status: str = "HEALTHY",
        owner: str = "platform-ops",
    ) -> OperationalService:
        svc = OperationalService(
            service_name=service_name,
            module_ownership=module_ownership,
            category=category,
            criticality=criticality.upper(),
            deployment_stage=deployment_stage.upper(),
            recovery_priority=recovery_priority,
            rto_minutes=rto_minutes,
            rpo_minutes=rpo_minutes,
            availability_target_pct=availability_target_pct,
            status=status.upper(),
            owner=owner,
        )
        db.add(svc)
        await db.flush()
        await db.refresh(svc)
        return svc

    @staticmethod
    async def add_dependency(
        db: AsyncSession,
        upstream_service: str,
        downstream_service: str,
        is_critical: bool = True,
        failure_behavior: str = "FAIL_CLOSED",
    ) -> ServiceDependencyEdge:
        edge = ServiceDependencyEdge(
            upstream_service=upstream_service,
            downstream_service=downstream_service,
            is_critical=is_critical,
            failure_behavior=failure_behavior.upper(),
        )
        db.add(edge)
        await db.flush()
        await db.refresh(edge)
        return edge

    @staticmethod
    async def evaluate_platform_health(db: AsyncSession) -> Dict[str, Any]:
        """Evaluate overall health: never report HEALTHY if a critical dependency is UNAVAILABLE or DEGRADED."""
        services = (await db.execute(select(OperationalService))).scalars().all()
        edges = (await db.execute(select(ServiceDependencyEdge))).scalars().all()

        svc_map = {s.service_name: s for s in services}
        degraded_services: List[str] = []
        unavailable_services: List[str] = []
        affected_downstream: List[Dict[str, str]] = []

        for s in services:
            if s.status == "UNAVAILABLE":
                unavailable_services.append(s.service_name)
            elif s.status in {"DEGRADED", "READ_ONLY"}:
                degraded_services.append(s.service_name)

        for edge in edges:
            up = svc_map.get(edge.upstream_service)
            if up and up.status in {"UNAVAILABLE", "DEGRADED"}:
                affected_downstream.append({
                    "upstream": edge.upstream_service,
                    "downstream": edge.downstream_service,
                    "is_critical": str(edge.is_critical),
                    "failure_behavior": edge.failure_behavior,
                })

        critical_down = any(
            s.criticality == "CRITICAL" and s.status == "UNAVAILABLE" for s in services
        )
        if critical_down:
            overall = "UNAVAILABLE"
        elif unavailable_services or degraded_services:
            overall = "DEGRADED"
        else:
            overall = "HEALTHY"

        return {
            "overall_status": overall,
            "total_services": len(services),
            "unavailable_services": unavailable_services,
            "degraded_services": degraded_services,
            "dependency_impacts": affected_downstream,
            "evaluated_at": utc_now().isoformat(),
        }

    @staticmethod
    async def record_slo_measurement(
        db: AsyncSession,
        service_name: str,
        indicator: str,
        target_pct: float,
        scheduled_minutes: float,
        planned_maintenance_minutes: float,
        unplanned_outage_minutes: float,
    ) -> SloMeasurementRecord:
        """Calculate measured availability excluding planned maintenance from unplanned downtime."""
        effective_minutes = max(scheduled_minutes - planned_maintenance_minutes, 1.0)
        available_minutes = max(effective_minutes - unplanned_outage_minutes, 0.0)
        measured_pct = round((available_minutes / effective_minutes) * 100.0, 4)

        allowed_downtime_pct = max(100.0 - target_pct, 0.0001)
        consumed_pct = max(100.0 - measured_pct, 0.0)
        budget_remaining = round(max(0.0, 100.0 - (consumed_pct / allowed_downtime_pct) * 100.0), 2)

        rec = SloMeasurementRecord(
            service_name=service_name,
            indicator=indicator.upper(),
            target_pct=target_pct,
            scheduled_minutes=scheduled_minutes,
            planned_maintenance_minutes=planned_maintenance_minutes,
            unplanned_outage_minutes=unplanned_outage_minutes,
            measured_availability_pct=measured_pct,
            error_budget_remaining_pct=budget_remaining,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec
