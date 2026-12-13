import pytest
from pydantic import ValidationError

from backend.app.core.config import Settings, settings
from backend.app.core.database import Base, engine, init_db


def test_production_rejects_missing_secrets_and_sqlite():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, ENVIRONMENT="production")

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DATABASE_URL="sqlite+aiosqlite:///./feed_registry.db",
            SECRET_KEY="x" * 32,
            API_KEY_ADMIN="a" * 32,
            API_KEY_OPERATOR="o" * 32,
            API_KEY_READ_ONLY="r" * 32,
        )


def test_production_accepts_valid_environment_configuration(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost:5432/riskdb")
    cfg = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/riskdb",
        SECRET_KEY="prod_signing_key_" + "a" * 24,
        API_KEY_ADMIN="prod_admin_key_" + "b" * 24,
        API_KEY_OPERATOR="prod_operator_key_" + "c" * 24,
        API_KEY_READ_ONLY="prod_readonly_key_" + "d" * 24,
    )
    assert cfg.ENVIRONMENT == "production"
    assert cfg.SECRET_KEY.startswith("prod_signing_key_")


def test_development_generates_ephemeral_non_hardcoded_secrets():
    cfg = Settings(_env_file=None, ENVIRONMENT="development")
    assert cfg.SECRET_KEY and len(cfg.SECRET_KEY) >= 24
    assert "dev_secret_key_change_in_production" not in cfg.SECRET_KEY
    assert "admin_dev_secret_key" not in cfg.API_KEY_ADMIN


@pytest.mark.asyncio
async def test_test_suite_uses_isolated_database():
    assert "feed_registry.db" not in str(settings.DATABASE_URL)
    assert "feed_registry.db" not in str(engine.url)
    await init_db()
    assert len(Base.metadata.tables) > 800
