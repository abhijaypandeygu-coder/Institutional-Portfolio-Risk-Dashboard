"""M29.06 & M29.07 Cross-module integration: M07 Portfolio -> M08 Position Roll-Forward -> M09 Valuation -> M15/M25 Risk & Liquidity."""
from datetime import datetime, timezone
from decimal import Decimal
import httpx
import pytest
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.dashboard_visualization.liquidity_dashboard.schemas.liquidity_dashboard_schemas import (
    CurrentQuoteItem,
    InstrumentLiquidityScore,
)
from backend.app.modules.dashboard_visualization.liquidity_dashboard.services.liquidity_dashboard_service import (
    LiquidityDashboardService,
)
from backend.app.modules.instrument_reference_data.instrument_master.models import Instrument
from backend.app.modules.portfolio_management.position_management.models import (
    PositionBook,
    PositionSide,
    PositionSnapshot,
)
from backend.app.modules.portfolio_management.position_management.schemas import (
    PositionEventRegisterRequest,
)
from backend.app.modules.portfolio_management.position_management.services.service import (
    PositionManagementService,
)
from backend.app.modules.portfolio_management.position_valuation.models import (
    MarkPriceType,
    PositionValuation,
    ValuationStatus,
)


@pytest.mark.integration
@pytest.mark.pipeline_integration
@pytest.mark.api_integration
async def test_portfolio_position_idempotency_valuation_and_liquidity_pipeline(
    api_client: httpx.AsyncClient,
    db_session: AsyncSession,
    unique_tag: str,
    monkeypatch,
):
    """Verify M07 portfolio -> M08 idempotent trade roll-forward -> M09 valuation -> M15/M25 risk consumption."""
    # 1. M07: Create portfolio via API and verify duplicate rejection
    p_code = f"PORT_PIPE_{unique_tag}"
    create_res = await api_client.post(
        "/api/v1/portfolios",
        json={
            "portfolio_code": p_code,
            "portfolio_name": f"Integrated Multi-Asset Fund {unique_tag}",
            "short_name": f"IMF{unique_tag[:4]}",
            "base_currency": "USD",
            "market_scope": "UNITED_STATES",
        },
    )
    assert create_res.status_code == 201, create_res.text
    portfolio_id = create_res.json()["portfolio_id"]

    dup_port = await api_client.post(
        "/api/v1/portfolios",
        json={
            "portfolio_code": p_code,
            "portfolio_name": "Duplicate Portfolio",
            "short_name": "DUP",
            "base_currency": "USD",
        },
    )
    assert dup_port.status_code == 400

    # 2. Seed canonical instrument
    inst_id = f"INST_PIPE_{unique_tag}"
    sym = f"PL{unique_tag[:4]}"
    db_session.add(
        Instrument(
            instrument_id=inst_id,
            canonical_name=f"Pipeline Corp {unique_tag}",
            short_name=sym,
            instrument_type="COMMON_STOCK",
            asset_class="EQUITY",
            issue_currency="USD",
        )
    )
    await db_session.commit()

    # 3. M08: Position roll-forward (BUY 100 -> BUY 50 -> duplicate idempotency check -> SELL 30 => 120 LONG)
    pos_svc = PositionManagementService(db_session)
    idem_buy_1 = f"IDEM_BUY1_{unique_tag}"
    await pos_svc.apply_position_event(
        PositionEventRegisterRequest(
            portfolio_id=portfolio_id,
            account_id="ACC_PRIME_1",
            instrument_id=inst_id,
            event_type="TRADE_BUY",
            signed_quantity_delta=Decimal("100"),
            idempotency_key=idem_buy_1,
        )
    )
    # Re-submitting identical idempotency key must NOT double-post quantity
    try:
        await pos_svc.apply_position_event(
            PositionEventRegisterRequest(
                portfolio_id=portfolio_id,
                account_id="ACC_PRIME_1",
                instrument_id=inst_id,
                event_type="TRADE_BUY",
                signed_quantity_delta=Decimal("100"),
                idempotency_key=idem_buy_1,
            )
        )
    except ValueError:
        pass

    await pos_svc.apply_position_event(
        PositionEventRegisterRequest(
            portfolio_id=portfolio_id,
            account_id="ACC_PRIME_1",
            instrument_id=inst_id,
            event_type="TRADE_BUY",
            signed_quantity_delta=Decimal("50"),
            idempotency_key=f"IDEM_BUY2_{unique_tag}",
        )
    )
    await pos_svc.apply_position_event(
        PositionEventRegisterRequest(
            portfolio_id=portfolio_id,
            account_id="ACC_PRIME_1",
            instrument_id=inst_id,
            event_type="TRADE_SELL",
            signed_quantity_delta=Decimal("-30"),
            idempotency_key=f"IDEM_SELL1_{unique_tag}",
        )
    )

    book = (
        await db_session.execute(
            select(PositionBook).where(
                PositionBook.portfolio_id == portfolio_id,
                PositionBook.instrument_id == inst_id,
            )
        )
    ).scalar_one()
    snap = (
        await db_session.execute(
            select(PositionSnapshot)
            .where(PositionSnapshot.position_id == book.position_id)
            .order_by(desc(PositionSnapshot.snapshot_version))
            .limit(1)
        )
    ).scalar_one()
    assert snap.net_signed_quantity == Decimal("120")
    assert snap.position_side == PositionSide.LONG

    # Verify Position API reflects persisted roll-forward
    snap_api = await api_client.get(f"/api/v1/positions/{book.position_id}/snapshot")
    assert snap_api.status_code == 200
    assert Decimal(str(snap_api.json()["net_signed_quantity"])) == Decimal("120")

    # 4. M09 -> M15/M25: Persist valuation and verify downstream liquidity/exposure consumption
    now = datetime.now(timezone.utc)
    db_session.add(
        PositionValuation(
            valuation_id=f"VAL_PIPE_{unique_tag}",
            calculation_id=f"CALC_PIPE_{unique_tag}",
            portfolio_id=portfolio_id,
            account_id="ACC_PRIME_1",
            instrument_id=inst_id,
            position_side=PositionSide.LONG,
            signed_quantity=Decimal("120"),
            mark_price=Decimal("200.00"),
            mark_price_type=MarkPriceType.MID_PRICE,
            price_currency="USD",
            fx_rate_to_base=Decimal("1.0"),
            signed_market_value_native=Decimal("24000.00"),
            signed_market_value_base=Decimal("24000.00"),
            signed_cost_basis_native=Decimal("22800.00"),
            signed_cost_basis_base=Decimal("22800.00"),
            unrealized_pnl_native=Decimal("1200.00"),
            unrealized_pnl_base=Decimal("1200.00"),
            valuation_status=ValuationStatus.VALUED,
            effective_at=now,
            calculated_at=now,
        )
    )
    await db_session.commit()

    liq_svc = LiquidityDashboardService(db_session)

    async def _controlled_quote(_inst_id: str) -> CurrentQuoteItem:
        return CurrentQuoteItem(
            instrument_id=inst_id,
            symbol=sym,
            mid_price=Decimal("200.00"),
            spread_bps=Decimal("4.0"),
            currency="USD",
        )

    async def _controlled_score(_inst_id: str) -> InstrumentLiquidityScore:
        return InstrumentLiquidityScore(
            instrument_id=inst_id,
            symbol=sym,
            composite_score=Decimal("85.0"),
            liquidity_bucket="TIER_1_HIGH",
            calculated_at=now,
            adv_shares_20d=Decimal("10000"),
        )

    monkeypatch.setattr(liq_svc, "get_current_quote", _controlled_quote)
    monkeypatch.setattr(liq_svc, "get_instrument_liquidity_score", _controlled_score)

    profile = await liq_svc.get_instrument_liquidation_profile(
        inst_id, portfolio_id=portfolio_id, participation_rate=Decimal("0.10")
    )
    assert profile.is_portfolio_holding is True
    assert profile.position_direction == "LONG"
    assert profile.liquidation_direction == "SELL"
    assert profile.current_position_shares == Decimal("120")
    assert profile.current_position_notional == Decimal("24000.00")
    assert profile.scenarios[-1].shares_to_liquidate == Decimal("120")
