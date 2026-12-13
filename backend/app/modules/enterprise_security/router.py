"""FastAPI Router for M26 Enterprise Security (SSO, MFA, ABAC, SOD, Service IDs, Posture & Residency)."""
from datetime import date
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.enterprise_security.abac_sod import (
    AbacAndSodService,
    AbacPolicy,
    PolicyDecision,
    PrivilegedAccessRequest,
)
from backend.app.modules.enterprise_security.posture_residency import (
    DataLegalHold,
    DataResidencyPolicy,
    PostureAndResidencyService,
    SecurityVulnerability,
    ServiceIdentity,
)
from backend.app.modules.enterprise_security.sso_mfa import (
    SsoAndMfaService,
    SsoProviderConfig,
)

router = APIRouter(prefix="/api/v1/security", tags=["M26 Enterprise Security"])


class SsoConfigureRequest(BaseModel):
    provider_code: str
    protocol: str
    issuer: str
    audience: str
    environment: str = "development"
    enforce_sso: bool = True
    allow_local_fallback: bool = False
    certificate_ref: Optional[str] = None


class AbacPolicyCreateRequest(BaseModel):
    policy_code: str
    resource_type: str
    action: str
    allowed_roles: List[str]
    effect: PolicyDecision = PolicyDecision.PERMIT
    require_mfa: bool = False
    enforce_portfolio_scope: bool = True
    denied_classifications: List[str] = Field(default_factory=list)


class AbacEvaluateRequest(BaseModel):
    subject_status: str = "ACTIVE"
    subject_roles: List[str]
    mfa_verified: bool = False
    assigned_portfolios: List[str] = Field(default_factory=list)
    resource_type: str
    action: str
    portfolio_id: Optional[str] = None
    data_classification: Optional[str] = None


class SodRuleCreateRequest(BaseModel):
    rule_name: str
    permission_a: str
    permission_b: str
    rationale: str


class PrivilegedRequestCreate(BaseModel):
    requester_id: str
    target_role_or_scope: str
    reason: str
    is_break_glass: bool = False
    duration_minutes: int = Field(default=60, ge=5, le=480)


class ServiceIdentityCreate(BaseModel):
    service_name: str
    owner: str
    environment: str = "development"
    credential_ref: str
    allowed_scopes: List[str]


class ResidencyPolicyCreate(BaseModel):
    jurisdiction: str
    data_category: str
    approved_locations: List[str]
    allow_cross_border_transfer: bool = False


class LegalHoldCreate(BaseModel):
    hold_scope: str
    reason: str
    requested_by: str
    approved_by: str


@router.get("/posture")
async def get_security_posture(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    sso_count = len((await db.execute(select(SsoProviderConfig))).scalars().all())
    abac_count = len((await db.execute(select(AbacPolicy))).scalars().all())
    svc_count = len((await db.execute(select(ServiceIdentity))).scalars().all())
    vulns = list((await db.execute(select(SecurityVulnerability))).scalars().all())
    holds = len((await db.execute(select(DataLegalHold).where(DataLegalHold.is_active == True))).scalars().all())  # noqa: E712
    priv_reqs = len((await db.execute(select(PrivilegedAccessRequest))).scalars().all())
    return {
        "sso_providers_configured": sso_count,
        "abac_policies_active": abac_count,
        "service_identities": svc_count,
        "open_vulnerabilities": sum(1 for v in vulns if v.status not in ("FIXED", "VERIFIED")),
        "critical_vulnerabilities": sum(1 for v in vulns if v.severity == "CRITICAL" and v.status not in ("FIXED", "VERIFIED")),
        "active_legal_holds": holds,
        "privileged_access_requests": priv_reqs,
    }


@router.post("/sso/configurations")
async def configure_sso(payload: SsoConfigureRequest, db: AsyncSession = Depends(get_db)):
    try:
        cfg = await SsoAndMfaService.configure_sso_provider(db, **payload.model_dump())
        return {"provider_id": cfg.provider_id, "provider_code": cfg.provider_code, "environment": cfg.environment}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/policies")
async def create_abac_policy(payload: AbacPolicyCreateRequest, db: AsyncSession = Depends(get_db)):
    pol = await AbacAndSodService.create_abac_policy(db, **payload.model_dump())
    return {"policy_id": pol.policy_id, "policy_code": pol.policy_code}


@router.post("/policies/evaluate")
async def evaluate_abac(payload: AbacEvaluateRequest, db: AsyncSession = Depends(get_db)):
    return await AbacAndSodService.evaluate_access(db, **payload.model_dump())


@router.post("/sod-rules")
async def create_sod_rule(payload: SodRuleCreateRequest, db: AsyncSession = Depends(get_db)):
    r = await AbacAndSodService.register_sod_rule(db, **payload.model_dump())
    return {"rule_id": r.rule_id, "rule_name": r.rule_name}


@router.post("/sod-check")
async def check_sod_conflicts(permissions: List[str], db: AsyncSession = Depends(get_db)):
    return {"conflicts": await AbacAndSodService.check_permission_conflicts(db, permissions)}


@router.post("/privileged-access/requests")
async def request_privileged_access(
    payload: PrivilegedRequestCreate, db: AsyncSession = Depends(get_db)
):
    try:
        req = await AbacAndSodService.request_privileged_access(db, **payload.model_dump())
        return {"request_id": req.request_id, "status": req.status, "expires_at": req.expires_at}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/service-identities")
async def register_service_identity(
    payload: ServiceIdentityCreate, db: AsyncSession = Depends(get_db)
):
    try:
        svc = await PostureAndResidencyService.register_service_identity(db, **payload.model_dump())
        return {"service_id": svc.service_id, "service_name": svc.service_name}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/vulnerabilities")
async def list_vulnerabilities(db: AsyncSession = Depends(get_db)):
    vulns = list((await db.execute(select(SecurityVulnerability))).scalars().all())
    return [
        {
            "vulnerability_id": v.vulnerability_id,
            "severity": v.severity,
            "affected_component": v.affected_component,
            "status": v.status,
        }
        for v in vulns
    ]


@router.post("/residency/policies")
async def create_residency_policy(
    payload: ResidencyPolicyCreate, db: AsyncSession = Depends(get_db)
):
    pol = DataResidencyPolicy(
        jurisdiction=payload.jurisdiction.upper(),
        data_category=payload.data_category.upper(),
        approved_locations=payload.approved_locations,
        allow_cross_border_transfer=payload.allow_cross_border_transfer,
    )
    db.add(pol)
    await db.flush()
    return {"residency_id": pol.residency_id}


@router.post("/legal-holds")
async def create_legal_hold(payload: LegalHoldCreate, db: AsyncSession = Depends(get_db)):
    hold = DataLegalHold(**payload.model_dump())
    db.add(hold)
    await db.flush()
    return {"hold_id": hold.hold_id, "is_active": hold.is_active}
