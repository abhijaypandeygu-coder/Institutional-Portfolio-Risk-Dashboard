"""Core application settings and environment loader for M01 and M02."""
import os
import secrets
from typing import Optional
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PRODUCTION_ENVIRONMENTS = {"production", "production_local", "staging", "prod"}
_FORBIDDEN_SECRET_PREFIXES = ("dev_secret", "admin_dev", "operator_dev", "readonly_dev", "change_me", "your_")


class Settings(BaseSettings):
    """Institutional Portfolio Risk Dashboard - Core Settings."""
    APP_NAME: str = Field(default="Institutional Portfolio Risk Dashboard", description="Service name")
    ENVIRONMENT: str = Field(default="development", description="Environment: development, staging, production")
    LOG_LEVEL: str = Field(default="INFO", description="Standard logging level")
    APP_HOST: str = Field(default="0.0.0.0", description="API bind host")
    APP_PORT: int = Field(default=8000, description="API bind port")
    SECRET_KEY: Optional[str] = Field(default=None, description="Signing key (required via env in production)")

    # Database URLs
    DATABASE_URL: str = Field(
        default="sqlite+aiosqlite:///./feed_registry.db",
        description="Async database connection string"
    )
    SYNC_DATABASE_URL: str = Field(
        default="sqlite:///./feed_registry.db",
        description="Sync database connection string"
    )

    # API Keys for RBAC (Admin, Operator, ReadOnly) - required via env in production
    API_KEY_ADMIN: Optional[str] = Field(default=None, description="Admin API key")
    API_KEY_OPERATOR: Optional[str] = Field(default=None, description="Operator API key")
    API_KEY_READ_ONLY: Optional[str] = Field(default=None, description="Read-only API key")

    # Secret Reference Provider Backend: 'ENV', 'VAULT', 'KEYRING'
    SECRETS_PROVIDER_BACKEND: str = Field(default="ENV", description="Secrets provider backend driver")

    # --------------------------------------------------------------------------
    # Alpha Vantage Configuration (M02 Provider Integration Addendum)
    # --------------------------------------------------------------------------
    ALPHA_VANTAGE_API_KEY: Optional[str] = Field(default=None, description="Alpha Vantage API key")
    ALPHA_VANTAGE_BASE_URL: str = Field(default="https://www.alphavantage.co/query", description="Alpha Vantage API endpoint")
    ALPHA_VANTAGE_PLAN: str = Field(default="free", description="Alpha Vantage subscription plan (free/premium)")
    ALPHA_VANTAGE_DAILY_CALL_BUDGET: int = Field(default=20, ge=1, le=1000, description="Internal safety call budget per day")
    ALPHA_VANTAGE_ENABLED: bool = Field(default=True, description="Enable Alpha Vantage provider adapter")

    MARKET_DATA_SIMULATOR_ENABLED: bool = Field(default=True, description="Enable simulated real-time provider")
    MARKET_DATA_DEFAULT_PROVIDER: str = Field(default="alpha_vantage", description="Default market data provider")

    SEC_USER_AGENT: Optional[str] = None
    FRED_API_KEY: Optional[str] = None
    FMP_API_KEY: Optional[str] = None
    UPSTOX_ACCESS_TOKEN: Optional[str] = None
    UPSTOX_ALLOW_30_LEVEL: bool = False
    ALPACA_API_KEY: Optional[str] = None
    ALPACA_API_SECRET: Optional[str] = None
    ALPACA_DATA_URL: str = "https://data.alpaca.markets"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    @model_validator(mode="after")
    def _validate_environment_secrets(self) -> "Settings":
        env_name = (self.ENVIRONMENT or "development").strip().lower()
        secret_fields = ("SECRET_KEY", "API_KEY_ADMIN", "API_KEY_OPERATOR", "API_KEY_READ_ONLY")

        if env_name in _PRODUCTION_ENVIRONMENTS:
            missing = [name for name in secret_fields if not getattr(self, name)]
            if missing:
                raise ValueError(
                    f"Production environment '{self.ENVIRONMENT}' requires environment variables: {', '.join(missing)}"
                )
            for name in secret_fields:
                val = str(getattr(self, name) or "").strip()
                if len(val) < 16 or val.lower().startswith(_FORBIDDEN_SECRET_PREFIXES):
                    raise ValueError(
                        f"Insecure or placeholder value for '{name}' in '{self.ENVIRONMENT}' environment"
                    )
            if env_name == "production" and "sqlite" in self.DATABASE_URL.lower():
                raise ValueError("Production environment requires a non-SQLite DATABASE_URL")
            if "DATABASE_URL" not in os.environ and self.model_config.get("env_file") is None:
                raise ValueError("DATABASE_URL must be configured via environment in production")
        else:
            for name in secret_fields:
                if not getattr(self, name):
                    setattr(self, name, secrets.token_urlsafe(32))
        return self


settings = Settings()
