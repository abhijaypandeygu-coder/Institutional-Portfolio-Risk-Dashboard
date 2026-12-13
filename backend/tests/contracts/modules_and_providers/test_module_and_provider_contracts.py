"""M29.05 Internal module producer-consumer contracts & M29.06 External provider drift contracts."""
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4
import httpx
import pytest

from backend.app.modules.external_data.service import ExternalDataService, ProviderError
from backend.app.modules.feed_registry.schemas import FeedCapabilities, FeedResponse
from backend.app.modules.market_data_ingestion.router import StartIngestionRequest
from backend.app.modules.market_data_quality.price_validation.schemas import (
    PriceObservationInput,
)
from backend.app.modules.portfolio_management.position_management.models import PositionSide
from backend.app.modules.portfolio_management.position_management.schemas import (
    PositionSnapshotResponse,
)
from backend.app.modules.portfolio_management.position_valuation.models import (
    MarkPriceType,
    PositionValuation,
    ValuationStatus,
)
from backend.app.modules.quality_validation.contract_testing import (
    detect_provider_payload_drift,
)


@pytest.mark.contract
@pytest.mark.module_contract
def test_m01_feed_producer_to_m02_ingestion_and_m03_validation_consumer_contracts():
    """Pass serialized M01 FeedResponse into M02 StartIngestionRequest and M03 PriceObservationInput."""
    now = datetime(2026, 6, 15, 9, 15, tzinfo=timezone.utc)
    m01_feed = FeedResponse(
        id=uuid4(),
        feed_code="NSE_EQUITY_L2",
        feed_name="NSE Equity Level 2 Feed",
        description="Primary NSE feed",
        category="DIRECT_EXCHANGE",
        asset_class="EQUITIES",
        transport_protocol="WEBSOCKET",
        capabilities=FeedCapabilities(depth=5, tick_by_tick=True, snapshots=True).model_dump(),
        desired_state="ACTIVE",
        record_status="ACTIVE",
        current_version=1,
        is_primary_eligible=True,
        is_backup_eligible=False,
        metadata_json={"market": "NSE"},
        created_at=now,
        updated_at=now,
    )
    serialized_m01 = m01_feed.model_dump(mode="json")

    # Consumer 1 (M02): StartIngestionRequest consumes feed_code -> feed_id
    m02_req = StartIngestionRequest.model_validate(
        {
            "feed_id": serialized_m01["feed_code"],
            "instruments": ["RELIANCE", "TCS"],
            "channels": ["TICK", "ORDER_BOOK_L2"],
            "provider_type": "SIMULATOR",
        }
    )
    assert m02_req.feed_id == "NSE_EQUITY_L2"

    # Consumer 2 (M03): PriceObservationInput consumes feed_id, instrument_id, currency, UTC timestamp
    m03_input = PriceObservationInput.model_validate(
        {
            "instrument_id": m02_req.instruments[0],
            "feed_id": m02_req.feed_id,
            "provider_id": m02_req.provider_type,
            "exchange": serialized_m01["metadata_json"]["market"],
            "observation_type": "TICK",
            "price_field": "last_traded_price",
            "raw_price": "2850.25",
            "currency": "INR",
            "observation_timestamp": serialized_m01["updated_at"],
        }
    )
    assert m03_input.feed_id == "NSE_EQUITY_L2"
    assert m03_input.currency == "INR"
    assert m03_input.observation_timestamp.tzinfo is not None


