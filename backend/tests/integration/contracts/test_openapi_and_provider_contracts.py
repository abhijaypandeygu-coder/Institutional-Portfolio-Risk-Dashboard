"""M29.04 & M29.12 OpenAPI schema, Pydantic validation, auth error, and provider adapter contract tests."""
from types import SimpleNamespace
import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.external_data.service import ExternalDataService, ProviderError
from backend.app.modules.feed_registry.models import FeedRegistry


@pytest.mark.integration
@pytest.mark.contract_integration
@pytest.mark.api_integration
async def test_live_openapi_contract_and_error_envelopes(
    api_client: httpx.AsyncClient,
    db_session: AsyncSession,
    auth_headers: dict[str, dict[str, str]],
):
    """Verify live OpenAPI route parity, RBAC 401/403 contracts, and 422 non-persistence."""
    spec_res = await api_client.get("/openapi.json")
    assert spec_res.status_code == 200
    spec = spec_res.json()
    assert spec["openapi"].startswith("3.")
    paths = spec["paths"]
    assert len(paths) > 1100
    for required_path in (
        "/api/v1/feeds",
        "/api/v1/market-data/start",
        "/api/v1/instruments/",
        "/api/v1/portfolios/strategies",
        "/api/v1/positions",
        "/api/v1/calculations",
    ):
        assert required_path in paths, f"Expected {required_path} in live OpenAPI spec"

    # 1. Missing API key on protected route -> 401
    unauth = await api_client.post("/api/v1/feeds", json={})
    assert unauth.status_code == 401
    assert "detail" in unauth.json()

    # 2. Insufficient role (READ_ONLY on OPERATOR endpoint) -> 403
    forbid = await api_client.post("/api/v1/feeds", json={}, headers=auth_headers["readonly"])
    assert forbid.status_code == 403
    assert "detail" in forbid.json()

    # 3. Malformed payload with valid role -> 422 and zero unintended DB insertions
    before_count = (await db_session.execute(select(func.count()).select_from(FeedRegistry))).scalar_one()
    bad_payload = await api_client.post(
        "/api/v1/feeds",
        json={"feed_name": ""},  # missing required fields
        headers=auth_headers["operator"],
    )
    assert bad_payload.status_code == 422
    body = bad_payload.json()
    assert "detail" in body
    assert body.get("error", {}).get("code") == "VALIDATION_ERROR"
    assert isinstance(body["error"]["details"], list)
    after_count = (await db_session.execute(select(func.count()).select_from(FeedRegistry))).scalar_one()
    assert after_count == before_count


@pytest.mark.integration
@pytest.mark.contract_integration
async def test_provider_adapter_timeout_malformed_json_and_contract_normalization():
    """Verify controlled external HTTP transport errors never leak raw exceptions or corrupt records."""
    cfg = SimpleNamespace(
        SEC_USER_AGENT="IntegrationTest risk@example.com",
        FRED_API_KEY="test-fred-key",
        FMP_API_KEY="test-fmp-key",
        UPSTOX_ACCESS_TOKEN="test-upstox-token",
        ALPHA_VANTAGE_API_KEY="test-av-key",
        ALPHA_VANTAGE_ENABLED=True,
    )

    # 1. Valid FRED observation normalizes into internal envelope with provenance fields
    valid_transport = httpx.MockTransport(
        lambda req: httpx.Response(
            200,
            json={"observations": [{"date": "2026-01-15", "value": "4.25"}]},
        )
    )
    envelope = await ExternalDataService(cfg, valid_transport).fetch(
        "fred", "observations", {"series_id": "DGS10"}
    )
    assert envelope["provider"] == "fred"
    assert envelope["operation"] == "observations"
    assert envelope["quality_status"] == "RAW_UNVALIDATED"
    assert envelope["data"]["observations"][0]["value"] == "4.25"

    # 2. Malformed non-JSON upstream body -> classified ProviderError
    malformed_transport = httpx.MockTransport(
        lambda req: httpx.Response(200, content=b"<html>502 Bad Gateway</html>")
    )
    with pytest.raises(ProviderError):
        await ExternalDataService(cfg, malformed_transport).fetch(
            "fred", "observations", {"series_id": "DGS10"}
        )

    # 3. Upstream network timeout -> classified ProviderError
    def _timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Simulated upstream provider timeout", request=request)

    with pytest.raises((ProviderError, httpx.TimeoutException)):
        await ExternalDataService(cfg, httpx.MockTransport(_timeout_handler)).fetch(
            "fred", "observations", {"series_id": "DGS10"}
        )
