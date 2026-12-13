"""M30.04-M30.06: Backup Management, Integrity Verification, Isolated Restore Testing & DR Plans."""
from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, DateTime, Integer, JSON, String, Text, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class BackupRecord(Base):
    """M30.05 Governed Backup Metadata & Integrity Record."""
    __tablename__ = "m30_backup_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    backup_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"BKP_{uuid.uuid4().hex[:8].upper()}"
    )
    backup_type: Mapped[str] = mapped_column(String(32), nullable=False)  # FULL, INCREMENTAL, WAL, CONFIG, EVIDENCE
    scope: Mapped[str] = mapped_column(String(128), nullable=False)
    source_environment: Mapped[str] = mapped_column(String(32), nullable=False, default="local")
    storage_location: Mapped[str] = mapped_column(String(256), nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    encrypted: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="COMPLETED")  # COMPLETED, FAILED, VERIFIED
    integrity_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    retention_days: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    failure_details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class RestoreTestRun(Base):
    """M30.06 Isolated Restore Test & Verification Record."""
    __tablename__ = "m30_restore_test_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    test_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"RST_{uuid.uuid4().hex[:8].upper()}"
    )
    backup_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    target_environment: Mapped[str] = mapped_column(String(64), nullable=False)
    achieved_rto_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    achieved_rpo_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    schema_validated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reconciliation_passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PASSED")  # PASSED, FAILED
    findings: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    executed_by: Mapped[str] = mapped_column(String(64), nullable=False, default="sre-operator")
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class DisasterRecoveryPlan(Base):
    """M30.04 Formal Disaster Recovery Plan & Runbook."""
    __tablename__ = "m30_dr_plans"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    plan_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"DRP_{uuid.uuid4().hex[:8].upper()}"
    )
    service_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    scenario: Mapped[str] = mapped_column(String(128), nullable=False)
    rto_target_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    rpo_target_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    rto_rpo_approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    recovery_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    runbook_steps: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    recovery_owner: Mapped[str] = mapped_column(String(64), nullable=False, default="sre-lead")


class BackupAndDrService:
    """Manages governed backups, checksum verification, isolated restore tests, and DR plans."""

    @staticmethod
    async def register_backup(
        db: AsyncSession,
        backup_type: str,
        scope: str,
        storage_location: str,
        checksum_sha256: str,
        size_bytes: int,
        source_environment: str = "local",
        encrypted: bool = True,
        retention_days: int = 30,
        status: str = "COMPLETED",
        failure_details: Optional[str] = None,
    ) -> BackupRecord:
        if size_bytes <= 0 and status.upper() == "COMPLETED":
            raise ValueError("Completed backup cannot have zero or negative size.")
        rec = BackupRecord(
            backup_type=backup_type.upper(),
            scope=scope,
            source_environment=source_environment.lower(),
            storage_location=storage_location,
            checksum_sha256=checksum_sha256,
            size_bytes=size_bytes,
            encrypted=encrypted,
            retention_days=retention_days,
            status=status.upper(),
            integrity_verified=False,
            failure_details=failure_details,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def verify_backup_integrity(
        db: AsyncSession, backup_id: str, observed_checksum_sha256: str
    ) -> BackupRecord:
        rec = (
            await db.execute(select(BackupRecord).where(BackupRecord.backup_id == backup_id))
        ).scalar_one()
        if rec.status == "FAILED":
            raise ValueError("Cannot verify integrity of a FAILED backup.")
        if rec.checksum_sha256 != observed_checksum_sha256:
            rec.integrity_verified = False
            rec.status = "FAILED"
            rec.failure_details = "Checksum mismatch during integrity verification."
            await db.flush()
            raise ValueError("Backup checksum mismatch; marked FAILED.")
        rec.integrity_verified = True
        rec.status = "VERIFIED"
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def run_isolated_restore_test(
        db: AsyncSession,
        backup_id: str,
        target_environment: str,
        achieved_rto_minutes: int,
        achieved_rpo_minutes: int,
        schema_validated: bool,
        reconciliation_passed: bool,
        executed_by: str = "sre-operator",
        findings: Optional[str] = None,
    ) -> RestoreTestRun:
        if "prod" in target_environment.lower():
            raise ValueError("Routine restore tests must target an isolated environment, never production.")
        backup = (
            await db.execute(select(BackupRecord).where(BackupRecord.backup_id == backup_id))
        ).scalar_one()
        if not backup.integrity_verified:
            raise ValueError("Cannot run restore test on an unverified backup.")

        passed = schema_validated and reconciliation_passed
        run = RestoreTestRun(
            backup_id=backup_id,
            target_environment=target_environment,
            achieved_rto_minutes=achieved_rto_minutes,
            achieved_rpo_minutes=achieved_rpo_minutes,
            schema_validated=schema_validated,
            reconciliation_passed=reconciliation_passed,
            status="PASSED" if passed else "FAILED",
            executed_by=executed_by,
            findings=findings,
        )
        db.add(run)
        await db.flush()
        await db.refresh(run)
        return run

    @staticmethod
    async def create_dr_plan(
        db: AsyncSession,
        service_name: str,
        scenario: str,
        rto_target_minutes: int,
        rpo_target_minutes: int,
        runbook_steps: List[str],
        rto_rpo_approved: bool = False,
        recovery_order: int = 1,
        recovery_owner: str = "sre-lead",
    ) -> DisasterRecoveryPlan:
        plan = DisasterRecoveryPlan(
            service_name=service_name,
            scenario=scenario,
            rto_target_minutes=rto_target_minutes,
            rpo_target_minutes=rpo_target_minutes,
            rto_rpo_approved=rto_rpo_approved,
            recovery_order=recovery_order,
            runbook_steps=runbook_steps,
            recovery_owner=recovery_owner,
        )
        db.add(plan)
        await db.flush()
        await db.refresh(plan)
        return plan
