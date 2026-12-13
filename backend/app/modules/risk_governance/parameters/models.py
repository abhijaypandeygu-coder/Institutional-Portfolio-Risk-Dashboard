"""SQLAlchemy 2.x Models for M20 Risk Parameter Governance."""
import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, Date, DateTime, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RiskParameterConfig(Base):
    """Versioned, governed risk calculation parameter configuration."""
    __tablename__ = "m20_risk_parameter_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    config_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"RPCFG_{uuid.uuid4().hex[:10].upper()}"
    )
    config_family_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    portfolio_scope: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    methodology: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    confidence_level: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)  # e.g. 0.9500, 0.9900
    holding_horizon_days: Mapped[int] = mapped_column(Integer, nullable=False)  # e.g. 1, 5, 10, 20
    lookback_observations: Mapped[int] = mapped_column(Integer, nullable=False)  # e.g. 30, 60, 90, 126, 252, 500
    min_observations_required: Mapped[int] = mapped_column(Integer, default=30, nullable=False)

    return_frequency: Mapped[str] = mapped_column(String(16), default="DAILY", nullable=False)
    weighting_scheme: Mapped[str] = mapped_column(String(16), default="EQUAL", nullable=False)
    ewma_lambda: Mapped[Optional[Decimal]] = mapped_column(Numeric(6, 4), nullable=True)
    missing_data_policy: Mapped[str] = mapped_column(String(32), default="FAIL_UNAVAILABLE", nullable=False)
    distribution_assumption: Mapped[str] = mapped_column(String(32), default="EMPIRICAL", nullable=False)

    allow_sqrt_t_scaling: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    scaling_justification: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    created_by: Mapped[str] = mapped_column(String(64), nullable=False)
    approval_status: Mapped[str] = mapped_column(String(32), default="DRAFT", nullable=False)
    approved_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class RiskParameterChangeLog(Base):
    """Immutable audit log of risk parameter configuration changes."""
    __tablename__ = "m20_risk_parameter_changelog"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    config_family_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    from_version: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    to_version: Mapped[int] = mapped_column(Integer, nullable=False)
    changed_by: Mapped[str] = mapped_column(String(64), nullable=False)
    change_reason: Mapped[str] = mapped_column(Text, nullable=False)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
