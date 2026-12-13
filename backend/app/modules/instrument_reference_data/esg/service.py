"""Service layer for ESG & Sustainability Reference Data."""
from datetime import datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.instrument_reference_data.esg.models import EsgObservation
from backend.app.modules.instrument_reference_data.esg.schemas import (
    EsgObservationCreate,
    EsgProviderComparisonResponse,
)


class EsgService:
    """Manages optional ESG observations with provider methodology attribution."""

    @staticmethod
    async def record_observation(
        db: AsyncSession, payload: EsgObservationCreate
    ) -> EsgObservation:
        obs = EsgObservation(
            **{
                **payload.model_dump(),
                "provider_code": payload.provider_code.upper(),
                "coverage_status": payload.coverage_status.upper(),
            }
        )
        db.add(obs)
        await db.flush()
        await db.refresh(obs)
        return obs

    @staticmethod
    async def get_esg_for_instrument(
        db: AsyncSession,
        instrument_id: str,
        as_of_knowledge_time: Optional[datetime] = None,
    ) -> EsgProviderComparisonResponse:
        conditions = [EsgObservation.instrument_id == instrument_id]
        if as_of_knowledge_time is not None:
            conditions.append(EsgObservation.knowledge_from <= as_of_knowledge_time)
            conditions.append(
                or_(
                    EsgObservation.knowledge_to.is_(None),
                    EsgObservation.knowledge_to > as_of_knowledge_time,
                )
            )
        res = await db.execute(
            select(EsgObservation)
            .where(and_(*conditions))
            .order_by(EsgObservation.publication_date.desc())
        )
        obs_list = list(res.scalars().all())

        scores = [o.esg_score for o in obs_list if o.esg_score is not None]
        has_conflict = False
        conflict_note = None
        if len(scores) >= 2 and (max(scores) - min(scores)) > Decimal("15"):
            has_conflict = True
            conflict_note = (
                f"Provider ESG scores diverge by {max(scores) - min(scores)} points "
                f"across {len({o.provider_code for o in obs_list})} providers."
            )

        return EsgProviderComparisonResponse(
            instrument_id=instrument_id,
            observations=obs_list,
            has_conflicting_scores=has_conflict,
            conflict_note=conflict_note,
            is_directly_comparable=len({o.methodology_name for o in obs_list}) <= 1,
        )
