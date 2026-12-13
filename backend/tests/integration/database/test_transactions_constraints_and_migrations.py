"""M29.02 Database persistence, transaction rollback, constraint, migration, and PostgreSQL dialect integration tests."""
from datetime import datetime, timezone
from decimal import Decimal
import os
from pathlib import Path
from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from backend.app.core.database import Base
from backend.app.modules.instrument_reference_data.instrument_master.models import Instrument
from backend.app.modules.portfolio_management.portfolio_creation.models import (
    CreationSourceEnum,
    MarketScopeEnum,
    Portfolio,
    PortfolioLifecycleStatus,
    PortfolioTypeEnum,
)
from backend.app.modules.portfolio_management.position_management.models import PositionSide
from backend.app.modules.portfolio_management.position_valuation.models import (
    MarkPriceType,
    PositionValuation,
    ValuationStatus,
)


@pytest.mark.integration
@pytest.mark.db_integration
async def test_multi_step_transaction_rollback_and_savepoint_isolation(
    db_session: AsyncSession, unique_tag: str
):
    """Verify atomic rollback prevents partial writes while savepoints isolate nested failures."""
    pid_fail = f"PORT_TX_FAIL_{unique_tag}"
    iid_fail = f"INST_TX_FAIL_{unique_tag}"

    try:
        db_session.add(
            Portfolio(
                portfolio_id=pid_fail,
                portfolio_code=pid_fail,
                portfolio_name="Rollback Test Portfolio",
                short_name="RBT",
                base_currency="USD",
                lifecycle_status=PortfolioLifecycleStatus.ACTIVE,
                portfolio_type=PortfolioTypeEnum.DISCRETIONARY,
                creation_source=CreationSourceEnum.MANUAL_ADMINISTRATION,
                market_scope=MarketScopeEnum.UNITED_STATES,
                created_by="INTEGRATION_TEST",
            )
        )
        await db_session.flush()
        db_session.add(
            Instrument(
                instrument_id=iid_fail,
                canonical_name="Rollback Asset",
                short_name=f"RB{unique_tag[:4]}",
                instrument_type="COMMON_STOCK",
                asset_class="EQUITY",
                issue_currency="USD",
            )
        )
        raise RuntimeError("Simulated mid-transaction failure")
    except RuntimeError:
        await db_session.rollback()

    p_check = (await db_session.execute(select(Portfolio).where(Portfolio.portfolio_id == pid_fail))).scalar_one_or_none()
    i_check = (await db_session.execute(select(Instrument).where(Instrument.instrument_id == iid_fail))).scalar_one_or_none()
    assert p_check is None and i_check is None

    # Savepoint (nested transaction): outer portfolio commits even after inner duplicate fails
    pid_ok = f"PORT_TX_OK_{unique_tag}"
    db_session.add(
        Portfolio(
            portfolio_id=pid_ok,
            portfolio_code=pid_ok,
            portfolio_name="Savepoint Outer Portfolio",
            short_name="SPO",
            base_currency="USD",
            lifecycle_status=PortfolioLifecycleStatus.ACTIVE,
            portfolio_type=PortfolioTypeEnum.DISCRETIONARY,
            creation_source=CreationSourceEnum.MANUAL_ADMINISTRATION,
            market_scope=MarketScopeEnum.UNITED_STATES,
            created_by="INTEGRATION_TEST",
        )
    )
    await db_session.flush()

    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(
                Portfolio(
                    portfolio_id=f"PORT_DUP_{unique_tag}",
                    portfolio_code=pid_ok,  # duplicate unique portfolio_code
                    portfolio_name="Duplicate Code",
                    short_name="DUP",
                    base_currency="USD",
                    lifecycle_status=PortfolioLifecycleStatus.ACTIVE,
                    portfolio_type=PortfolioTypeEnum.DISCRETIONARY,
                    creation_source=CreationSourceEnum.MANUAL_ADMINISTRATION,
                    market_scope=MarketScopeEnum.UNITED_STATES,
                    created_by="INTEGRATION_TEST",
                )
            )
            await db_session.flush()

    await db_session.commit()
    committed = (await db_session.execute(select(Portfolio).where(Portfolio.portfolio_id == pid_ok))).scalar_one_or_none()
    assert committed is not None and committed.portfolio_code == pid_ok


