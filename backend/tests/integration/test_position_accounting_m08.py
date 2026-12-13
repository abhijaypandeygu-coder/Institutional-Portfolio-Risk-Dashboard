from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from backend.app.core.database import Base
from backend.app.modules.portfolio_management.accounting_ledger.models import (
    AccountingPosition,
    CashAccountBalance,
    RealizedPnlRecord,
)
from backend.app.modules.portfolio_management.accounting_ledger.service import (
    AuthoritativeAccountingService,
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
async def test_trade_settlement_fifo_pnl_and_reversal(db_session):
    td = date(2026, 12, 10)
    sd = td + timedelta(days=2)

    # 1. Capture BUY trade (unsettled at execution)
    buy1 = await AuthoritativeAccountingService.capture_trade(
        db_session,
        external_trade_id="EXT-TRD-001",
        portfolio_id="PORT_M08",
        instrument_id="AAPL",
        transaction_type="BUY",
        quantity=Decimal("100"),
        execution_price=Decimal("200"),
        trade_date=td,
        settlement_date=sd,
        commission_and_fees=Decimal("10"),
        trade_currency="USD",
    )
    assert buy1.status == "EXECUTED_UNSETTLED"
    assert buy1.net_consideration == Decimal("20010")

    # Duplicate external_trade_id must be rejected
    with pytest.raises(ValueError, match="Duplicate"):
        await AuthoritativeAccountingService.capture_trade(
            db_session,
            external_trade_id="EXT-TRD-001",
            portfolio_id="PORT_M08",
            instrument_id="AAPL",
            transaction_type="BUY",
            quantity=Decimal("100"),
            execution_price=Decimal("200"),
            trade_date=td,
            settlement_date=sd,
        )

    pos = (
        await db_session.execute(
            select(AccountingPosition).where(
                AccountingPosition.portfolio_id == "PORT_M08",
                AccountingPosition.instrument_id == "AAPL",
            )
        )
    ).scalar_one()
    assert pos.trade_date_qty == Decimal("100")
    assert pos.settled_qty == Decimal("0")
    assert pos.unsettled_buy_qty == Decimal("100")

    # 2. Partial then full settlement
    stl_partial = await AuthoritativeAccountingService.confirm_settlement(
        db_session, buy1.trade_id, Decimal("40"), Decimal("8004")
    )
    assert stl_partial.status == "PARTIALLY_SETTLED"
    assert pos.settled_qty == Decimal("40")
    assert pos.unsettled_buy_qty == Decimal("60")

    stl_full = await AuthoritativeAccountingService.confirm_settlement(
        db_session, buy1.trade_id, Decimal("60"), Decimal("12006")
    )
    assert stl_full.status == "SETTLED"
    assert pos.settled_qty == Decimal("100")
    assert pos.unsettled_buy_qty == Decimal("0")

    # 3. Partial SELL -> FIFO Realized P&L
    # Unit cost = 20010 / 100 = 200.10; sell 40 @ 220 = 8800 gross - 5 fee; cost = 40 * 200.10 = 8004 -> PnL = 791.00
    sell1 = await AuthoritativeAccountingService.capture_trade(
        db_session,
        external_trade_id="EXT-TRD-002",
        portfolio_id="PORT_M08",
        instrument_id="AAPL",
        transaction_type="SELL",
        quantity=Decimal("40"),
        execution_price=Decimal("220"),
        trade_date=td,
        settlement_date=sd,
        commission_and_fees=Decimal("5"),
        trade_currency="USD",
    )
    assert pos.trade_date_qty == Decimal("60")
    assert pos.unsettled_sell_qty == Decimal("40")

    pnl_rec = (
        await db_session.execute(
            select(RealizedPnlRecord).where(RealizedPnlRecord.disposal_trade_id == sell1.trade_id)
        )
    ).scalar_one()
    assert pnl_rec.realized_pnl == Decimal("791.0000")

    # 4. Trade reversal preserves original record and creates linked REVERSAL
    rev = await AuthoritativeAccountingService.reverse_trade(
        db_session, sell1.trade_id, reason="Broker cancel-correct"
    )
    assert rev.original_trade_id == sell1.trade_id
    assert rev.transaction_type == "REVERSAL"


@pytest.mark.asyncio
async def test_nav_collateral_haircut_and_derivative_notional_vs_mtm(db_session):
    nav = await AuthoritativeAccountingService.calculate_nav_snapshot(
        db_session,
        portfolio_id="PORT_M08",
        valuation_date=date(2026, 12, 13),
        total_assets=Decimal("5250000"),
        total_liabilities=Decimal("240000"),
        accrued_fees=Decimal("10000"),
        reporting_currency="USD",
        units_outstanding=Decimal("50000"),
    )
    assert nav.nav == Decimal("5000000")
    assert nav.nav_per_unit == Decimal("100")

    col = await AuthoritativeAccountingService.record_collateral(
        db_session,
        portfolio_id="PORT_M08",
        record_kind="COLLATERAL_POSTED",
        counterparty="JPM_CLEARING",
        currency="USD",
        market_value=Decimal("1000000"),
        haircut_pct=Decimal("10"),
        encumbered=True,
    )
    assert col.adjusted_value == Decimal("900000")
    assert col.encumbered is True

    drv = await AuthoritativeAccountingService.register_derivative_contract(
        db_session,
        portfolio_id="PORT_M08",
        instrument_type="IRS_SWAP",
        underlying_id="SOFR_5Y",
        counterparty="GS_OTC",
        currency="USD",
        notional_amount=Decimal("10000000"),
        market_value=Decimal("145000"),
        expiry_date=date(2031, 12, 13),
    )
    assert drv.notional_amount == Decimal("10000000")
    assert drv.market_value == Decimal("145000")
