"""Service layer for M05 Bitemporal Point-in-Time Queries."""
from datetime import date, datetime, timezone
from typing import List, Optional
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.instrument_reference_data.corporate_actions.models import CorporateAction
from backend.app.modules.instrument_reference_data.instrument_master.models import Instrument
from backend.app.modules.instrument_reference_data.point_in_time.models import (
    ClassificationPit,
    FinancialStatementPit,
)
from backend.app.modules.instrument_reference_data.point_in_time.schemas import (
    ClassificationPitCreate,
    FinancialStatementPitCreate,
    UniverseInstrumentSummary,
)


def _utc(dt: Optional[datetime]) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class PointInTimeService:
    """Provides bitemporal (valid-time + knowledge-time) historical reconstruction."""

    @staticmethod
    async def record_financial_statement(
        db: AsyncSession, payload: FinancialStatementPitCreate
    ) -> FinancialStatementPit:
        """
        Append a new bitemporal financial statement revision.
        Never overwrites prior knowledge; closes `knowledge_to` on active prior revision.
        """
        k_from = _utc(payload.knowledge_from)
        stmt = select(FinancialStatementPit).where(
            and_(
                FinancialStatementPit.instrument_id == payload.instrument_id,
                FinancialStatementPit.fiscal_period == payload.fiscal_period,
                FinancialStatementPit.statement_type == payload.statement_type.upper(),
                FinancialStatementPit.knowledge_to.is_(None),
            )
        )
        prior = (await db.execute(stmt)).scalar_one_or_none()
        next_rev = 1
        if prior:
            prior.knowledge_to = k_from
            next_rev = prior.revision_number + 1

        rec = FinancialStatementPit(
            instrument_id=payload.instrument_id,
            fiscal_period=payload.fiscal_period,
            statement_type=payload.statement_type.upper(),
            currency=payload.currency.upper(),
            metrics_json=payload.metrics_json,
            revision_number=next_rev,
            is_restatement=payload.is_restatement or (next_rev > 1),
            source_provider=payload.source_provider.upper(),
            valid_from=payload.valid_from,
            valid_to=payload.valid_to,
            source_publication_time=_utc(payload.source_publication_time),
            knowledge_from=k_from,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def get_financial_statements_pit(
        db: AsyncSession,
        instrument_id: str,
        as_of_valid_date: date,
        as_of_knowledge_time: datetime,
    ) -> List[FinancialStatementPit]:
        """Return financial statements valid on `as_of_valid_date` and known at `as_of_knowledge_time`."""
        k_time = _utc(as_of_knowledge_time)
        stmt = (
            select(FinancialStatementPit)
            .where(
                and_(
                    FinancialStatementPit.instrument_id == instrument_id,
                    FinancialStatementPit.valid_from <= as_of_valid_date,
                    or_(
                        FinancialStatementPit.valid_to.is_(None),
                        FinancialStatementPit.valid_to >= as_of_valid_date,
                    ),
                    FinancialStatementPit.knowledge_from <= k_time,
                    or_(
                        FinancialStatementPit.knowledge_to.is_(None),
                        FinancialStatementPit.knowledge_to > k_time,
                    ),
                )
            )
            .order_by(FinancialStatementPit.valid_from.desc())
        )
        res = await db.execute(stmt)
        return list(res.scalars().all())

    @staticmethod
    async def record_classification_pit(
        db: AsyncSession, payload: ClassificationPitCreate
    ) -> ClassificationPit:
        k_from = _utc(payload.knowledge_from)
        rec = ClassificationPit(
            instrument_id=payload.instrument_id,
            classification_scheme=payload.classification_scheme.upper(),
            sector=payload.sector,
            industry=payload.industry,
            style_factor=payload.style_factor,
            country_of_risk=payload.country_of_risk.upper() if payload.country_of_risk else None,
            valid_from=payload.valid_from,
            valid_to=payload.valid_to,
            knowledge_from=k_from,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def get_classification_pit(
        db: AsyncSession,
        instrument_id: str,
        as_of_date: date,
        as_of_knowledge_time: Optional[datetime] = None,
    ) -> List[ClassificationPit]:
        conditions = [
            ClassificationPit.instrument_id == instrument_id,
            ClassificationPit.valid_from <= as_of_date,
            or_(ClassificationPit.valid_to.is_(None), ClassificationPit.valid_to >= as_of_date),
        ]
        if as_of_knowledge_time is not None:
            k_time = _utc(as_of_knowledge_time)
            conditions.append(ClassificationPit.knowledge_from <= k_time)
            conditions.append(
                or_(ClassificationPit.knowledge_to.is_(None), ClassificationPit.knowledge_to > k_time)
            )
        res = await db.execute(select(ClassificationPit).where(and_(*conditions)))
        return list(res.scalars().all())

    @staticmethod
    async def get_corporate_actions_pit(
        db: AsyncSession,
        instrument_id: str,
        as_of_knowledge_time: datetime,
    ) -> List[CorporateAction]:
        """Return corporate actions known at `as_of_knowledge_time`."""
        k_naive = _utc(as_of_knowledge_time).replace(tzinfo=None)
        stmt = select(CorporateAction).where(
            and_(
                CorporateAction.primary_instrument_id == instrument_id,
                CorporateAction.knowledge_from <= k_naive,
                or_(CorporateAction.knowledge_to.is_(None), CorporateAction.knowledge_to > k_naive),
            )
        )
        res = await db.execute(stmt.order_by(CorporateAction.ex_date))
        return list(res.scalars().all())

    @staticmethod
    async def reconstruct_universe_pit(
        db: AsyncSession, as_of_time: datetime
    ) -> List[UniverseInstrumentSummary]:
        """
        Survivorship-bias-free historical universe reconstruction:
        Returns all instruments whose effective period covers `as_of_time`,
        including instruments that were later delisted or inactivated.
        """
        t = _utc(as_of_time)
        stmt = select(Instrument).where(
            and_(
                Instrument.effective_from <= t,
                or_(Instrument.effective_to.is_(None), Instrument.effective_to >= t),
            )
        )
        res = await db.execute(stmt.order_by(Instrument.instrument_id))
        return [
            UniverseInstrumentSummary(
                instrument_id=inst.instrument_id,
                canonical_name=inst.canonical_name,
                asset_class=inst.asset_class,
                lifecycle_status=inst.lifecycle_status,
                effective_from=inst.effective_from,
                effective_to=inst.effective_to,
                included_delisted=True,
            )
            for inst in res.scalars().all()
        ]
