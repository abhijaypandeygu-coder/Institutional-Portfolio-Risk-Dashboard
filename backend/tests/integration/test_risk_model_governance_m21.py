from datetime import date, timedelta

import pytest
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from backend.app.core.database import Base
from backend.app.modules.risk_governance.governance_controls import (
    RiskModelGovernanceControlsService,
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
async def test_model_risk_escalation_overdue_review_and_fallback_controls(db_session):
    # 1. Critical issue automatically suspends model eligibility
    issue = await RiskModelGovernanceControlsService.raise_model_issue(
        db_session,
        model_id="MDL_HIST_VAR",
        model_version="2.0",
        origin="BACKTEST_FAILURE",
        severity="CRITICAL",
        description="5 Kupiec VaR exceptions in 10 trading days",
        assigned_owner="quant-alice",
    )
    assert issue.risk_restriction_applied == "SUSPENDED"

    # ACCEPTED_RISK requires justification
    with pytest.raises(ValueError, match="justification"):
        await RiskModelGovernanceControlsService.resolve_model_issue(
            db_session, issue.issue_id, outcome_status="ACCEPTED_RISK"
        )

    resolved = await RiskModelGovernanceControlsService.resolve_model_issue(
        db_session,
        issue.issue_id,
        outcome_status="CLOSED",
        remediation_action="Recalibrated volatility regime window",
    )
    assert resolved.status == "CLOSED"

    # 2. Periodic review overdue detection
    last_rev = date(2026, 6, 1)
    next_rev = date(2026, 12, 1)
    await RiskModelGovernanceControlsService.schedule_periodic_review(
        db_session,
        model_id="MDL_HIST_VAR",
        risk_tier="HIGH",
        review_frequency_days=180,
        last_review_date=last_rev,
        next_review_date=next_rev,
        assigned_reviewer="validator-bob",
    )
    overdue = await RiskModelGovernanceControlsService.evaluate_overdue_reviews(
        db_session, as_of_date=date(2026, 12, 13)
    )
    assert len(overdue) == 1
    assert overdue[0].reapproval_status == "OVERDUE"

    # 3. Fallback policy & LKG staleness enforcement
    unapproved_pol = await RiskModelGovernanceControlsService.register_fallback_policy(
        db_session,
        model_id="MDL_HIST_VAR",
        trigger_condition="EXECUTION_FAILURE",
        fallback_type="APPROVED_ALTERNATIVE",
        alternative_model_id="MDL_PARAM_VAR",
        approval_status="DRAFT",
    )
    with pytest.raises(ValueError, match="unapproved"):
        await RiskModelGovernanceControlsService.activate_fallback(
            db_session, unapproved_pol.policy_id, "Timeout"
        )

    lkg_pol = await RiskModelGovernanceControlsService.register_fallback_policy(
        db_session,
        model_id="MDL_HIST_VAR",
        trigger_condition="MISSING_REQUIRED_INPUT",
        fallback_type="LAST_KNOWN_GOOD",
        max_staleness_minutes=60,
        approval_status="APPROVED",
    )
    # Within staleness -> explicitly labeled STALE & is_prior_lkg=True
    lkg_evt = await RiskModelGovernanceControlsService.activate_fallback(
        db_session, lkg_pol.policy_id, "Feed delay", lkg_age_minutes=30
    )
    assert lkg_evt.result_state == "STALE"
    assert lkg_evt.is_prior_lkg is True

    # Beyond max_staleness_minutes -> BLOCKED
    blocked_evt = await RiskModelGovernanceControlsService.activate_fallback(
        db_session, lkg_pol.policy_id, "Extended outage", lkg_age_minutes=120
    )
    assert blocked_evt.result_state == "BLOCKED"

    # Recovery requires verification_passed=True
    with pytest.raises(ValueError, match="verification"):
        await RiskModelGovernanceControlsService.recover_from_fallback(
            db_session, lkg_evt.event_id, "cro-carol", verification_passed=False
        )

    rec_evt = await RiskModelGovernanceControlsService.recover_from_fallback(
        db_session, lkg_evt.event_id, "cro-carol", verification_passed=True
    )
    assert rec_evt.result_state == "RECOVERED"
