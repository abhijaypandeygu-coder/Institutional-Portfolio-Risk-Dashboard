import pytest
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from backend.app.core.database import Base
from backend.app.modules.operational_resilience.production_ops import (
    ProductionOperationsService,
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
async def test_deployment_promotion_safe_rollback_and_runbooks(db_session):
    # 1. Failed health/smoke marks deployment FAILED
    failed_dep = await ProductionOperationsService.execute_deployment(
        db_session,
        application_version="v2.1.0",
        source_revision="abc1234",
        artifact_id="art-v2.1.0",
        environment="STAGING",
        schema_revision="rev_0042",
        health_check_passed=True,
        smoke_tests_passed=False,
        initiated_by="ops-alice",
        migration_backward_compatible=False,
    )
    assert failed_dep.status == "FAILED"

    # 2. Destructive DB reverse migration must be blocked on rollback
    with pytest.raises(ValueError, match="Destructive database reverse migration blocked"):
        await ProductionOperationsService.execute_rollback(
            db_session,
            failed_deployment_id=failed_dep.deployment_id,
            restored_version="v2.0.9",
            trigger_reason="Smoke test failure",
            initiated_by="ops-alice",
            attempt_destructive_db_reverse=True,
        )

    # Non-destructive app rollback succeeds
    rbk = await ProductionOperationsService.execute_rollback(
        db_session,
        failed_deployment_id=failed_dep.deployment_id,
        restored_version="v2.0.9",
        trigger_reason="Smoke test failure",
        initiated_by="ops-alice",
        attempt_destructive_db_reverse=False,
    )
    assert rbk.status == "COMPLETED"
    assert failed_dep.status == "ROLLED_BACK"

    # 3. Environment promotion gates
    with pytest.raises(ValueError, match="Production promotion blocked"):
        await ProductionOperationsService.promote_release(
            db_session,
            release_version="v2.1.1",
            artifact_id="art-v2.1.1",
            from_env="STAGING",
            to_env="PRODUCTION",
            unit_tests_passed=True,
            integration_tests_passed=True,
            security_gate_passed=True,
            backup_verified=False,
            approved_by="cro-carol",
        )

    promoted = await ProductionOperationsService.promote_release(
        db_session,
        release_version="v2.1.1",
        artifact_id="art-v2.1.1",
        from_env="STAGING",
        to_env="PRODUCTION",
        unit_tests_passed=True,
        integration_tests_passed=True,
        security_gate_passed=True,
        backup_verified=True,
        approved_by="cro-carol",
    )
    assert promoted.status == "PROMOTED"

    # 4. Runbook registration requires diagnostic, resolution, and verification steps
    rb = await ProductionOperationsService.register_runbook(
        db_session,
        category="DATABASE",
        title="PostgreSQL Pool Exhaustion Recovery",
        owner="sre-lead",
        preconditions=["Read-only access to pg_stat_activity"],
        diagnostic_steps=["Check active connections via /health/details"],
        resolution_steps=["Terminate idle-in-transaction sessions > 5m"],
        verification_steps=["Confirm /health/ready returns READY"],
        tested=True,
    )
    assert rb.tested is True
