"""Fixtures for M29 Contract & Schema Testing Framework."""
import os
from typing import AsyncGenerator
import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine

from backend.app.core.config import settings
from backend.app.core.database import init_db
from backend.app.main import app


@pytest.fixture
def contract_auth_headers() -> dict[str, dict[str, str]]:
    return {
        "admin": {"X-API-Key": str(settings.API_KEY_ADMIN)},
        "operator": {"X-API-Key": str(settings.API_KEY_OPERATOR)},
        "readonly": {"X-API-Key": str(settings.API_KEY_READ_ONLY)},
    }


@pytest.fixture
async def contract_client() -> AsyncGenerator[httpx.AsyncClient, None]:
    await init_db()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
async def contract_postgres_engine() -> AsyncGenerator[AsyncEngine, None]:
    pg_url = os.getenv("TEST_POSTGRES_URL")
    if not pg_url:
        pytest.skip("TEST_POSTGRES_URL not set; PostgreSQL information_schema contract test runs in CI")
    eng = create_async_engine(pg_url, future=True)
    try:
        yield eng
    finally:
        await eng.dispose()
