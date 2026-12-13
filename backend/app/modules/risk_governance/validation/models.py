"""SQLAlchemy 2.x Models for M21 Methodology Documentation, Backtesting & Model Validation."""
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class RiskMethodologyDoc(Base):
    """Formal risk methodology registry (M21)."""
    __tablename__ = "m21_risk_methodologies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    methodology_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, index=True, default=lambda: f"METH_{uuid.uuid4().hex[:8].upper()}"
    )
    methodology_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    methodology_name: Mapped[str] = mapped_column(String(256), nullable=False)
    current_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    approval_status: Mapped[str] = mapped_column(String(32), default="DRAFT", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class RiskMethodologyVersion(Base):
    """Immutable versioned methodology documentation covering all 23 governance attributes."""
    __tablename__ = "m21_risk_methodology_versions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    methodology_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("m21_risk_methodologies.methodology_id", ondelete="CASCADE"), nullable=False, index=True
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    risk_measured: Mapped[str] = mapped_column(String(256), nullable=False)
    mathematical_definition: Mapped[str] = mapped_column(Text, nullable=False)
    formula: Mapped[str] = mapped_column(Text, nullable=False)
    input_data: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    loss_convention: Mapped[str] = mapped_column(String(128), default="POSITIVE_LOSS_L_EQ_NEG_PNL", nullable=False)
    estimation_process: Mapped[str] = mapped_column(Text, nullable=False)
    confidence_level_treatment: Mapped[str] = mapped_column(Text, nullable=False)
    holding_period_treatment: Mapped[str] = mapped_column(Text, nullable=False)
    lookback_configuration: Mapped[str] = mapped_column(Text, nullable=False)
    distribution_assumptions: Mapped[str] = mapped_column(Text, nullable=False)
    missing_data_treatment: Mapped[str] = mapped_column(Text, nullable=False)
    parameter_estimation: Mapped[str] = mapped_column(Text, nullable=False)
    portfolio_valuation_requirements: Mapped[str] = mapped_column(Text, nullable=False)
    limitations: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    known_weaknesses: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    numerical_implementation: Mapped[str] = mapped_column(Text, nullable=False)
    validation_methodology: Mapped[str] = mapped_column(Text, nullable=False)
    backtesting_requirements: Mapped[str] = mapped_column(Text, nullable=False)
    approval_status: Mapped[str] = mapped_column(String(32), default="DRAFT", nullable=False)
    change_description: Mapped[str] = mapped_column(Text, default="Initial version", nullable=False)
    created_by: Mapped[str] = mapped_column(String(64), default="risk_architect", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class VarBacktestRecord(Base):
    """Persisted VaR Backtesting results (Kupiec POF, Christoffersen Independence & CC)."""
    __tablename__ = "m21_var_backtests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    backtest_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"BT_{uuid.uuid4().hex[:10].upper()}"
    )
    portfolio_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    methodology_code: Mapped[str] = mapped_column(String(64), nullable=False)
    confidence_level: Mapped[Decimal] = mapped_column(Numeric(6, 4), nullable=False)
    observation_count: Mapped[int] = mapped_column(Integer, nullable=False)
    exception_count: Mapped[int] = mapped_column(Integer, nullable=False)
    observed_exception_rate: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)
    kupiec_lr_pof: Mapped[Decimal] = mapped_column(Numeric(14, 6), nullable=False)
    kupiec_p_value: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)
    christoffersen_lr_ind: Mapped[Decimal] = mapped_column(Numeric(14, 6), nullable=False)
    christoffersen_p_value: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)
    conditional_coverage_lr_cc: Mapped[Decimal] = mapped_column(Numeric(14, 6), nullable=False)
    conditional_coverage_p_value: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)
    details_json: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ModelValidationRecord(Base):
    """Independent Model Validation & Known-Answer Test Evidence (M21)."""
    __tablename__ = "m21_model_validations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    validation_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"VAL_{uuid.uuid4().hex[:10].upper()}"
    )
    methodology_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    model_version: Mapped[str] = mapped_column(String(32), nullable=False)
    validation_type: Mapped[str] = mapped_column(String(64), nullable=False)  # KNOWN_ANSWER, ALTERNATIVE_MODEL, SENSITIVITY, OUT_OF_SAMPLE
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    discrepancy_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    validator_identity: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_summary: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    limitations_noted: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
