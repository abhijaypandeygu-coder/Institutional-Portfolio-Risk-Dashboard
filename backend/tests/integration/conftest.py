"""Shared fixtures for M29 Integration Testing Framework."""
import os
from typing import AsyncGenerator
import uuid
import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from backend.app.core.config import settings
from backend.app.core.database import AsyncSessionLocal, init_db
from backend.app.main import app


@pytest.fixture
def unique_tag() -> str:
    """Short unique deterministic-safe suffix for isolated integration records."""
    return uuid.uuid4().hex[:8].upper()


@pytest.fixture
def auth_headers() -> dict[str, dict[str, str]]:
    """RBAC API-key header sets matching active test configuration."""
    return {
        "admin": {"X-API-Key": str(settings.API_KEY_ADMIN)},
        "operator": {"X-API-Key": str(settings.API_KEY_OPERATOR)},
        "readonly": {"X-API-Key": str(settings.API_KEY_READ_ONLY)},
    }


@pytest.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Provide an initialized database session against the isolated test database."""
    await init_db()
    async with AsyncSessionLocal() as session:
        yield session


@pytest.fixture
async def api_client() -> AsyncGenerator[httpx.AsyncClient, None]:
    """Provide an HTTPX AsyncClient wired directly to the live FastAPI application and test DB."""
    await init_db()
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


@pytest.fixture
async def postgres_engine() -> AsyncGenerator[AsyncEngine, None]:
    """
    Connect to a dedicated PostgreSQL test database when TEST_POSTGRES_URL is set.
    Skips with a documented reason when local PostgreSQL is unavailable (runs in CI postgres job).
    """
    pg_url = os.getenv("TEST_POSTGRES_URL")
    if not pg_url:
        pytest.skip(
            "TEST_POSTGRES_URL not set; PostgreSQL-dialect integration suite executes in CI postgres service job"
        )
    eng = create_async_engine(pg_url, future=True)
    try:
        yield eng
    finally:
        await eng.dispose()
