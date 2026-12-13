from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from backend.app.core.database import Base
from backend.app.modules.market_data_quality.reconciliation.control_totals import (
    ControlTotalsService,
    ReconciliationExceptionTicket,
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
async def test_rollforwards_nav_bridge_source_to_calc_routing_and_signoff(db_session):
    # 1. Position roll-forward match + timing difference
    pos_ok = await ControlTotalsService.reconcile_position_rollforward(
        db_session,
        portfolio_id="PORT_R1",
        opening_qty=Decimal("100"),
        buys_qty=Decimal("50"),
        sells_qty=Decimal("20"),
        corporate_actions_qty=Decimal("10"),
        transfers_qty=Decimal("0"),
        actual_closing_qty=Decimal("140"),
    )
    assert pos_ok.status == "MATCHED"

    pos_timing = await ControlTotalsService.reconcile_position_rollforward(
        db_session,
        portfolio_id="PORT_R1",
        opening_qty=Decimal("100"),
        buys_qty=Decimal("50"),
        sells_qty=Decimal("0"),
        corporate_actions_qty=Decimal("0"),
        transfers_qty=Decimal("0"),
        actual_closing_qty=Decimal("100"),
        is_timing_difference=True,
    )
    assert pos_timing.status == "TIMING_DIFFERENCE"

    # 2. Cash roll-forward break -> auto-routes exception to M08
    cash_brk = await ControlTotalsService.reconcile_cash_rollforward(
        db_session,
        portfolio_id="PORT_R1",
        currency="USD",
        opening_cash=Decimal("100000"),
        deposits=Decimal("25000"),
        withdrawals=Decimal("5000"),
        sale_proceeds=Decimal("10000"),
        purchase_payments=Decimal("20000"),
        income=Decimal("500"),
        fees=Decimal("100"),
        fx_movements=Decimal("0"),
        actual_closing_cash=Decimal("110000"),  # expected is 110400 -> -400 break
    )
    assert cash_brk.status == "BREAK"
    assert cash_brk.difference == Decimal("-400")

    exc = (
        await db_session.execute(
            select(ReconciliationExceptionTicket).where(
                ReconciliationExceptionTicket.run_id == cash_brk.run_id
            )
        )
    ).scalar_one()
    assert exc.routed_module == "M08"
    assert "Hypothesis:" in exc.diagnostic_hypothesis

    # 3. NAV bridge missing data must NEVER be treated as 0 or matched
    nav_missing = await ControlTotalsService.reconcile_nav_bridge(
        db_session,
        portfolio_id="PORT_R1",
        currency="USD",
        opening_nav=Decimal("1000000"),
        contributions=Decimal("0"),
        withdrawals=Decimal("0"),
        realized_pnl=Decimal("12000"),
        unrealized_pnl=Decimal("8000"),
        income=Decimal("1000"),
        fees=Decimal("500"),
        fx_impact=Decimal("0"),
        actual_closing_nav=None,
    )
    assert nav_missing.status == "MISSING_DATA"

    with pytest.raises(ValueError, match="MISSING_DATA"):
        await ControlTotalsService.signoff_reconciliation(
            db_session,
            run_id=nav_missing.run_id,
            portfolio_id="PORT_R1",
            period_label="2026-12-13",
            reviewer_id="ops-alice",
            approver_id="ctrl-bob",
            decision="APPROVED",
        )

    # 4. Source-to-calculation completeness check
    s2c = await ControlTotalsService.reconcile_source_to_calculation(
        db_session,
        portfolio_id="PORT_R1",
        input_count=100,
        rejected_count=5,
        processed_count=90,
        excluded_count=5,
    )
    assert s2c["complete"] is True

    # 5. Sign-off SOD enforcement & period closure
    with pytest.raises(ValueError, match="Separation of duties"):
        await ControlTotalsService.signoff_reconciliation(
            db_session,
            run_id=pos_ok.run_id,
            portfolio_id="PORT_R1",
            period_label="2026-12-13",
            reviewer_id="ops-alice",
            approver_id="ops-alice",
            decision="APPROVED",
        )

    signed = await ControlTotalsService.signoff_reconciliation(
        db_session,
        run_id=pos_ok.run_id,
        portfolio_id="PORT_R1",
        period_label="2026-12-13",
        reviewer_id="ops-alice",
        approver_id="ctrl-bob",
        decision="APPROVED",
        close_period=True,
    )
    assert signed.period_closed is True
    assert signed.decision == "APPROVED"
