"""Service layer for M10 Custom Benchmark Construction & Rebalancing."""
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.instrument_reference_data.benchmarks.models import (
    BenchmarkConstituent,
    BenchmarkMaster,
    BenchmarkRebalancing,
)
from backend.app.modules.portfolio_analytics.benchmark_engine.schemas import (
    BenchmarkConstructionResult,
    BenchmarkRebalanceRequest,
    CandidateConstituentInput,
    CustomBenchmarkCreateRequest,
)


def _compute_capped_weights(
    candidates: List[CandidateConstituentInput],
    methodology: str,
    max_w: Decimal,
    min_w: Decimal,
) -> Dict[str, Decimal]:
    eligible = [c for c in candidates if c.eligible]
    if not eligible:
        raise ValueError("No eligible constituents provided for benchmark construction.")

    raw_scores: Dict[str, Decimal] = {}
    meth = methodology.upper()
    for c in eligible:
        if meth == "EQUAL":
            raw_scores[c.instrument_id] = Decimal("1")
        elif meth == "MARKET_CAP":
            if c.market_cap is None:
                raise ValueError(f"Missing market_cap for {c.instrument_id} under MARKET_CAP weighting.")
            raw_scores[c.instrument_id] = c.market_cap
        elif meth == "FUNDAMENTAL":
            if c.fundamental_score is None:
                raise ValueError(f"Missing fundamental_score for {c.instrument_id} under FUNDAMENTAL weighting.")
            raw_scores[c.instrument_id] = c.fundamental_score
        elif meth == "RISK_BASED":
            if c.inverse_vol_score is None:
                raise ValueError(f"Missing inverse_vol_score for {c.instrument_id} under RISK_BASED weighting.")
            raw_scores[c.instrument_id] = c.inverse_vol_score
        elif meth == "CUSTOM":
            if c.custom_weight_pct is None:
                raise ValueError(f"Missing custom_weight_pct for {c.instrument_id} under CUSTOM weighting.")
            raw_scores[c.instrument_id] = c.custom_weight_pct
        else:
            raise ValueError(f"Unsupported weighting_methodology: {methodology}")

    total_raw = sum(raw_scores.values(), Decimal("0"))
    if total_raw <= 0:
        raise ValueError("Sum of constituent weighting scores must be strictly positive.")

    weights = {k: (v / total_raw) * Decimal("100") for k, v in raw_scores.items()}

    # Iterative cap enforcement if max_w < 100
    if max_w < Decimal("100") and len(weights) * max_w >= Decimal("100"):
        for _ in range(10):
            excess = Decimal("0")
            uncapped: List[str] = []
            for k, w in weights.items():
                if w > max_w:
                    excess += w - max_w
                    weights[k] = max_w
                elif w < max_w:
                    uncapped.append(k)
            if excess <= Decimal("1e-8") or not uncapped:
                break
            uncapped_sum = sum(weights[k] for k in uncapped)
            for k in uncapped:
                weights[k] += excess * (weights[k] / uncapped_sum)

    # Filter out below min_w and renormalize to 100.000000
    if min_w > Decimal("0"):
        weights = {k: v for k, v in weights.items() if v >= min_w}
        if not weights:
            raise ValueError("No constituents remain after applying min_constituent_weight_pct.")

    final_sum = sum(weights.values(), Decimal("0"))
    normalized = {
        k: ((v / final_sum) * Decimal("100")).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
        for k, v in weights.items()
    }
    return normalized


