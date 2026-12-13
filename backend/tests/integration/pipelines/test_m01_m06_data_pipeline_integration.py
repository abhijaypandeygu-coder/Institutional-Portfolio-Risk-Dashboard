"""M29.05 Cross-module integration: M01 Feed Registry -> M04 Instrument Master -> M02 Ingestion -> M03 Quality."""
import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.feed_registry.models import FeedRegistry
from backend.app.modules.instrument_reference_data.instrument_master.models import Instrument


@pytest.mark.integration
@pytest.mark.pipeline_integration
@pytest.mark.api_integration
async def test_provider_to_ingestion_validation_and_instrument_pipeline(
    api_client: httpx.AsyncClient,
    db_session: AsyncSession,
    auth_headers: dict[str, dict[str, str]],
    unique_tag: str,
):
    """Verify end-to-end M01 -> M04 -> M02 -> M03 pipeline and failure isolation."""
    # 1. M01: Register feed via API and verify database persistence
    feed_code = f"FEED_INT_{unique_tag}"
    feed_res = await api_client.post(
        "/api/v1/feeds",
        headers=auth_headers["operator"],
        json={
            "feed_code": feed_code,
            "feed_name": f"Integration Feed {unique_tag}",
            "category": "SIMULATED",
            "asset_class": "EQUITIES",
            "transport_protocol": "SIMULATED",
            "capabilities": {"depth": 5, "tick_by_tick": True, "snapshots": True},
        },
    )
    assert feed_res.status_code == 201, feed_res.text
    feed_data = feed_res.json()
    assert feed_data["feed_code"] == feed_code

    persisted_feed = (
        await db_session.execute(select(FeedRegistry).where(FeedRegistry.feed_code == feed_code))
    ).scalar_one_or_none()
    assert persisted_feed is not None

    # Duplicate feed_code must fail without creating duplicate rows
    dup_feed = await api_client.post(
        "/api/v1/feeds",
        headers=auth_headers["operator"],
        json={
            "feed_code": feed_code,
            "feed_name": "Duplicate Feed",
            "category": "SIMULATED",
            "asset_class": "EQUITIES",
            "transport_protocol": "SIMULATED",
        },
    )
    assert dup_feed.status_code in (400, 409)

    # 2. M04: Create canonical instrument & reject invalid ISIN checksum
    bad_isin = await api_client.post(
        "/api/v1/instruments/",
        headers=auth_headers["operator"],
        json={
            "canonical_name": "Bad ISIN Corp",
            "short_name": f"BAD{unique_tag[:4]}",
            "isin": "US0378331009",  # invalid check digit (valid Apple ISIN ends in 5)
            "issue_currency": "USD",
        },
    )
    assert bad_isin.status_code == 422

    sym = f"EQ{unique_tag[:5]}"
    inst_res = await api_client.post(
        "/api/v1/instruments/",
        headers=auth_headers["operator"],
        json={
            "canonical_name": f"Pipeline Equity {unique_tag}",
            "short_name": sym,
            "instrument_type": "COMMON_STOCK",
            "asset_class": "EQUITY",
            "issue_currency": "INR",
        },
    )
    assert inst_res.status_code == 201, inst_res.text
    inst_id = inst_res.json()["instrument_id"]

    persisted_inst = (
        await db_session.execute(select(Instrument).where(Instrument.instrument_id == inst_id))
    ).scalar_one_or_none()
    assert persisted_inst is not None and persisted_inst.issue_currency == "INR"

    # 3. M02: Start simulated ingestion for the registered feed & instrument
    ing_res = await api_client.post(
        "/api/v1/market-data/start",
        headers=auth_headers["operator"],
        json={
            "feed_id": feed_code,
            "instruments": [sym],
            "channels": ["TICK"],
            "provider_type": "SIMULATOR",
        },
    )
    assert ing_res.status_code == 200, ing_res.text
    assert ing_res.json()["feed_id"] == feed_code

    # 4. M03: Validate incoming price observations (valid accepted vs negative rejected)
    valid_obs = await api_client.post(
        "/api/v1/quality/price-validation/validate",
        headers=auth_headers["operator"],
        json={
            "instrument_id": inst_id,
            "feed_id": feed_code,
            "provider_id": "SIMULATOR",
            "exchange": "NSE",
            "observation_type": "TICK",
            "price_field": "last_traded_price",
            "raw_price": "2450.50",
            "currency": "INR",
        },
    )
    assert valid_obs.status_code == 200, valid_obs.text
    valid_body = valid_obs.json()
    assert valid_body["validation_status"] in ("ACCEPTED", "ACCEPTED_WITH_WARNING")
    assert valid_body["is_downstream_eligible"] is True

    invalid_obs = await api_client.post(
        "/api/v1/quality/price-validation/validate",
        headers=auth_headers["operator"],
        json={
            "instrument_id": inst_id,
            "feed_id": feed_code,
            "provider_id": "SIMULATOR",
            "exchange": "NSE",
            "observation_type": "TICK",
            "price_field": "last_traded_price",
            "raw_price": "-99.00",
            "currency": "INR",
        },
    )
    assert invalid_obs.status_code == 200, invalid_obs.text
    invalid_body = invalid_obs.json()
    assert invalid_body["validation_status"] in ("REJECTED", "QUARANTINED")
    assert invalid_body["is_downstream_eligible"] is False
