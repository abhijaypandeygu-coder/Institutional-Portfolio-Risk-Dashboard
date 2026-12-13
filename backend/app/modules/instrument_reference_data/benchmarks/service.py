"""Service layer for Benchmarks & Index Histories (Survivorship-Bias-Free)."""
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import List, Optional
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.instrument_reference_data.benchmarks.models import (
    BenchmarkConstituent,
    BenchmarkLevel,
    BenchmarkMaster,
    BenchmarkRebalancing,
    BenchmarkReturn,
)
from backend.app.modules.instrument_reference_data.benchmarks.schemas import (
    BenchmarkConstituentCreate,
    BenchmarkLevelCreate,
    BenchmarkMasterCreate,
    BenchmarkQualityValidationResponse,
    BenchmarkRebalancingCreate,
    BenchmarkReturnCreate,
)


class BenchmarkService:
    """Manages benchmark masters, levels, returns, PIT constituents, and rebalancing history."""

    @staticmethod
    async def create_benchmark(
        db: AsyncSession, payload: BenchmarkMasterCreate
    ) -> BenchmarkMaster:
        bmk = BenchmarkMaster(
            index_code=payload.index_code.upper(),
            index_name=payload.index_name,
            index_provider=payload.index_provider.upper(),
            classification=payload.classification.upper(),
            geography=payload.geography.upper(),
            currency=payload.currency.upper(),
            weighting_methodology=payload.weighting_methodology.upper(),
            rebalancing_frequency=payload.rebalancing_frequency.upper(),
            methodology_metadata=payload.methodology_metadata,
            effective_from=payload.effective_from,
            effective_to=payload.effective_to,
        )
        db.add(bmk)
        await db.flush()
        await db.refresh(bmk)
        return bmk

    @staticmethod
    async def list_benchmarks(db: AsyncSession) -> List[BenchmarkMaster]:
        res = await db.execute(select(BenchmarkMaster).order_by(BenchmarkMaster.index_code))
        return list(res.scalars().all())

    @staticmethod
    async def record_level(db: AsyncSession, payload: BenchmarkLevelCreate) -> BenchmarkLevel:
        lvl = BenchmarkLevel(
            benchmark_id=payload.benchmark_id,
            return_type=payload.return_type.value,
            observation_date=payload.observation_date,
            level_value=payload.level_value,
            source_provider=payload.source_provider.upper(),
            quality_status=payload.quality_status.upper(),
        )
        db.add(lvl)
        await db.flush()
        await db.refresh(lvl)
        return lvl

    @staticmethod
    async def record_return(db: AsyncSession, payload: BenchmarkReturnCreate) -> BenchmarkReturn:
        ret = BenchmarkReturn(
            benchmark_id=payload.benchmark_id,
            return_type=payload.return_type.value,
            observation_date=payload.observation_date,
            period_type=payload.period_type.upper(),
            return_value=payload.return_value,
        )
        db.add(ret)
        await db.flush()
        await db.refresh(ret)
        return ret

    @staticmethod
    async def add_constituent(
        db: AsyncSession, payload: BenchmarkConstituentCreate
    ) -> BenchmarkConstituent:
        const = BenchmarkConstituent(
            benchmark_id=payload.benchmark_id,
            instrument_id=payload.instrument_id,
            weight_pct=payload.weight_pct,
            shares_in_index=payload.shares_in_index,
            valid_from=payload.valid_from,
            valid_to=payload.valid_to,
            knowledge_from=payload.knowledge_from or datetime.now(timezone.utc),
            is_delisted_at_exit=payload.is_delisted_at_exit,
        )
        db.add(const)
        await db.flush()
        await db.refresh(const)
        return const

    @staticmethod
    async def get_constituents_pit(
        db: AsyncSession,
        benchmark_id: str,
        as_of_date: date,
        as_of_knowledge: Optional[datetime] = None,
    ) -> List[BenchmarkConstituent]:
        """
        Point-in-time constituent retrieval:
        Returns constituents valid on `as_of_date` and known as of `as_of_knowledge`
        (preventing both survivorship bias and look-ahead bias).
        """
        conditions = [
            BenchmarkConstituent.benchmark_id == benchmark_id,
            BenchmarkConstituent.valid_from <= as_of_date,
            or_(BenchmarkConstituent.valid_to.is_(None), BenchmarkConstituent.valid_to >= as_of_date),
        ]
        if as_of_knowledge is not None:
            conditions.append(BenchmarkConstituent.knowledge_from <= as_of_knowledge)
            conditions.append(
                or_(
                    BenchmarkConstituent.knowledge_to.is_(None),
                    BenchmarkConstituent.knowledge_to > as_of_knowledge,
                )
            )
        stmt = (
            select(BenchmarkConstituent)
            .where(and_(*conditions))
            .order_by(BenchmarkConstituent.weight_pct.desc())
        )
        res = await db.execute(stmt)
        return list(res.scalars().all())

    @staticmethod
    async def record_rebalancing(
        db: AsyncSession, payload: BenchmarkRebalancingCreate
    ) -> BenchmarkRebalancing:
        reb = BenchmarkRebalancing(**payload.model_dump())
        db.add(reb)
        await db.flush()
        await db.refresh(reb)
        return reb

    @staticmethod
    async def validate_constituents(
        db: AsyncSession, benchmark_id: str, as_of_date: date
    ) -> BenchmarkQualityValidationResponse:
        constituents = await BenchmarkService.get_constituents_pit(db, benchmark_id, as_of_date)
        total_weight = sum((c.weight_pct for c in constituents), Decimal("0"))
        issues: List[str] = []
        if not constituents:
            issues.append("No constituents found for the specified date.")
        if constituents and abs(total_weight - Decimal("100")) > Decimal("0.5"):
            issues.append(f"Total constituent weight is {total_weight}%, expected ~100%.")
        return BenchmarkQualityValidationResponse(
            benchmark_id=benchmark_id,
            as_of_date=as_of_date,
            constituent_count=len(constituents),
            total_weight_pct=total_weight,
            is_weight_valid=len(issues) == 0,
            issues=issues,
        )
