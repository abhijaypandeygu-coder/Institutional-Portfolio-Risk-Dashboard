"""M26.13-M26.17 Service Identities, Vulnerability Management, Incidents, Classification, Residency & Legal Holds."""
import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional
from sqlalchemy import Boolean, Date, DateTime, Integer, JSON, String, Text, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ServiceIdentity(Base):
    """M26.13 Scoped Machine-to-Machine Service Identity."""
    __tablename__ = "m26_service_identities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    service_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"SVC_{uuid.uuid4().hex[:8].upper()}"
    )
    service_name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    owner: Mapped[str] = mapped_column(String(64), nullable=False)
    environment: Mapped[str] = mapped_column(String(32), default="development", nullable=False)
    credential_ref: Mapped[str] = mapped_column(String(256), nullable=False)  # secret:// URI only
    allowed_scopes: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class SecurityVulnerability(Base):
    """M26.14 SAST / SCA / DAST / SBOM Vulnerability Lifecycle."""
    __tablename__ = "m26_vulnerabilities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    vulnerability_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"VULN_{uuid.uuid4().hex[:10].upper()}"
    )
    scanner_source: Mapped[str] = mapped_column(String(64), nullable=False)
    affected_component: Mapped[str] = mapped_column(String(128), nullable=False)
    affected_version: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # CRITICAL, HIGH, MEDIUM, LOW
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="NEW", nullable=False)  # NEW, TRIAGED, IN_PROGRESS, FIXED, VERIFIED, RISK_ACCEPTED
    assigned_owner: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    fix_version: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    risk_acceptance_expiry: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    risk_acceptance_justification: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class SecurityIncident(Base):
    """M26.15 Security Incident Registry."""
    __tablename__ = "m26_security_incidents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    incident_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"INC_{uuid.uuid4().hex[:10].upper()}"
    )
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="DETECTED", nullable=False)  # DETECTED, TRIAGED, INVESTIGATING, CONTAINED, REMEDIATING, RECOVERED, CLOSED
    reported_by: Mapped[str] = mapped_column(String(64), nullable=False)
    response_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    detected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class DataClassificationPolicy(Base):
    """M26.16 Data Classification Label Assignment."""
    __tablename__ = "m26_data_classifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    classification_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"CLS_{uuid.uuid4().hex[:8].upper()}"
    )
    data_domain: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(32), nullable=False)  # PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED, HIGHLY_RESTRICTED
    encryption_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    export_restricted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    policy_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class DataResidencyPolicy(Base):
    """M26.16 Jurisdiction-Aware Data Residency Policy."""
    __tablename__ = "m26_residency_policies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    residency_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"RES_{uuid.uuid4().hex[:8].upper()}"
    )
    jurisdiction: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    data_category: Mapped[str] = mapped_column(String(64), nullable=False)
    approved_locations: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    allow_cross_border_transfer: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class DataLegalHold(Base):
    """M26.17 Legal Hold preventing routine retention deletion."""
    __tablename__ = "m26_legal_holds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    hold_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"HOLD_{uuid.uuid4().hex[:8].upper()}"
    )
    hold_scope: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    requested_by: Mapped[str] = mapped_column(String(64), nullable=False)
    approved_by: Mapped[str] = mapped_column(String(64), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class PostureAndResidencyService:
    """Manages service identities, vulnerabilities, incidents, residency, and legal holds."""

    @staticmethod
    async def register_service_identity(
        db: AsyncSession,
        service_name: str,
        owner: str,
        environment: str,
        credential_ref: str,
        allowed_scopes: List[str],
    ) -> ServiceIdentity:
        if "admin.all" in allowed_scopes:
            raise ValueError("Service identities cannot be granted broad 'admin.all' scope.")
        svc = ServiceIdentity(
            service_name=service_name,
            owner=owner,
            environment=environment.lower(),
            credential_ref=credential_ref,
            allowed_scopes=allowed_scopes,
        )
        db.add(svc)
        await db.flush()
        await db.refresh(svc)
        return svc

    @staticmethod
    async def record_vulnerability(
        db: AsyncSession,
        scanner_source: str,
        affected_component: str,
        affected_version: str,
        severity: str,
        description: str,
    ) -> SecurityVulnerability:
        vuln = SecurityVulnerability(
            scanner_source=scanner_source.upper(),
            affected_component=affected_component,
            affected_version=affected_version,
            severity=severity.upper(),
            description=description,
        )
        db.add(vuln)
        await db.flush()
        await db.refresh(vuln)
        return vuln

    @staticmethod
    async def accept_vulnerability_risk(
        db: AsyncSession,
        vulnerability_id: str,
        justification: str,
        expiry_date: date,
    ) -> SecurityVulnerability:
        vuln = (
            await db.execute(
                select(SecurityVulnerability).where(
                    SecurityVulnerability.vulnerability_id == vulnerability_id
                )
            )
        ).scalar_one()
        if not justification.strip():
            raise ValueError("Explicit justification is required to accept vulnerability risk.")
        vuln.status = "RISK_ACCEPTED"
        vuln.risk_acceptance_justification = justification
        vuln.risk_acceptance_expiry = expiry_date
        await db.flush()
        await db.refresh(vuln)
        return vuln

    @staticmethod
    async def evaluate_residency_transfer(
        db: AsyncSession, jurisdiction: str, data_category: str, target_location: str
    ) -> Dict[str, Any]:
        pol = (
            await db.execute(
                select(DataResidencyPolicy).where(
                    DataResidencyPolicy.jurisdiction == jurisdiction.upper(),
                    DataResidencyPolicy.data_category == data_category.upper(),
                    DataResidencyPolicy.is_active == True,  # noqa: E712
                )
            )
        ).scalar_one_or_none()
        if pol is None:
            return {
                "transfer_permitted": False,
                "reason": "Default-deny: no residency policy configured for jurisdiction/category.",
            }
        loc = target_location.upper()
        if loc in [l.upper() for l in pol.approved_locations] or pol.allow_cross_border_transfer:
            return {"transfer_permitted": True, "residency_id": pol.residency_id}
        return {
            "transfer_permitted": False,
            "residency_id": pol.residency_id,
            "reason": f"Location '{loc}' not in approved locations {pol.approved_locations} and cross-border transfer is disabled.",
        }

    @staticmethod
    async def check_deletion_allowed(db: AsyncSession, target_scope: str) -> Dict[str, Any]:
        """Legal holds block routine retention deletion."""
        hold = (
            await db.execute(
                select(DataLegalHold).where(
                    DataLegalHold.hold_scope == target_scope,
                    DataLegalHold.is_active == True,  # noqa: E712
                )
            )
        ).scalar_one_or_none()
        if hold is not None:
            return {
                "deletion_permitted": False,
                "hold_id": hold.hold_id,
                "reason": f"Blocked by active legal hold: {hold.reason}",
            }
        return {"deletion_permitted": True}