@pytest.mark.contract
@pytest.mark.module_contract
def test_m08_position_snapshot_producer_to_m09_valuation_consumer_contract():
    """Verify M08 PositionSnapshotResponse serialized fields satisfy M09 PositionValuation input requirements."""
    now = datetime(2026, 6, 15, 16, 0, tzinfo=timezone.utc)
    m08_snap = PositionSnapshotResponse(
        snapshot_id="SNAP_CTR_01",
        position_id="POS_CTR_01",
        portfolio_id="PORT_CTR_01",
        account_id="ACC_CTR_01",
        instrument_id="INST_AAPL",
        listing_id="NASDAQ_AAPL",
        position_side=PositionSide.SHORT,
        gross_long_quantity=Decimal("0"),
        gross_short_quantity=Decimal("250.5"),
        net_signed_quantity=Decimal("-250.5"),
        settled_quantity=Decimal("-250.5"),
        unsettled_quantity=Decimal("0"),
        economic_quantity=Decimal("-250.5"),
        available_quantity=Decimal("0"),
        reserved_quantity=Decimal("0"),
        restricted_quantity=Decimal("0"),
        borrowed_quantity=Decimal("250.5"),
        effective_timestamp=now,
        recorded_at=now,
        last_applied_event_id="EVT_01",
        snapshot_version=3,
    )
    payload = m08_snap.model_dump(mode="json")

    # Consumer (M09): PositionValuation preserves exact Decimal sign, direction, and canonical IDs
    qty = Decimal(str(payload["net_signed_quantity"]))
    mark = Decimal("200.00")
    mv = qty * mark
    m09_val = PositionValuation(
        valuation_id="VAL_CTR_01",
        calculation_id="CALC_CTR_01",
        portfolio_id=payload["portfolio_id"],
        account_id=payload["account_id"],
        instrument_id=payload["instrument_id"],
        listing_id=payload["listing_id"],
        position_side=PositionSide(payload["position_side"]),
        signed_quantity=qty,
        mark_price=mark,
        mark_price_type=MarkPriceType.MID_PRICE,
        price_currency="USD",
        fx_rate_to_base=Decimal("1.0"),
        signed_market_value_native=mv,
        signed_market_value_base=mv,
        signed_cost_basis_native=Decimal("-48000.00"),
        signed_cost_basis_base=Decimal("-48000.00"),
        unrealized_pnl_native=Decimal("-2100.00"),
        unrealized_pnl_base=Decimal("-2100.00"),
        valuation_status=ValuationStatus.VALUED,
        effective_at=datetime.fromisoformat(payload["effective_timestamp"].replace("Z", "+00:00")),
        calculated_at=now,
    )
    assert m09_val.signed_quantity == Decimal("-250.5")
    assert m09_val.position_side == PositionSide.SHORT
    assert m09_val.signed_market_value_base == Decimal("-50100.000")


@pytest.mark.contract
@pytest.mark.provider_contract
async def test_external_provider_schema_drift_classification_and_rejection():
    """Verify provider payload drift detection and adapter rejection of breaking schema drift."""
    fred_required = {"date": str, "value": str}

    # 1. Exact baseline payload -> COMPATIBLE
    d_exact = detect_provider_payload_drift(
        fred_required, {"date": "2026-06-15", "value": "4.25"}, optional_fields={"realtime_start"}
    )
    assert d_exact["drift_status"] == "COMPATIBLE"

    # 2. Upstream adds non-breaking metadata field -> COMPATIBLE_EXTENSION
    d_ext = detect_provider_payload_drift(
        fred_required, {"date": "2026-06-15", "value": "4.25", "revision_tag": "PRELIM"}
    )
    assert d_ext["drift_status"] == "COMPATIBLE_EXTENSION"
    assert d_ext["unexpected_fields"] == ["revision_tag"]

    # 3. Upstream renames 'value' -> 'rate_val' or changes type -> BREAKING_DRIFT
    d_break = detect_provider_payload_drift(
        fred_required, {"date": "2026-06-15", "rate_val": 4.25}
    )
    assert d_break["drift_status"] == "BREAKING_DRIFT"
    assert "value" in d_break["missing_required_fields"]

    # 4. ExternalDataService rejects drifted top-level schema as UNEXPECTED_PROVIDER_SCHEMA
    cfg = SimpleNamespace(
        SEC_USER_AGENT="ContractSuite test@example.com",
        FRED_API_KEY="k",
        FMP_API_KEY="k",
        UPSTOX_ACCESS_TOKEN="t",
        ALPHA_VANTAGE_API_KEY="k",
        ALPHA_VANTAGE_ENABLED=True,
    )
    drifted_transport = httpx.MockTransport(
        lambda req: httpx.Response(200, json={"series_data_v2": [{"date": "2026-06-15", "rate": 4.25}]})
    )
    with pytest.raises(ProviderError) as exc:
        await ExternalDataService(cfg, drifted_transport).fetch(
            "fred", "observations", {"series_id": "DGS10"}
        )
    assert exc.value.code == "UNEXPECTED_PROVIDER_SCHEMA"
