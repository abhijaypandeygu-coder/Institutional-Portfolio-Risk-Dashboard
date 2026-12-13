"""M28/M22.08: Governed Configuration Registry, Versioning & Change Control."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy import Boolean, DateTime, Integer, JSON, String, Text, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ControlledConfiguration(Base):
    """Versioned Controlled Configuration Registry (Financial, Risk, Data, Security, Operational)."""
    __tablename__ = "m28_controlled_configurations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    config_key: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    owning_module: Mapped[str] = mapped_column(String(32), nullable=False)
    owner: Mapped[str] = mapped_column(String(64), nullable=False)
    current_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    current_value: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="ACTIVE")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ConfigurationChangeRequest(Base):
    """Maker-Checker Configuration Change Request preserving previous versions."""
    __tablename__ = "m28_configuration_changes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    change_id: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False, default=lambda: f"CFG_{uuid.uuid4().hex[:8].upper()}"
    )
    config_key: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    previous_version: Mapped[int] = mapped_column(Integer, nullable=False)
    proposed_version: Mapped[int] = mapped_column(Integer, nullable=False)
    previous_value: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    proposed_value: Mapped[Dict[str, Any]] = mapped_column(JSON, default=dict, nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    impact_summary: Mapped[str] = mapped_column(Text, nullable=False)
    requester_id: Mapped[str] = mapped_column(String(64), nullable=False)
    approver_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    validation_passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="SUBMITTED"
    )  # SUBMITTED, APPROVED, ACTIVE, ROLLED_BACK
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)


class ConfigurationControlService:
    """Enforces versioned configuration changes with impact analysis, validation, and SOD."""

    @staticmethod
    async def register_configuration(
        db: AsyncSession,
        config_key: str,
        category: str,
        owning_module: str,
        owner: str,
        initial_value: Dict[str, Any],
    ) -> ControlledConfiguration:
        cfg = ControlledConfiguration(
            config_key=config_key,
            category=category.upper(),
            owning_module=owning_module.upper(),
            owner=owner,
            current_version=1,
            current_value=initial_value,
        )
        db.add(cfg)
        await db.flush()
        await db.refresh(cfg)
        return cfg

    @staticmethod
    async def request_configuration_change(
        db: AsyncSession,
        config_key: str,
        proposed_value: Dict[str, Any],
        reason: str,
        impact_summary: str,
        requester_id: str,
    ) -> ConfigurationChangeRequest:
        cfg = (
            await db.execute(
                select(ControlledConfiguration).where(ControlledConfiguration.config_key == config_key)
            )
        ).scalar_one()
        if not reason.strip() or not impact_summary.strip():
            raise ValueError("Configuration change requires explicit reason and impact_summary.")
        req = ConfigurationChangeRequest(
            config_key=config_key,
            previous_version=cfg.current_version,
            proposed_version=cfg.current_version + 1,
            previous_value=cfg.current_value,
            proposed_value=proposed_value,
            reason=reason,
            impact_summary=impact_summary,
            requester_id=requester_id,
        )
        db.add(req)
        await db.flush()
        await db.refresh(req)
        return req

    @staticmethod
    async def approve_and_activate_change(
        db: AsyncSession, change_id: str, approver_id: str, validation_passed: bool
    ) -> ConfigurationChangeRequest:
        req = (
            await db.execute(
                select(ConfigurationChangeRequest).where(
                    ConfigurationChangeRequest.change_id == change_id
                )
            )
        ).scalar_one()
        if approver_id == req.requester_id:
            raise ValueError("Separation of duties: requester cannot approve own configuration change.")
        if not validation_passed:
            raise ValueError("Configuration change cannot be activated until validation passes.")

        cfg = (
            await db.execute(
                select(ControlledConfiguration).where(
                    ControlledConfiguration.config_key == req.config_key
                )
            )
        ).scalar_one()

        req.approver_id = approver_id
        req.validation_passed = True
        req.status = "ACTIVE"
        cfg.current_version = req.proposed_version
        cfg.current_value = req.proposed_value
        cfg.updated_at = utc_now()
        await db.flush()
        await db.refresh(req)
        return req
