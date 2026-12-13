import time
import pytest
from datetime import date, timedelta
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from backend.app.core.database import Base
from backend.app.modules.enterprise_security.sso_mfa import (
    SsoAndMfaService,
    compute_totp_code,
)
from backend.app.modules.enterprise_security.abac_sod import (
    AbacAndSodService,
    PolicyDecision,
)
from backend.app.modules.enterprise_security.posture_residency import (
    DataLegalHold,
    DataResidencyPolicy,
    PostureAndResidencyService,
)


@pytest.fixture
async def db_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session
    await engine.dispose()


@pytest.mark.asyncio
async def test_sso_production_fallback_locked_and_replay_rejected(db_session):
    with pytest.raises(ValueError, match="fallback"):
        await SsoAndMfaService.configure_sso_provider(
            db_session,
            provider_code="okta-prod",
            protocol="oidc",
            issuer="https://idp.example.com",
            audience="portfolio-risk-prod",
            environment="production",
            enforce_sso=True,
            allow_local_fallback=True,
        )

    await SsoAndMfaService.configure_sso_provider(
        db_session,
        provider_code="okta-prod",
        protocol="oidc",
        issuer="https://idp.example.com",
        audience="portfolio-risk-prod",
        environment="production",
        enforce_sso=True,
        allow_local_fallback=False,
    )

    now = int(time.time())
    res = await SsoAndMfaService.validate_federated_assertion(
        db_session,
        provider_code="okta-prod",
        assertion_or_nonce_id="nonce-123",
        issuer="https://idp.example.com",
        audience="portfolio-risk-prod",
        subject_id="usr-alice",
        expires_at_epoch=now + 300,
        signature_valid=True,
        now_epoch=now,
    )
    assert res["authenticated"] is True

    with pytest.raises(ValueError, match="replay"):
        await SsoAndMfaService.validate_federated_assertion(
            db_session,
            provider_code="okta-prod",
            assertion_or_nonce_id="nonce-123",
            issuer="https://idp.example.com",
            audience="portfolio-risk-prod",
            subject_id="usr-alice",
            expires_at_epoch=now + 300,
            signature_valid=True,
            now_epoch=now + 1,
        )


