"""M29.02 API HTTP method, OpenAPI parity, auth, pagination, and error envelope contract tests."""
import json
from pathlib import Path
from fastapi.routing import APIRoute
import httpx
import pytest

from backend.app.core.config import settings
from backend.app.main import app
from backend.app.modules.infrastructure_platform.backend_api.schemas.common_schemas import (
    APIErrorEnvelope,
)


@pytest.mark.contract
@pytest.mark.api_contract
def test_running_fastapi_routes_match_live_and_published_openapi_spec():
    """Verify every schema-included FastAPI route matches live app.openapi() and docs/api/openapi.json."""
    live_spec = app.openapi()
    live_paths = set(live_spec["paths"].keys())

    route_paths = {
        r.path
        for r in app.routes
        if isinstance(r, APIRoute) and r.include_in_schema
    }
    assert route_paths == live_paths

    published_path = Path(__file__).resolve().parents[4] / "docs" / "api" / "openapi.json"
    published_spec = json.loads(published_path.read_text(encoding="utf-8"))
    assert set(published_spec["paths"].keys()) == live_paths


@pytest.mark.contract
@pytest.mark.api_contract
async def test_http_method_error_envelopes_auth_and_secret_non_leakage(
    contract_client: httpx.AsyncClient,
    contract_auth_headers: dict[str, dict[str, str]],
):
    """Verify 401, 403, 404, 405, and 422 conform to APIErrorEnvelope without leaking secrets."""
    # 1. Unsupported HTTP method on collection endpoint -> 405
    r_405 = await contract_client.delete("/api/v1/feeds")
    assert r_405.status_code == 405
    APIErrorEnvelope.model_validate(r_405.json())

    # 2. Unknown route -> 404 RESOURCE_NOT_FOUND
    r_404 = await contract_client.get("/api/v1/non-existent-contract-route")
    assert r_404.status_code == 404
    e_404 = APIErrorEnvelope.model_validate(r_404.json())
    assert e_404.error["code"] == "RESOURCE_NOT_FOUND"
    assert "request_id" in e_404.error

    # 3. Missing credentials -> 401 UNAUTHENTICATED
    r_401 = await contract_client.post("/api/v1/feeds", json={})
    assert r_401.status_code == 401
    e_401 = APIErrorEnvelope.model_validate(r_401.json())
    assert e_401.error["code"] == "UNAUTHENTICATED"

    # 4. Insufficient role -> 403 UNAUTHORIZED_ACCESS
    r_403 = await contract_client.post(
        "/api/v1/feeds", json={}, headers=contract_auth_headers["readonly"]
    )
    assert r_403.status_code == 403
    e_403 = APIErrorEnvelope.model_validate(r_403.json())
    assert e_403.error["code"] == "UNAUTHORIZED_ACCESS"

    # 5. Validation error -> 422 VALIDATION_ERROR with structured field locations
    r_422 = await contract_client.post(
        "/api/v1/feeds",
        json={"feed_code": "!", "feed_name": "A"},
        headers=contract_auth_headers["operator"],
    )
    assert r_422.status_code == 422
    e_422 = APIErrorEnvelope.model_validate(r_422.json())
    assert e_422.error["code"] == "VALIDATION_ERROR"
    assert isinstance(e_422.error["details"], list) and len(e_422.error["details"]) >= 1

    # Zero secret or traceback leakage across all error responses
    for resp in (r_405, r_404, r_401, r_403, r_422):
        raw = resp.text
        assert "Traceback (most recent call last)" not in raw
        assert str(settings.SECRET_KEY) not in raw
        assert str(settings.API_KEY_ADMIN) not in raw


@pytest.mark.contract
@pytest.mark.api_contract
async def test_pagination_query_parameter_bounds_contract(
    contract_client: httpx.AsyncClient,
    contract_auth_headers: dict[str, dict[str, str]],
):
    """Verify pagination limit/offset constraints enforce maximum page size and non-negative offset."""
    valid = await contract_client.get(
        "/api/v1/instruments/?limit=5&offset=0",
        headers=contract_auth_headers["readonly"],
    )
    assert valid.status_code == 200
    items = valid.json()
    assert isinstance(items, list) and len(items) <= 5

    # Exceeding max page size (le=200) or negative offset -> 422 VALIDATION_ERROR
    too_large = await contract_client.get(
        "/api/v1/instruments/?limit=999",
        headers=contract_auth_headers["readonly"],
    )
    assert too_large.status_code == 422
    neg_offset = await contract_client.get(
        "/api/v1/instruments/?offset=-1",
        headers=contract_auth_headers["readonly"],
    )
    assert neg_offset.status_code == 422
