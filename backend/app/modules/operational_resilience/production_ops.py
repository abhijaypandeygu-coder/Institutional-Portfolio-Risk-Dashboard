"""M28.01-M28.04 & M28.07: Persistent Deployments, Environment Promotions, Safe Rollback & Runbooks."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, DateTime, Integer, JSON, String, Text, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class DeploymentExecutionRecord(Base):
    """M28.01 Persistent Deployment Record with Health & Smoke Verification."""
    __tablename__ = "m28_deployment_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deployment_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"DEP_{uuid.uuid4().hex[:8].upper()}"
    )
    application_version: Mapped[str] = mapped_column(String(64), nullable=False)
    source_revision: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_id: Mapped[str] = mapped_column(String(128), nullable=False)
    environment: Mapped[str] = mapped_column(String(32), nullable=False)  # DEVELOPMENT, TEST, STAGING, PRODUCTION
    schema_revision: Mapped[str] = mapped_column(String(64), nullable=False)
    migration_backward_compatible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    health_check_passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    smoke_tests_passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    initiated_by: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="VALIDATING")  # VALIDATING, DEPLOYED, FAILED, ROLLED_BACK
    deployed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class EnvironmentPromotionGate(Base):
    """M28.02 Controlled Environment Promotion Record (Dev -> Test -> Staging -> Production)."""
    __tablename__ = "m28_environment_promotions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    promotion_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"PRM_{uuid.uuid4().hex[:8].upper()}"
    )
    release_version: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_id: Mapped[str] = mapped_column(String(128), nullable=False)
    from_env: Mapped[str] = mapped_column(String(32), nullable=False)
    to_env: Mapped[str] = mapped_column(String(32), nullable=False)
    unit_tests_passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    integration_tests_passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    security_gate_passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    backup_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    approved_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="BLOCKED")  # PROMOTED, BLOCKED
    promoted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class RollbackExecutionRecord(Base):
    """M28.04 Automated/Manual Application Rollback with DB Migration Safety Guard."""
    __tablename__ = "m28_rollback_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rollback_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"RBK_{uuid.uuid4().hex[:8].upper()}"
    )
    failed_deployment_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    restored_version: Mapped[str] = mapped_column(String(64), nullable=False)
    trigger_reason: Mapped[str] = mapped_column(Text, nullable=False)
    schema_compatible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    destructive_db_rollback_blocked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    initiated_by: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="COMPLETED")
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class OperationalRunbookEntry(Base):
    """M28.07 Executable Operational Runbook Registry."""
    __tablename__ = "m28_operational_runbooks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    runbook_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"RB_{uuid.uuid4().hex[:8].upper()}"
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    owner: Mapped[str] = mapped_column(String(64), nullable=False)
    preconditions: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    diagnostic_steps: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    resolution_steps: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    verification_steps: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    tested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_reviewed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ProductionOperationsService:
    """Enforces deployment verification, promotion gates, non-destructive rollbacks, and runbooks."""

    @staticmethod
    async def execute_deployment(
        db: AsyncSession,
        application_version: str,
        source_revision: str,
        artifact_id: str,
        environment: str,
        schema_revision: str,
        health_check_passed: bool,
        smoke_tests_passed: bool,
        initiated_by: str,
        migration_backward_compatible: bool = True,
    ) -> DeploymentExecutionRecord:
        status = "DEPLOYED" if (health_check_passed and smoke_tests_passed) else "FAILED"
        rec = DeploymentExecutionRecord(
            application_version=application_version,
            source_revision=source_revision,
            artifact_id=artifact_id,
            environment=environment.upper(),
            schema_revision=schema_revision,
            migration_backward_compatible=migration_backward_compatible,
            health_check_passed=health_check_passed,
            smoke_tests_passed=smoke_tests_passed,
            initiated_by=initiated_by,
            status=status,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def promote_release(
        db: AsyncSession,
        release_version: str,
        artifact_id: str,
        from_env: str,
        to_env: str,
        unit_tests_passed: bool,
        integration_tests_passed: bool,
        security_gate_passed: bool,
        backup_verified: bool,
        approved_by: Optional[str] = None,
    ) -> EnvironmentPromotionGate:
        target = to_env.upper()
        if not unit_tests_passed:
            raise ValueError("Promotion blocked: unit tests must pass.")
        if target in {"STAGING", "PRODUCTION"} and (not integration_tests_passed or not security_gate_passed):
            raise ValueError("Promotion blocked: integration tests and security gate must pass.")
        if target == "PRODUCTION" and (not backup_verified or not approved_by):
            raise ValueError("Production promotion blocked: verified backup and approver are required.")

        rec = EnvironmentPromotionGate(
            release_version=release_version,
            artifact_id=artifact_id,
            from_env=from_env.upper(),
            to_env=target,
            unit_tests_passed=unit_tests_passed,
            integration_tests_passed=integration_tests_passed,
            security_gate_passed=security_gate_passed,
            backup_verified=backup_verified,
            approved_by=approved_by,
            status="PROMOTED",
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def execute_rollback(
        db: AsyncSession,
        failed_deployment_id: str,
        restored_version: str,
        trigger_reason: str,
        initiated_by: str,
        attempt_destructive_db_reverse: bool = False,
    ) -> RollbackExecutionRecord:
        dep = (
            await db.execute(
                select(DeploymentExecutionRecord).where(
                    DeploymentExecutionRecord.deployment_id == failed_deployment_id
                )
            )
        ).scalar_one()

        if attempt_destructive_db_reverse and not dep.migration_backward_compatible:
            rec = RollbackExecutionRecord(
                failed_deployment_id=failed_deployment_id,
                restored_version=restored_version,
                trigger_reason=trigger_reason,
                schema_compatible=False,
                destructive_db_rollback_blocked=True,
                initiated_by=initiated_by,
                status="BLOCKED_UNSAFE_DB",
            )
            db.add(rec)
            await db.flush()
            raise ValueError(
                "Destructive database reverse migration blocked; use forward-fix or verified backup restore."
            )

        dep.status = "ROLLED_BACK"
        rec = RollbackExecutionRecord(
            failed_deployment_id=failed_deployment_id,
            restored_version=restored_version,
            trigger_reason=trigger_reason,
            schema_compatible=dep.migration_backward_compatible,
            destructive_db_rollback_blocked=False,
            initiated_by=initiated_by,
            status="COMPLETED",
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def register_runbook(
        db: AsyncSession,
        category: str,
        title: str,
        owner: str,
        preconditions: List[str],
        diagnostic_steps: List[str],
        resolution_steps: List[str],
        verification_steps: List[str],
        tested: bool = False,
    ) -> OperationalRunbookEntry:
        if not diagnostic_steps or not resolution_steps or not verification_steps:
            raise ValueError("Runbook must include diagnostic, resolution, and verification steps.")
        rb = OperationalRunbookEntry(
            category=category.upper(),
            title=title,
            owner=owner,
            preconditions=preconditions,
            diagnostic_steps=diagnostic_steps,
            resolution_steps=resolution_steps,
            verification_steps=verification_steps,
            tested=tested,
        )
        db.add(rb)
        await db.flush()
        await db.refresh(rb)
        return rb
