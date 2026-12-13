"""Service layer for M20 Risk Parameter Governance."""
import uuid
from typing import List, Optional
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.risk_governance.parameters.models import (
    RiskParameterChangeLog,
    RiskParameterConfig,
)
from backend.app.modules.risk_governance.parameters.schemas import (
    RiskParameterConfigCreate,
)


class RiskParameterService:
    """Manages versioned, non-destructive risk parameter configurations."""

    @staticmethod
    async def create_or_version_config(
        db: AsyncSession, payload: RiskParameterConfigCreate
    ) -> RiskParameterConfig:
        family_id = payload.config_family_id or f"FAM_{uuid.uuid4().hex[:8].upper()}"

        prior = (
            await db.execute(
                select(RiskParameterConfig)
                .where(
                    and_(
                        RiskParameterConfig.config_family_id == family_id,
                        RiskParameterConfig.is_active == True,  # noqa: E712
                    )
                )
                .order_by(RiskParameterConfig.version.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

        next_ver = 1
        from_ver = None
        if prior:
            prior.is_active = False
            from_ver = prior.version
            next_ver = prior.version + 1

        cfg = RiskParameterConfig(
            config_family_id=family_id,
            portfolio_scope=payload.portfolio_scope,
            methodology=payload.methodology.upper(),
            confidence_level=payload.confidence_level,
            holding_horizon_days=payload.holding_horizon_days,
            lookback_observations=payload.lookback_observations,
            min_observations_required=payload.min_observations_required,
            return_frequency=payload.return_frequency.upper(),
            weighting_scheme=payload.weighting_scheme.upper(),
            ewma_lambda=payload.ewma_lambda,
            missing_data_policy=payload.missing_data_policy.upper(),
            distribution_assumption=payload.distribution_assumption.upper(),
            allow_sqrt_t_scaling=payload.allow_sqrt_t_scaling,
            scaling_justification=payload.scaling_justification,
            effective_date=payload.effective_date,
            created_by=payload.created_by,
            version=next_ver,
            is_active=True,
        )
        db.add(cfg)
        db.add(
            RiskParameterChangeLog(
                config_family_id=family_id,
                from_version=from_ver,
                to_version=next_ver,
                changed_by=payload.created_by,
                change_reason=payload.change_reason,
            )
        )
        await db.flush()
        await db.refresh(cfg)
        return cfg

    @staticmethod
    async def approve_config(
        db: AsyncSession, config_id: str, approved_by: str
    ) -> RiskParameterConfig:
        cfg = (
            await db.execute(
                select(RiskParameterConfig).where(RiskParameterConfig.config_id == config_id)
            )
        ).scalar_one()
        cfg.approval_status = "APPROVED"
        cfg.approved_by = approved_by
        await db.flush()
        await db.refresh(cfg)
        return cfg

    @staticmethod
    async def list_configs(
        db: AsyncSession,
        portfolio_scope: Optional[str] = None,
        active_only: bool = True,
    ) -> List[RiskParameterConfig]:
        conditions = []
        if portfolio_scope:
            conditions.append(RiskParameterConfig.portfolio_scope == portfolio_scope)
        if active_only:
            conditions.append(RiskParameterConfig.is_active == True)  # noqa: E712
        stmt = select(RiskParameterConfig)
        if conditions:
            stmt = stmt.where(and_(*conditions))
        res = await db.execute(stmt.order_by(RiskParameterConfig.created_at.desc()))
        return list(res.scalars().all())
