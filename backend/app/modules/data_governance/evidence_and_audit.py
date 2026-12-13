"""M22.07-M22.09 Append-Only Audit Hash Chain, Redaction, Evidence Storage & Calculation Provenance."""
import hashlib
import json
import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import Boolean, Date, DateTime, Integer, JSON, String, Text, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base
from backend.app.modules.calculation_engine.models import (
    CalculationRun,
    CalculationSnapshot,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


SENSITIVE_KEYS = {"password", "token", "secret", "api_key", "access_token", "private_key"}


def _redact_payload(data: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Ensure credentials, tokens, and secrets are never persisted in audit logs."""
    if not data:
        return {}
    out: Dict[str, Any] = {}
    for k, v in data.items():
        if any(sk in k.lower() for sk in SENSITIVE_KEYS):
            out[k] = "[REDACTED]"
        elif isinstance(v, dict):
            out[k] = _redact_payload(v)
        else:
            out[k] = v
    return out


class GovernanceAuditEvent(Base):
    """M22.07-09 Append-Only Tamper-Evident Audit Event with SHA-256 Hash Chain."""
    __tablename__ = "m22_audit_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"AUD_{uuid.uuid4().hex[:12].upper()}"
    )
    event_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    event_category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor_role: Mapped[str] = mapped_column(String(64), default="USER", nullable=False)
    source_module: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    target_entity_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    target_entity_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    operation: Mapped[str] = mapped_column(String(64), nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), default="SUCCESS", nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    correlation_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    before_state: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    after_state: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)

    prev_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    event_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    legal_hold: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    event_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class GovernanceEvidenceArtifact(Base):
    """Section 15 Evidence Metadata Storage (Checksum, Media Type, Access & Retention)."""
    __tablename__ = "m22_evidence_artifacts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    evidence_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"EVD_{uuid.uuid4().hex[:10].upper()}"
    )
    target_entity_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    target_entity_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    file_name: Mapped[str] = mapped_column(String(256), nullable=False)
    media_type: Mapped[str] = mapped_column(String(128), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    storage_uri: Mapped[str] = mapped_column(String(512), nullable=False)
    uploaded_by: Mapped[str] = mapped_column(String(64), nullable=False)
    legal_hold: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    retention_until: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


def _compute_audit_hash(
    prev_hash: str,
    event_id: str,
    event_type: str,
    actor_id: str,
    target_entity_type: str,
    target_entity_id: str,
    operation: str,
    before_state: Dict[str, Any],
    after_state: Dict[str, Any],
) -> str:
    canonical = json.dumps(
        {
            "prev_hash": prev_hash,
            "event_id": event_id,
            "event_type": event_type,
            "actor_id": actor_id,
            "target_entity_type": target_entity_type,
            "target_entity_id": target_entity_id,
            "operation": operation,
            "before_state": before_state,
            "after_state": after_state,
        },
        sort_keys=True,
        default=str,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


class GovernanceAuditAndEvidenceService:
    """Append-only audit chain, evidence metadata, and M20 calculation provenance lookup."""

    @staticmethod
    async def record_audit_event(
        db: AsyncSession,
        event_type: str,
        event_category: str,
        actor_id: str,
        source_module: str,
        target_entity_type: str,
        target_entity_id: str,
        operation: str,
        actor_role: str = "USER",
        outcome: str = "SUCCESS",
        reason: Optional[str] = None,
        correlation_id: Optional[str] = None,
        before_state: Optional[Dict[str, Any]] = None,
        after_state: Optional[Dict[str, Any]] = None,
    ) -> GovernanceAuditEvent:
        last = (
            await db.execute(
                select(GovernanceAuditEvent).order_by(GovernanceAuditEvent.id.desc()).limit(1)
            )
        ).scalar_one_or_none()
        prev_hash = last.event_hash if last else ("0" * 64)

        eid = f"AUD_{uuid.uuid4().hex[:12].upper()}"
        redacted_before = _redact_payload(before_state)
        redacted_after = _redact_payload(after_state)
        ev_hash = _compute_audit_hash(
            prev_hash,
            eid,
            event_type.upper(),
            actor_id,
            target_entity_type.upper(),
            target_entity_id,
            operation.upper(),
            redacted_before,
            redacted_after,
        )

        ev = GovernanceAuditEvent(
            event_id=eid,
            event_type=event_type.upper(),
            event_category=event_category.upper(),
            actor_id=actor_id,
            actor_role=actor_role.upper(),
            source_module=source_module.upper(),
            target_entity_type=target_entity_type.upper(),
            target_entity_id=target_entity_id,
            operation=operation.upper(),
            outcome=outcome.upper(),
            reason=reason,
            correlation_id=correlation_id,
            before_state=redacted_before,
            after_state=redacted_after,
            prev_hash=prev_hash,
            event_hash=ev_hash,
        )
        db.add(ev)
        await db.flush()
        await db.refresh(ev)
        return ev

    @staticmethod
    async def verify_audit_chain(db: AsyncSession) -> Dict[str, Any]:
        """
        Verify SHA-256 hash chain integrity across all recorded audit events.
        Note: Detects application-level tampering; does not replace infrastructure DBA controls.
        """
        events = list(
            (await db.execute(select(GovernanceAuditEvent).order_by(GovernanceAuditEvent.id.asc())))
            .scalars()
            .all()
        )
        expected_prev = "0" * 64
        broken_events: List[str] = []

        for ev in events:
            recomputed = _compute_audit_hash(
                ev.prev_hash,
                ev.event_id,
                ev.event_type,
                ev.actor_id,
                ev.target_entity_type,
                ev.target_entity_id,
                ev.operation,
                ev.before_state,
                ev.after_state,
            )
            if ev.prev_hash != expected_prev or ev.event_hash != recomputed:
                broken_events.append(ev.event_id)
            expected_prev = ev.event_hash

        return {
            "total_events_checked": len(events),
            "chain_intact": len(broken_events) == 0,
            "broken_event_ids": broken_events,
            "threat_model_note": "Hash chain detects application-level modification; unrestricted DBA/infra access remains out of scope.",
        }

    @staticmethod
    async def get_entity_audit_history(
        db: AsyncSession, entity_type: str, entity_id: str
    ) -> List[GovernanceAuditEvent]:
        res = await db.execute(
            select(GovernanceAuditEvent)
            .where(
                GovernanceAuditEvent.target_entity_type == entity_type.upper(),
                GovernanceAuditEvent.target_entity_id == entity_id,
            )
            .order_by(GovernanceAuditEvent.id.asc())
        )
        return list(res.scalars().all())

    @staticmethod
    async def register_evidence(
        db: AsyncSession,
        target_entity_type: str,
        target_entity_id: str,
        file_name: str,
        media_type: str,
        file_size_bytes: int,
        sha256_checksum: str,
        storage_uri: str,
        uploaded_by: str,
        legal_hold: bool = False,
        retention_until: Optional[date] = None,
    ) -> GovernanceEvidenceArtifact:
        art = GovernanceEvidenceArtifact(
            target_entity_type=target_entity_type.upper(),
            target_entity_id=target_entity_id,
            file_name=file_name,
            media_type=media_type,
            file_size_bytes=file_size_bytes,
            sha256_checksum=sha256_checksum,
            storage_uri=storage_uri,
            uploaded_by=uploaded_by,
            legal_hold=legal_hold,
            retention_until=retention_until,
        )
        db.add(art)
        await db.flush()
        await db.refresh(art)
        return art

    @staticmethod
    async def get_calculation_provenance(
        db: AsyncSession, run_id: str
    ) -> Dict[str, Any]:
        """M22.10 Calculation Provenance linking M20 CalculationRun + CalculationSnapshot."""
        run = (
            await db.execute(select(CalculationRun).where(CalculationRun.run_id == run_id))
        ).scalar_one_or_none()
        if run is None:
            return {"status": "NOT_FOUND", "run_id": run_id}

        snap = (
            await db.execute(
                select(CalculationSnapshot).where(CalculationSnapshot.run_id == run_id)
            )
        ).scalar_one_or_none()

        inputs_available = bool(run.input_references) and snap is not None
        repro_class = (
            "EXACT_REPRODUCTION_CAPABLE"
            if (inputs_available and snap is not None and snap.is_immutable)
            else "BLOCKED_MISSING_DEPENDENCIES"
        )

        return {
            "run_id": run.run_id,
            "calculation_type": run.calculation_type,
            "portfolio_id": run.portfolio_id,
            "model_id": run.model_id,
            "model_version": run.model_version,
            "methodology_version": run.methodology_version,
            "random_seed": run.random_seed,
            "status": run.status,
            "reproducibility_classification": repro_class,
            "snapshot": (
                {
                    "snapshot_id": snap.snapshot_id,
                    "input_snapshot": snap.input_snapshot,
                    "parameter_config": snap.parameter_config,
                    "environment_manifest": snap.environment_manifest,
                    "output_hash": snap.output_hash,
                }
                if snap
                else None
            ),
        }
