"""Alembic environment configuration wired to SQLAlchemy Base.metadata."""
import os
from alembic import context
from sqlalchemy import create_engine, pool

from backend.app.core.config import settings
from backend.app.core.database import Base, _import_all_models

config = context.config
_import_all_models()
target_metadata = Base.metadata


def _resolve_sync_url() -> str:
    override = config.get_main_option("sqlalchemy.url")
    env_sync = os.getenv("SYNC_DATABASE_URL")
    env_async = os.getenv("DATABASE_URL")
    raw = env_sync or env_async or override or settings.SYNC_DATABASE_URL
    return (
        raw.replace("postgresql+asyncpg://", "postgresql+psycopg2://")
        .replace("sqlite+aiosqlite://", "sqlite://")
    )


def run_migrations_offline() -> None:
    context.configure(
        url=_resolve_sync_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = config.attributes.get("connection", None)
    if connectable is None:
        engine = create_engine(_resolve_sync_url(), poolclass=pool.NullPool)
        with engine.connect() as connection:
            context.configure(connection=connection, target_metadata=target_metadata)
            with context.begin_transaction():
                context.run_migrations()
        engine.dispose()
    else:
        context.configure(connection=connectable, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
