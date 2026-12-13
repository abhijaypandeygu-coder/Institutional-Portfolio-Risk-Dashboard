"""Service layer for M10 Recursive Look-Through Holdings Analytics."""
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Dict, List, Set
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.instrument_reference_data.asset_class_specs.models import FundHolding
from backend.app.modules.portfolio_analytics.lookthrough.schemas import (
    LookThroughCalculateRequest,
    LookThroughResultResponse,
)


class LookThroughService:
    """Expands pooled investment vehicles recursively while preventing double-counting and cycles."""

    @staticmethod
    async def calculate_lookthrough(
        db: AsyncSession, req: LookThroughCalculateRequest
    ) -> LookThroughResultResponse:
        expanded: Dict[str, Decimal] = {}
        original_pooled: Dict[str, Decimal] = {}
        circular_warnings: List[str] = []
        incomplete_funds: List[str] = []
        residual_unclassified = Decimal("0")
        max_depth_seen = 0

        async def _expand(
            inst_id: str,
            weight_pct: Decimal,
            depth: int,
            path: Set[str],
            is_pooled_hint: bool = False,
        ) -> None:
            nonlocal residual_unclassified, max_depth_seen
            max_depth_seen = max(max_depth_seen, depth)

            if depth > req.max_depth:
                expanded[inst_id] = expanded.get(inst_id, Decimal("0")) + weight_pct
                return

            if inst_id in path:
                circular_warnings.append(f"Circular fund relationship detected at {inst_id}")
                residual_unclassified += weight_pct
                return

            # Query M04 FundHolding as of as_of_date
            stmt = select(FundHolding).where(
                and_(
                    FundHolding.fund_instrument_id == inst_id,
                    FundHolding.valid_from <= req.as_of_date,
                    or_(FundHolding.valid_to.is_(None), FundHolding.valid_to >= req.as_of_date),
                )
            )
            children = list((await db.execute(stmt)).scalars().all())

            if not children:
                if is_pooled_hint:
                    incomplete_funds.append(inst_id)
                    residual_unclassified += weight_pct
                else:
                    expanded[inst_id] = expanded.get(inst_id, Decimal("0")) + weight_pct
                return

            total_child_w = sum((c.weight_pct for c in children), Decimal("0"))
            if total_child_w < Decimal("99.9"):
                incomplete_funds.append(inst_id)
                missing_pct = max(Decimal("0"), Decimal("100") - total_child_w)
                residual_unclassified += (weight_pct * missing_pct / Decimal("100"))

            next_path = set(path) | {inst_id}
            for child in children:
                eff_w = (weight_pct * child.weight_pct / Decimal("100")).quantize(
                    Decimal("0.000001"), rounding=ROUND_HALF_UP
                )
                await _expand(child.constituent_instrument_id, eff_w, depth + 1, next_path, False)

        total_portfolio_abs_w = sum((abs(h.weight_pct) for h in req.holdings), Decimal("0"))
        for h in req.holdings:
            if h.is_pooled_vehicle:
                original_pooled[h.instrument_id] = (
                    original_pooled.get(h.instrument_id, Decimal("0")) + h.weight_pct
                )
            await _expand(h.instrument_id, h.weight_pct, 0, set(), h.is_pooled_vehicle)

        covered = max(Decimal("0"), total_portfolio_abs_w - abs(residual_unclassified))
        coverage_pct = (
            ((covered / total_portfolio_abs_w) * Decimal("100")).quantize(
                Decimal("0.01"), rounding=ROUND_HALF_UP
            )
            if total_portfolio_abs_w > 0
            else Decimal("0.00")
        )

        return LookThroughResultResponse(
            portfolio_id=req.portfolio_id,
            as_of_date=req.as_of_date,
            original_holdings_count=len(req.holdings),
            expanded_exposures=expanded,
            original_pooled_exposures=original_pooled,
            residual_unclassified_weight_pct=residual_unclassified.quantize(
                Decimal("0.000001"), rounding=ROUND_HALF_UP
            ),
            lookthrough_coverage_pct=coverage_pct,
            max_depth_reached=max_depth_seen,
            circular_relationships_detected=circular_warnings,
            incomplete_funds=sorted(set(incomplete_funds)),
        )