@pytest.mark.integration
@pytest.mark.db_integration
async def test_financial_decimal_precision_and_negative_sign_persistence(
    db_session: AsyncSession, unique_tag: str
):
    """Verify Decimal precision, currency association, and negative P&L sign survive ORM persistence."""
    val_id = f"VAL_DEC_{unique_tag}"
    now = datetime.now(timezone.utc)
    rec = PositionValuation(
        valuation_id=val_id,
        calculation_id=f"CALC_{unique_tag}",
        portfolio_id=f"PORT_{unique_tag}",
        account_id="ACC_MAIN",
        instrument_id=f"INST_{unique_tag}",
        position_side=PositionSide.SHORT,
        signed_quantity=Decimal("-1250.5000"),
        mark_price=Decimal("245.1250"),
        mark_price_type=MarkPriceType.MID_PRICE,
        price_currency="INR",
        fx_rate_to_base=Decimal("0.0120"),
        signed_market_value_native=Decimal("-306528.8125"),
        signed_market_value_base=Decimal("-3678.3458"),
        signed_cost_basis_native=Decimal("-300000.0000"),
        signed_cost_basis_base=Decimal("-3600.0000"),
        unrealized_pnl_native=Decimal("-6528.8125"),
        unrealized_pnl_base=Decimal("-78.3458"),
        valuation_status=ValuationStatus.VALUED,
        effective_at=now,
        calculated_at=now,
    )
    db_session.add(rec)
    await db_session.commit()
    db_session.expunge_all()

    loaded = (
        await db_session.execute(select(PositionValuation).where(PositionValuation.valuation_id == val_id))
    ).scalar_one()
    assert isinstance(loaded.signed_quantity, Decimal)
    assert loaded.signed_quantity == Decimal("-1250.5000")
    assert loaded.unrealized_pnl_base == Decimal("-78.3458")
    assert loaded.price_currency == "INR"


@pytest.mark.integration
@pytest.mark.db_integration
def test_alembic_migration_upgrade_head_on_disposable_database(tmp_path: Path, monkeypatch):
    """Run Alembic upgrade head against an isolated disposable database and verify schema + revision."""
    mig_db = tmp_path / "alembic_migration_check.db"
    sync_url = f"sqlite:///{mig_db.as_posix()}"
    monkeypatch.setenv("SYNC_DATABASE_URL", sync_url)
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{mig_db.as_posix()}")

    root_ini = Path(__file__).resolve().parents[4] / "alembic.ini"
    cfg = Config(str(root_ini))
    cfg.set_main_option("sqlalchemy.url", sync_url)

    command.upgrade(cfg, "head")
    # Second upgrade head must be idempotent
    command.upgrade(cfg, "head")

    eng = create_engine(sync_url)
    try:
        insp = inspect(eng)
        tables = set(insp.get_table_names())
        assert "alembic_version" in tables
        assert "m05_portfolios" in tables and "m04_instruments" in tables
        assert len(tables) > 800
        with eng.connect() as conn:
            ver = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
            assert ver == "0001_baseline"
    finally:
        eng.dispose()


@pytest.mark.integration
@pytest.mark.postgres_integration
async def test_postgresql_dialect_numeric_timestamptz_and_schema(postgres_engine: AsyncEngine):
    """Execute real PostgreSQL 15 dialect checks (NUMERIC exactness, TIMESTAMPTZ UTC, full schema creation)."""
    async with postgres_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        row = (
            await conn.execute(
                text(
                    "SELECT CAST('12345678901234.56789012' AS NUMERIC(28, 8)) AS exact_num, "
                    "CAST('2026-06-15T14:30:00+05:30' AS TIMESTAMPTZ) AT TIME ZONE 'UTC' AS utc_ts"
                )
            )
        ).one()
        assert row.exact_num == Decimal("12345678901234.56789012")
        assert row.utc_ts.hour == 9 and row.utc_ts.minute == 0
