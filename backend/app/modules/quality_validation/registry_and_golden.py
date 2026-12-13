"""M29.01 & M29.05: Test Case Registry, Reference Portfolios & Immutable Golden Datasets."""
from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, DateTime, Float, Integer, JSON, String, Text, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def canonical_checksum(payload: Any) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class TestCaseRegistryEntry(Base):
    """M29.01 Risk-Based Test Case & Calculation Traceability Registry."""
    __tablename__ = "m29_test_case_registry"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    test_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"TST_{uuid.uuid4().hex[:8].upper()}"
    )
    test_name: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(
        String(64), nullable=False
    )  # UNIT, INTEGRATION, KNOWN_ANSWER, INDEPENDENT_VALUATION, PROPERTY, RECONCILIATION, MUTATION, SHADOW
    owning_module: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    calculation_name: Mapped[str] = mapped_column(String(128), nullable=False)
    tolerance_type: Mapped[str] = mapped_column(String(32), nullable=False, default="RELATIVE")
    tolerance_value: Mapped[float] = mapped_column(Float, nullable=False, default=1e-6)
    materiality: Mapped[str] = mapped_column(String(32), nullable=False, default="HIGH")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="PASSED")
    code_revision: Mapped[str] = mapped_column(String(64), nullable=False, default="HEAD")
    last_executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ReferencePortfolioFixture(Base):
    """M29.05 Versioned Reference Portfolio & Immutable Golden Dataset."""
    __tablename__ = "m29_reference_portfolios"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    portfolio_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    category: Mapped[str] = mapped_column(
        String(64), nullable=False
    )  # LONG_ONLY, MULTI_CURRENCY, LONG_SHORT, DERIVATIVES, FIXED_INCOME, DQ_EXCEPTION
    reporting_currency: Mapped[str] = mapped_column(String(8), nullable=False, default="USD")
    inputs_payload: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    expected_outputs: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    dataset_checksum: Mapped[str] = mapped_column(String(64), nullable=False)
    freeze_locked: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    approved_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class TestValidationRegistryService:
    """Manages M29 test traceability and immutable golden reference portfolios."""

    @staticmethod
    async def register_test_case(
        db: AsyncSession,
        test_name: str,
        category: str,
        owning_module: str,
        calculation_name: str,
        tolerance_type: str = "RELATIVE",
        tolerance_value: float = 1e-6,
        materiality: str = "HIGH",
        status: str = "PASSED",
        code_revision: str = "HEAD",
    ) -> TestCaseRegistryEntry:
        entry = TestCaseRegistryEntry(
            test_name=test_name,
            category=category.upper(),
            owning_module=owning_module.upper(),
            calculation_name=calculation_name,
            tolerance_type=tolerance_type.upper(),
            tolerance_value=tolerance_value,
            materiality=materiality.upper(),
            status=status.upper(),
            code_revision=code_revision,
        )
        db.add(entry)
        await db.flush()
        await db.refresh(entry)
        return entry

    @staticmethod
    async def create_reference_portfolio(
        db: AsyncSession,
        portfolio_code: str,
        category: str,
        reporting_currency: str,
        inputs_payload: Dict[str, Any],
        expected_outputs: Dict[str, Any],
        version: int = 1,
        approved_by: Optional[str] = None,
    ) -> ReferencePortfolioFixture:
        checksum = canonical_checksum({"inputs": inputs_payload, "expected": expected_outputs})
        fixture = ReferencePortfolioFixture(
            portfolio_code=portfolio_code.upper(),
            version=version,
            category=category.upper(),
            reporting_currency=reporting_currency.upper(),
            inputs_payload=inputs_payload,
            expected_outputs=expected_outputs,
            dataset_checksum=checksum,
            freeze_locked=True,
            approved_by=approved_by,
        )
        db.add(fixture)
        await db.flush()
        await db.refresh(fixture)
        return fixture

    @staticmethod
    async def update_golden_outputs(
        db: AsyncSession,
        portfolio_code: str,
        version: int,
        new_expected_outputs: Dict[str, Any],
    ) -> ReferencePortfolioFixture:
        """Golden datasets are immutable for a given version; silent overwrites are blocked."""
        existing = (
            await db.execute(
                select(ReferencePortfolioFixture).where(
                    ReferencePortfolioFixture.portfolio_code == portfolio_code.upper(),
                    ReferencePortfolioFixture.version == version,
                )
            )
        ).scalar_one()
        if existing.freeze_locked:
            raise ValueError(
                f"Golden dataset {portfolio_code} v{version} is freeze-locked; increment version with governance approval."
            )
        existing.expected_outputs = new_expected_outputs
        existing.dataset_checksum = canonical_checksum(
            {"inputs": existing.inputs_payload, "expected": new_expected_outputs}
        )
        await db.flush()
        await db.refresh(existing)
        return existing
