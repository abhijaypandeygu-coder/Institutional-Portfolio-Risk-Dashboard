from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from backend.app.core.database import Base
from backend.app.modules.data_governance.config_control import ConfigurationControlService
from backend.app.modules.data_governance.institutional_controls import InstitutionalControlService
from backend.app.modules.risk_limits.ownership_governance import RiskLimitOwnershipService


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
async def test_control_registry_deficiency_and_emergency_break_glass(db_session):
    with pytest.raises(ValueError, match="generic administrator"):
        await InstitutionalControlService.register_control(
            db_session,
            control_name="Maker-Checker Override",
            category="APPROVAL_CONTROL",
            owning_module="M22",
            control_owner="admin",
            responsible_role="risk_officer",
        )

    ctl = await InstitutionalControlService.register_control(
        db_session,
        control_name="Maker-Checker Override",
        category="APPROVAL_CONTROL",
        owning_module="M22",
        control_owner="cro-carol",
        responsible_role="risk_officer",
    )

    with pytest.raises(ValueError, match="evidence_ref"):
        await InstitutionalControlService.record_control_execution(
            db_session, ctl.control_id, outcome="EFFECTIVE", evidence_ref=""
        )

    failed = await InstitutionalControlService.record_control_execution(
        db_session, ctl.control_id, outcome="FAILED", remediation_plan="Enforce backend SOD"
    )
    assert failed.deficiency_status == "OPEN"

    closed = await InstitutionalControlService.verify_deficiency_remediation(
        db_session, failed.execution_id, verifier_id="auditor-dave", evidence_ref="test://sod-pass"
    )
    assert closed.deficiency_status == "VERIFIED_CLOSED"
    assert closed.outcome == "EFFECTIVE"

    # Emergency break-glass: reject global scope, enforce SOD & retrospective review
    now = datetime.now(timezone.utc)
    with pytest.raises(ValueError, match="narrowly scoped"):
        await InstitutionalControlService.request_emergency_activation(
            db_session,
            procedure_name="Feed Failover",
            trigger_reason="Primary feed outage",
            affected_scope="*",
            initiator_id="ops-alice",
            expires_at=now + timedelta(hours=1),
        )

    emg = await InstitutionalControlService.request_emergency_activation(
        db_session,
        procedure_name="Feed Failover",
        trigger_reason="Primary feed outage",
        affected_scope="portfolio:PORT_IN_01",
        initiator_id="ops-alice",
        expires_at=now + timedelta(hours=1),
    )
    with pytest.raises(ValueError, match="Separation of duties"):
        await InstitutionalControlService.approve_emergency_activation(
            db_session, emg.activation_id, "ops-alice", now_utc=now
        )

    active_emg = await InstitutionalControlService.approve_emergency_activation(
        db_session, emg.activation_id, "sec-lead-bob", now_utc=now
    )
    assert active_emg.status == "ACTIVE"

    closed_emg = await InstitutionalControlService.close_emergency_with_review(
        db_session, emg.activation_id, "auditor-dave", "Verified feed failover restored cleanly."
    )
    assert closed_emg.status == "CLOSED"


@pytest.mark.asyncio
async def test_risk_limit_ownership_and_configuration_change_control(db_session):
    with pytest.raises(ValueError, match="risk_owner"):
        await RiskLimitOwnershipService.register_limit_with_owner(
            db_session,
            limit_name="Portfolio VaR 99% Limit",
            limit_category="VAR_LIMIT",
            portfolio_id="PORT_1",
            business_owner="pm-alice",
            risk_owner="",
            escalation_owner="cro-carol",
            current_threshold=Decimal("500000"),
        )

    lim = await RiskLimitOwnershipService.register_limit_with_owner(
        db_session,
        limit_name="Portfolio VaR 99% Limit",
        limit_category="VAR_LIMIT",
        portfolio_id="PORT_1",
        business_owner="pm-alice",
        risk_owner="risk-mgr-bob",
        escalation_owner="cro-carol",
        current_threshold=Decimal("500000"),
    )

    chg = await RiskLimitOwnershipService.request_limit_change(
        db_session,
        limit_id=lim.limit_id,
        proposed_threshold=Decimal("650000"),
        justification="Mandate expansion approved by IC",
        requester_id="pm-alice",
    )
    with pytest.raises(ValueError, match="Separation of duties"):
        await RiskLimitOwnershipService.approve_limit_change(db_session, chg.request_id, "pm-alice")

    approved_lim_chg = await RiskLimitOwnershipService.approve_limit_change(
        db_session, chg.request_id, "cro-carol"
    )
    assert approved_lim_chg.status == "APPROVED"
    assert lim.current_threshold == Decimal("650000")

    # Configuration change control
    cfg = await ConfigurationControlService.register_configuration(
        db_session,
        config_key="m12.var.lookback_days",
        category="FINANCIAL_PARAM",
        owning_module="M12",
        owner="risk-mgr-bob",
        initial_value={"lookback_days": 252},
    )
    cfg_chg = await ConfigurationControlService.request_configuration_change(
        db_session,
        config_key="m12.var.lookback_days",
        proposed_value={"lookback_days": 500},
        reason="Capture 2-year volatility regime",
        impact_summary="Affects VaR, ES, and M18 limit utilization",
        requester_id="quant-alice",
    )
    with pytest.raises(ValueError, match="validation"):
        await ConfigurationControlService.approve_and_activate_change(
            db_session, cfg_chg.change_id, "cro-carol", validation_passed=False
        )

    active_cfg = await ConfigurationControlService.approve_and_activate_change(
        db_session, cfg_chg.change_id, "cro-carol", validation_passed=True
    )
    assert active_cfg.status == "ACTIVE"
    assert cfg.current_version == 2
    assert cfg.current_value["lookback_days"] == 500