class BenchmarkEngineService:
    """Custom benchmark construction and survivorship-bias-free rebalancing (M10)."""

    @staticmethod
    async def construct_custom_benchmark(
        db: AsyncSession, req: CustomBenchmarkCreateRequest
    ) -> BenchmarkConstructionResult:
        weights = _compute_capped_weights(
            req.constituents,
            req.weighting_methodology,
            req.max_constituent_weight_pct,
            req.min_constituent_weight_pct,
        )

        bmk = BenchmarkMaster(
            index_code=req.index_code.upper(),
            index_name=req.index_name,
            index_provider="INTERNAL_CUSTOM",
            classification="CUSTOM_PORTFOLIO_BENCHMARK",
            geography=req.geography.upper(),
            currency=req.currency.upper(),
            weighting_methodology=req.weighting_methodology.upper(),
            rebalancing_frequency=req.rebalancing_frequency.upper(),
            methodology_metadata={
                "return_convention": req.return_convention.value,
                "max_constituent_weight_pct": str(req.max_constituent_weight_pct),
                "min_constituent_weight_pct": str(req.min_constituent_weight_pct),
            },
            effective_from=req.effective_from,
        )
        db.add(bmk)
        await db.flush()

        for inst_id, w_pct in weights.items():
            db.add(
                BenchmarkConstituent(
                    benchmark_id=bmk.benchmark_id,
                    instrument_id=inst_id,
                    weight_pct=w_pct,
                    valid_from=req.effective_from,
                )
            )

        db.add(
            BenchmarkRebalancing(
                benchmark_id=bmk.benchmark_id,
                effective_date=req.effective_from,
                rebalance_type="INITIAL_CONSTRUCTION",
                additions_count=len(weights),
                deletions_count=0,
                turnover_pct=Decimal("100.0000"),
                snapshot_summary={"weights": {k: str(v) for k, v in weights.items()}},
            )
        )
        await db.flush()

        return BenchmarkConstructionResult(
            benchmark_id=bmk.benchmark_id,
            index_code=bmk.index_code,
            return_convention=req.return_convention.value,
            weighting_methodology=bmk.weighting_methodology,
            effective_date=req.effective_from,
            constituent_count=len(weights),
            total_weight_pct=sum(weights.values(), Decimal("0")),
            weights=weights,
            turnover_pct=Decimal("100.0000"),
            additions_count=len(weights),
            deletions_count=0,
        )

    @staticmethod
    async def rebalance_benchmark(
        db: AsyncSession, benchmark_id: str, req: BenchmarkRebalanceRequest
    ) -> BenchmarkConstructionResult:
        bmk = (
            await db.execute(
                select(BenchmarkMaster).where(BenchmarkMaster.benchmark_id == benchmark_id)
            )
        ).scalar_one()

        meta = bmk.methodology_metadata or {}
        max_w = Decimal(str(meta.get("max_constituent_weight_pct", "100")))
        min_w = Decimal(str(meta.get("min_constituent_weight_pct", "0")))
        ret_conv = str(meta.get("return_convention", "TOTAL_RETURN"))

        new_weights = _compute_capped_weights(
            req.constituents, bmk.weighting_methodology, max_w, min_w
        )

        # Fetch active prior constituents as of rebalance date
        prior_stmt = select(BenchmarkConstituent).where(
            and_(
                BenchmarkConstituent.benchmark_id == benchmark_id,
                BenchmarkConstituent.valid_from < req.effective_date,
                or_(
                    BenchmarkConstituent.valid_to.is_(None),
                    BenchmarkConstituent.valid_to >= req.effective_date,
                ),
            )
        )
        prior_rows = list((await db.execute(prior_stmt)).scalars().all())
        old_weights: Dict[str, Decimal] = {}
        close_date = req.effective_date - timedelta(days=1)
        for r in prior_rows:
            old_weights[r.instrument_id] = r.weight_pct
            r.valid_to = close_date

        all_ids = set(old_weights.keys()) | set(new_weights.keys())
        turnover = (
            sum(
                (abs(new_weights.get(i, Decimal("0")) - old_weights.get(i, Decimal("0"))) for i in all_ids),
                Decimal("0"),
            )
            / Decimal("2")
        ).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)

        additions = len(set(new_weights.keys()) - set(old_weights.keys()))
        deletions = len(set(old_weights.keys()) - set(new_weights.keys()))

        for inst_id, w_pct in new_weights.items():
            db.add(
                BenchmarkConstituent(
                    benchmark_id=benchmark_id,
                    instrument_id=inst_id,
                    weight_pct=w_pct,
                    valid_from=req.effective_date,
                )
            )

        db.add(
            BenchmarkRebalancing(
                benchmark_id=benchmark_id,
                effective_date=req.effective_date,
                rebalance_type=req.rebalance_type.upper(),
                additions_count=additions,
                deletions_count=deletions,
                turnover_pct=turnover,
                snapshot_summary={
                    "old_weights": {k: str(v) for k, v in old_weights.items()},
                    "new_weights": {k: str(v) for k, v in new_weights.items()},
                },
            )
        )
        await db.flush()

        return BenchmarkConstructionResult(
            benchmark_id=bmk.benchmark_id,
            index_code=bmk.index_code,
            return_convention=ret_conv,
            weighting_methodology=bmk.weighting_methodology,
            effective_date=req.effective_date,
            constituent_count=len(new_weights),
            total_weight_pct=sum(new_weights.values(), Decimal("0")),
            weights=new_weights,
            turnover_pct=turnover,
            additions_count=additions,
            deletions_count=deletions,
        )