@pytest.mark.asyncio
async def test_mfa_totp_verification_and_replay_protection(db_session):
    secret = "JBSWY3DPEHPK3PXP"
    await SsoAndMfaService.enroll_mfa(
        db_session,
        user_id="usr-bob",
        factor_type="totp",
        secret_ref="secret://mfa/usr-bob",
    )

    now = 1_700_000_000
    code = compute_totp_code(secret, now // 30)

    ok = await SsoAndMfaService.verify_totp(
        db_session,
        user_id="usr-bob",
        code=code,
        base32_secret=secret,
        now_epoch=now,
    )
    assert ok["verified"] is True

    # Replay in the same timestep must be rejected
    with pytest.raises(ValueError, match="replay"):
        await SsoAndMfaService.verify_totp(
            db_session,
            user_id="usr-bob",
            code=code,
            base32_secret=secret,
            now_epoch=now + 5,
        )


@pytest.mark.asyncio
async def test_abac_default_deny_and_attribute_checks(db_session):
    await AbacAndSodService.create_abac_policy(
        db_session,
        policy_code="pol-risk-read",
        resource_type="portfolio_risk",
        action="read",
        allowed_roles=["risk_analyst"],
        effect=PolicyDecision.PERMIT,
        require_mfa=True,
        enforce_portfolio_scope=True,
        denied_classifications=["restricted"],
    )

    # Default deny when role does not match
    d_role = await AbacAndSodService.evaluate_access(
        db_session,
        subject_status="active",
        subject_roles=["viewer"],
        mfa_verified=True,
        assigned_portfolios=["PORT-1"],
        resource_type="portfolio_risk",
        action="read",
        portfolio_id="PORT-1",
    )
    assert d_role["decision"] == PolicyDecision.DENY

    # Deny when inactive
    d_inactive = await AbacAndSodService.evaluate_access(
        db_session,
        subject_status="suspended",
        subject_roles=["risk_analyst"],
        mfa_verified=True,
        assigned_portfolios=["PORT-1"],
        resource_type="portfolio_risk",
        action="read",
        portfolio_id="PORT-1",
    )
    assert d_inactive["decision"] == PolicyDecision.DENY

    # Deny when MFA missing
    d_mfa = await AbacAndSodService.evaluate_access(
        db_session,
        subject_status="active",
        subject_roles=["risk_analyst"],
        mfa_verified=False,
        assigned_portfolios=["PORT-1"],
        resource_type="portfolio_risk",
        action="read",
        portfolio_id="PORT-1",
    )
    assert d_mfa["decision"] == PolicyDecision.DENY

    # Deny when portfolio out of scope
    d_scope = await AbacAndSodService.evaluate_access(
        db_session,
        subject_status="active",
        subject_roles=["risk_analyst"],
        mfa_verified=True,
        assigned_portfolios=["PORT-1"],
        resource_type="portfolio_risk",
        action="read",
        portfolio_id="PORT-2",
    )
    assert d_scope["decision"] == PolicyDecision.DENY

    # Deny when classification is restricted
    d_class = await AbacAndSodService.evaluate_access(
        db_session,
        subject_status="active",
        subject_roles=["risk_analyst"],
        mfa_verified=True,
        assigned_portfolios=["PORT-1"],
        resource_type="portfolio_risk",
        action="read",
        portfolio_id="PORT-1",
        data_classification="restricted",
    )
    assert d_class["decision"] == PolicyDecision.DENY

    # Permit when all conditions pass
    permit = await AbacAndSodService.evaluate_access(
        db_session,
        subject_status="active",
        subject_roles=["risk_analyst"],
        mfa_verified=True,
        assigned_portfolios=["PORT-1"],
        resource_type="portfolio_risk",
        action="read",
        portfolio_id="PORT-1",
        data_classification="internal",
    )
    assert permit["decision"] == PolicyDecision.PERMIT


@pytest.mark.asyncio
async def test_sod_conflicts_and_break_glass_self_approval_blocked(db_session):
    await AbacAndSodService.register_sod_rule(
        db_session,
        rule_name="model-dev-vs-approve",
        permission_a="model.create",
        permission_b="model.approve",
        rationale="Model developer cannot approve own model",
    )

    conflicts = await AbacAndSodService.check_permission_conflicts(
        db_session, ["model.create", "model.approve", "risk.read"]
    )
    assert len(conflicts) == 1
    assert conflicts[0]["rule_name"] == "model-dev-vs-approve"

    req = await AbacAndSodService.request_privileged_access(
        db_session,
        requester_id="usr-oncall",
        target_role_or_scope="emergency_risk_override",
        reason="Production incident remediation",
        is_break_glass=True,
        duration_minutes=30,
    )
    assert req.expires_at is not None

    with pytest.raises(ValueError, match="Separation"):
        await AbacAndSodService.approve_privileged_access(
            db_session,
            request_id=req.request_id,
            approver_id="usr-oncall",
        )

    approved = await AbacAndSodService.approve_privileged_access(
        db_session,
        request_id=req.request_id,
        approver_id="usr-sec-officer",
    )
    assert approved.status == "ACTIVE"


@pytest.mark.asyncio
async def test_service_identity_vulnerability_residency_and_legal_hold(db_session):
    with pytest.raises(ValueError, match="admin"):
        await PostureAndResidencyService.register_service_identity(
            db_session,
            service_name="etl-worker",
            owner="data-eng",
            environment="production",
            credential_ref="secret://svc/etl",
            allowed_scopes=["admin.all"],
        )

    svc = await PostureAndResidencyService.register_service_identity(
        db_session,
        service_name="etl-worker",
        owner="data-eng",
        environment="production",
        credential_ref="secret://svc/etl",
        allowed_scopes=["market_data.ingest"],
    )
    assert svc.service_name == "etl-worker"

    vuln = await PostureAndResidencyService.record_vulnerability(
        db_session,
        scanner_source="trivy",
        affected_component="openssl",
        affected_version="3.0.1",
        severity="high",
        description="Sample CVE",
    )
    accepted = await PostureAndResidencyService.accept_vulnerability_risk(
        db_session,
        vulnerability_id=vuln.vulnerability_id,
        justification="Mitigated by internal network boundary",
        expiry_date=date.today() + timedelta(days=30),
    )
    assert accepted.status == "RISK_ACCEPTED"

    db_session.add(
        DataResidencyPolicy(
            jurisdiction="IN",
            data_category="CLIENT_PII",
            approved_locations=["ap-south-1"],
            allow_cross_border_transfer=False,
        )
    )
    await db_session.flush()

    blocked_transfer = await PostureAndResidencyService.evaluate_residency_transfer(
        db_session,
        jurisdiction="IN",
        data_category="client_pii",
        target_location="us-east-1",
    )
    assert blocked_transfer["transfer_permitted"] is False

    allowed_transfer = await PostureAndResidencyService.evaluate_residency_transfer(
        db_session,
        jurisdiction="IN",
        data_category="client_pii",
        target_location="ap-south-1",
    )
    assert allowed_transfer["transfer_permitted"] is True

    db_session.add(
        DataLegalHold(
            hold_scope="portfolio:PORT-99",
            reason="Regulatory investigation preservation",
            requested_by="legal-counsel",
            approved_by="compliance-officer",
        )
    )
    await db_session.flush()

    deletion = await PostureAndResidencyService.check_deletion_allowed(
        db_session,
        target_scope="portfolio:PORT-99",
    )
    assert deletion["deletion_permitted"] is False
