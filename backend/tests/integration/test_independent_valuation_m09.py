from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from backend.app.core.database import Base
from backend.app.modules.cross_asset_valuation.ipv_controls import IpvControlsService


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
async def test_source_independence_and_outlier_stale_controls(db_session):
    await IpvControlsService.register_price_source(
        db_session,
        source_code="NSE_OFFICIAL",
        provider_name="National Stock Exchange",
        source_type="EXCHANGE_OFFICIAL",
        independence_class="INDEPENDENT_EXCHANGE",
        upstream_dependency="NSE_FEED",
        priority_rank=1,
    )
    await IpvControlsService.register_price_source(
        db_session,
        source_code="VENDOR_MIRROR",
        provider_name="Vendor Mirror",
        source_type="VENDOR",
        independence_class="SAME_UPSTREAM_FEED",
        upstream_dependency="NSE_FEED",
        priority_rank=2,
    )
    await IpvControlsService.register_price_source(
        db_session,
        source_code="BLOOMBERG_EVAL",
        provider_name="Bloomberg BVAL",
        source_type="EVALUATED",
        independence_class="INDEPENDENT_VENDOR",
        upstream_dependency="BVAL_COMPOSITE",
        priority_rank=3,
    )

    # Same upstream dependency must NOT be treated as independent
    not_ind = await IpvControlsService.verify_source_independence(
        db_session, "NSE_OFFICIAL", "VENDOR_MIRROR"
    )
    assert not_ind["independent"] is False

    ind = await IpvControlsService.verify_source_independence(
        db_session, "NSE_OFFICIAL", "BLOOMBERG_EVAL"
    )
    assert ind["independent"] is True

    # Outlier detection flags for review (does not auto-discard), ignores explained CA move
    outlier = await IpvControlsService.check_price_outlier(
        db_session,
        instrument_id="RELIANCE.NS",
        observed_price=Decimal("3200"),
        reference_price=Decimal("2800"),
        threshold_pct=Decimal("5.0"),
        corporate_action_adjusted=False,
    )
    assert outlier is not None
    assert outlier.status == "DETECTED"

    # Stale check respects market holidays
    holiday_res = await IpvControlsService.check_stale_price(
        db_session,
        instrument_id="RELIANCE.NS",
        observed_price=Decimal("2800"),
        price_age_minutes=600,
        max_age_minutes=30,
        is_market_holiday=True,
        market_session_open=False,
    )
    assert holiday_res["stale"] is False

    active_stale = await IpvControlsService.check_stale_price(
        db_session,
        instrument_id="RELIANCE.NS",
        observed_price=Decimal("2800"),
        price_age_minutes=90,
        max_age_minutes=30,
        is_market_holiday=False,
        market_session_open=True,
    )
    assert active_stale["stale"] is True


@pytest.mark.asyncio
async def test_override_sod_expiry_and_valuation_cutoff(db_session):
    now = datetime.now(timezone.utc)
    with pytest.raises(ValueError, match="reason"):
        await IpvControlsService.submit_override(
            db_session,
            instrument_id="AAPL",
            valuation_date=date(2026, 12, 13),
            currency="USD",
            original_price=Decimal("220.00"),
            proposed_price=Decimal("221.50"),
            reason="",
            evidence_ref="doc://broker-quote-1",
            requester_id="analyst-1",
            expires_at=now + timedelta(hours=4),
        )

    req = await IpvControlsService.submit_override(
        db_session,
        instrument_id="AAPL",
        valuation_date=date(2026, 12, 13),
        currency="USD",
        original_price=Decimal("220.00"),
        proposed_price=Decimal("221.50"),
        reason="Stale vendor close; verified against NASDAQ official auction",
        evidence_ref="doc://nasdaq-close-20261213",
        requester_id="analyst-1",
        expires_at=now + timedelta(hours=4),
    )
    assert req.original_price == Decimal("220.00")

    # Self-approval blocked
    with pytest.raises(ValueError, match="Separation of duties"):
        await IpvControlsService.approve_override(db_session, req.override_id, "analyst-1", now_utc=now)

    approved = await IpvControlsService.approve_override(
        db_session, req.override_id, "val-controller-2", now_utc=now
    )
    assert approved.status == "APPROVED"

    # Valuation cutoff check
    late = IpvControlsService.validate_valuation_cutoff(
        exchange="NSE",
        observation_ts_utc=now + timedelta(minutes=10),
        cutoff_ts_utc=now,
    )
    assert late["accepted"] is False
    assert late["late_data"] is True
