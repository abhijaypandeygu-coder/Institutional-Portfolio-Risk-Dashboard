"""Initial baseline schema for M01-M30 modular monolith.

Revision ID: 0001_baseline
Revises: None
Create Date: 2026-12-14
"""
from typing import Sequence, Union
from alembic import op

from backend.app.core.database import Base, _ensure_additive_columns, _import_all_models

revision: str = "0001_baseline"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    _import_all_models()
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind, checkfirst=True)
    _ensure_additive_columns(bind)


def downgrade() -> None:
    _import_all_models()
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind, checkfirst=True)
