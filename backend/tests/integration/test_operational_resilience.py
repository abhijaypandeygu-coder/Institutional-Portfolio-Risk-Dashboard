import pytest
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from backend.app.core.database import Base
from backend.app.modules.operational_resilience.registry_ha import (
    ResilienceRegistryService,
)
from backend.app.modules.operational_resilience.backup_dr import (
    BackupAndDrService,
)
from backend.app.modules.operational_resilience.alerts_incidents_ops import (
    OperationsControlService,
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
async def test_dependency_aware_health_and_slo_calculation(db_session):
    await ResilienceRegistryService.register_service(
        db_session,
        service_name="postgres-primary",
        module_ownership="M28",
        category="DATABASE",
        criticality="CRITICAL",
        status="UNAVAILABLE",
    )
    await ResilienceRegistryService.register_service(
        db_session,
        service_name="risk-api",
        module_ownership="M27",
        category="APPLICATION",
        criticality="CRITICAL",
        status="HEALTHY",
    )
    await ResilienceRegistryService.add_dependency(
        db_session,
        upstream_service="postgres-primary",
        downstream_service="risk-api",
        is_critical=True,
        failure_behavior="FAIL_CLOSED",
    )

    health = await ResilienceRegistryService.evaluate_platform_health(db_session)
    assert health["overall_status"] == "UNAVAILABLE"
    assert "postgres-primary" in health["unavailable_services"]
    assert len(health["dependency_impacts"]) == 1

    slo = await ResilienceRegistryService.record_slo_measurement(
        db_session,
        service_name="risk-api",
        indicator="AVAILABILITY",
        target_pct=99.5,
        scheduled_minutes=1440.0,
        planned_maintenance_minutes=60.0,
        unplanned_outage_minutes=0.0,
    )
    assert slo.measured_availability_pct == 100.0
    assert slo.error_budget_remaining_pct == 100.0


@pytest.mark.asyncio
async def test_backup_integrity_isolated_restore_and_dr_plan(db_session):
    with pytest.raises(ValueError, match="zero"):
        await BackupAndDrService.register_backup(
            db_session,
            backup_type="FULL",
            scope="postgres_main",
            storage_location="s3://backups/pg/1.dump",
            checksum_sha256="abc123",
            size_bytes=0,
        )

    bkp = await BackupAndDrService.register_backup(
        db_session,
        backup_type="FULL",
        scope="postgres_main",
        storage_location="/var/backups/pg_full_01.dump.enc",
        checksum_sha256="sha256-valid-checksum",
        size_bytes=1048576,
    )
    assert bkp.integrity_verified is False

    # Cannot restore unverified backup
    with pytest.raises(ValueError, match="unverified"):
        await BackupAndDrService.run_isolated_restore_test(
            db_session,
            backup_id=bkp.backup_id,
            target_environment="isolated-staging",
            achieved_rto_minutes=12,
            achieved_rpo_minutes=5,
            schema_validated=True,
            reconciliation_passed=True,
        )

    verified = await BackupAndDrService.verify_backup_integrity(
        db_session, bkp.backup_id, "sha256-valid-checksum"
    )
    assert verified.integrity_verified is True

    # Must block routine restore test targeting production
    with pytest.raises(ValueError, match="production"):
        await BackupAndDrService.run_isolated_restore_test(
            db_session,
            backup_id=bkp.backup_id,
            target_environment="production-primary",
            achieved_rto_minutes=10,
            achieved_rpo_minutes=5,
            schema_validated=True,
            reconciliation_passed=True,
        )

    restore_run = await BackupAndDrService.run_isolated_restore_test(
        db_session,
        backup_id=bkp.backup_id,
        target_environment="isolated-dr-sandbox",
        achieved_rto_minutes=14,
        achieved_rpo_minutes=5,
        schema_validated=True,
        reconciliation_passed=True,
    )
    assert restore_run.status == "PASSED"

    plan = await BackupAndDrService.create_dr_plan(
        db_session,
        service_name="postgres-primary",
        scenario="Database Corruption",
        rto_target_minutes=30,
        rpo_target_minutes=15,
        runbook_steps=["Isolate host", "Restore latest verified dump", "Reconcile M08 ledger"],
        rto_rpo_approved=True,
    )
    assert plan.rto_rpo_approved is True


@pytest.mark.asyncio
async def test_alert_dedup_incident_postmortem_idempotency_maintenance_capacity(db_session):
    a1 = await OperationsControlService.trigger_alert(
        db_session,
        fingerprint="db-pool-sat-01",
        rule_name="DB Pool Saturation",
        severity="HIGH",
        affected_service="postgres-primary",
        message="Connection pool > 90%",
    )
    a2 = await OperationsControlService.trigger_alert(
        db_session,
        fingerprint="db-pool-sat-01",
        rule_name="DB Pool Saturation",
        severity="HIGH",
        affected_service="postgres-primary",
        message="Connection pool > 90%",
    )
    assert a1.alert_id == a2.alert_id
    assert a2.occurrence_count == 2

    ack = await OperationsControlService.acknowledge_alert(db_session, a1.alert_id, "sre-alice")
    assert ack.status == "ACKNOWLEDGED"

    inc = await OperationsControlService.create_incident(
        db_session,
        title="DB Pool Exhaustion",
        severity="SEV2",
        affected_services=["postgres-primary", "risk-api"],
    )
    with pytest.raises(ValueError, match="corrective action"):
        await OperationsControlService.close_incident_with_postmortem(
            db_session,
            incident_id=inc.incident_id,
            root_cause="Unbounded connection leak",
            postmortem_summary="Pool exhausted during batch run",
            corrective_actions=[],
        )

    closed = await OperationsControlService.close_incident_with_postmortem(
        db_session,
        incident_id=inc.incident_id,
        root_cause="Unbounded connection leak",
        postmortem_summary="Pool exhausted during batch run",
        corrective_actions=["Add pool_timeout=10s", "Add connection leak alert"],
    )
    assert closed.status == "CLOSED"

    # Idempotency check & fingerprint conflict rejection
    first = await OperationsControlService.check_and_register_idempotency(
        db_session,
        operation_type="LEDGER_POSTING",
        idempotency_key="tx-9001",
        request_fingerprint="sha256-payload-A",
        actor_id="svc-accounting",
        result_ref="LEDGER-100",
    )
    assert first["duplicate"] is False

    dup = await OperationsControlService.check_and_register_idempotency(
        db_session,
        operation_type="LEDGER_POSTING",
        idempotency_key="tx-9001",
        request_fingerprint="sha256-payload-A",
        actor_id="svc-accounting",
    )
    assert dup["duplicate"] is True
    assert dup["result_ref"] == "LEDGER-100"

    with pytest.raises(ValueError, match="conflict"):
        await OperationsControlService.check_and_register_idempotency(
            db_session,
            operation_type="LEDGER_POSTING",
            idempotency_key="tx-9001",
            request_fingerprint="sha256-payload-B",
            actor_id="svc-accounting",
        )

    assert OperationsControlService.classify_retry("TIMEOUT", attempt=1)["retryable"] is True
    assert OperationsControlService.classify_retry("BUSINESS_RULE_VIOLATION", attempt=1)["retryable"] is False

    mnt = await OperationsControlService.create_maintenance_window(
        db_session,
        scope="CALCULATION",
        affected_components=["m20-worker"],
        reason="Upgrade NumPy/SciPy runtime",
        rollback_plan="Revert container image tag to v2.0.1",
        approved_by="sre-lead",
    )
    assert mnt.status == "ACTIVE"

    fc = await OperationsControlService.record_capacity_forecast(
        db_session,
        dimension="DB_STORAGE",
        current_utilization_pct=55.0,
        monthly_growth_rate_pct=5.0,
        assumptions="Linear extrapolation based on 90-day tick ingestion growth",
    )
    assert fc.projected_days_to_threshold == 180
