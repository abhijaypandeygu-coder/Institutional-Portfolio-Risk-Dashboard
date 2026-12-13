"""Service layer for M03.04 Source-of-Truth Precedence & Conflict Detection."""
from decimal import Decimal
from typing import Any, Dict, List
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.market_data_quality.source_authority.models import (
    SourceAuthorityRule,
    SourceConflictRecord,
)
from backend.app.modules.market_data_quality.source_authority.schemas import (
    ResolveSourceRequest,
    SourceAuthorityCreate,
)


class SourceAuthorityService:
    """Enforces field-level source precedence, valid fallbacks, and conflict logging."""

    @staticmethod
    async def register_authority(
        db: AsyncSession, payload: SourceAuthorityCreate
    ) -> SourceAuthorityRule:
        rule = SourceAuthorityRule(
            dataset_name=payload.dataset_name.upper(),
            field_name=payload.field_name,
            asset_class=payload.asset_class.upper(),
            primary_provider=payload.primary_provider.upper(),
            fallback_providers=[p.upper() for p in payload.fallback_providers],
            allow_historical_fallback=payload.allow_historical_fallback,
            conflict_tolerance_pct=payload.conflict_tolerance_pct,
            effective_date=payload.effective_date,
        )
        db.add(rule)
        await db.flush()
        await db.refresh(rule)
        return rule

    @staticmethod
    async def list_authorities(db: AsyncSession) -> List[SourceAuthorityRule]:
        res = await db.execute(
            select(SourceAuthorityRule).order_by(SourceAuthorityRule.dataset_name)
        )
        return list(res.scalars().all())

    @staticmethod
    async def resolve_observation(
        db: AsyncSession, req: ResolveSourceRequest
    ) -> Dict[str, Any]:
        """
        Select authoritative observation using configured precedence.
        - Never silently picks min/max.
        - Never uses historical reference as fallback when require_realtime=True unless explicitly allowed.
        - Records SourceConflictRecord if valid observations disagree beyond tolerance.
        """
        rule = (
            await db.execute(
                select(SourceAuthorityRule)
                .where(
                    and_(
                        SourceAuthorityRule.dataset_name == req.dataset_name.upper(),
                        SourceAuthorityRule.field_name == req.field_name,
                        SourceAuthorityRule.asset_class.in_([req.asset_class.upper(), "ALL"]),
                    )
                )
                .order_by(SourceAuthorityRule.effective_date.desc())
                .limit(1)
            )
        ).scalar_one_or_none()

        if rule is None:
            return {
                "status": "UNAVAILABLE",
                "selected_provider": None,
                "selected_value": None,
                "conflict_detected": False,
                "reason": "No source authority rule configured for this dataset/field.",
            }

        ordered_providers = [rule.primary_provider] + list(rule.fallback_providers)
        obs_by_prov = {o.provider.upper(): o for o in req.observations}

        selected = None
        for prov in ordered_providers:
            cand = obs_by_prov.get(prov)
            if cand is None or not cand.is_valid or cand.is_stale:
                continue
            if cand.is_historical_reference and req.require_realtime and not rule.allow_historical_fallback:
                continue
            selected = cand
            break

        # Detect conflicts among valid non-stale observations
        valid_vals = [o for o in req.observations if o.is_valid and not o.is_stale]
        conflict_detected = False
        conflict_id = None
        if len(valid_vals) >= 2:
            currencies = {o.currency.upper() for o in valid_vals}
            if len(currencies) > 1:
                conflict_detected = True
                reason = f"Currency mismatch across providers: {sorted(currencies)}"
            else:
                vals = [o.value for o in valid_vals]
                min_v, max_v = min(vals), max(vals)
                rel_diff = ((max_v - min_v) / abs(min_v) * Decimal("100")) if abs(min_v) > 0 else Decimal("0")
                if rel_diff > rule.conflict_tolerance_pct:
                    conflict_detected = True
                    reason = f"Provider values diverge by {rel_diff:.4f}% (tolerance {rule.conflict_tolerance_pct}%)."
                else:
                    reason = ""

            if conflict_detected:
                conf = SourceConflictRecord(
                    dataset_name=req.dataset_name.upper(),
                    field_name=req.field_name,
                    instrument_id=req.instrument_id,
                    selected_provider=selected.provider.upper() if selected else None,
                    observations_json=[o.model_dump(mode="json") for o in valid_vals],
                    conflict_reason=reason,
                )
                db.add(conf)
                await db.flush()
                conflict_id = conf.conflict_id

        if selected is None:
            return {
                "status": "UNAVAILABLE",
                "selected_provider": None,
                "selected_value": None,
                "conflict_detected": conflict_detected,
                "conflict_id": conflict_id,
                "reason": "No valid, non-stale, purpose-eligible provider observation available.",
            }

        return {
            "status": "SELECTED",
            "selected_provider": selected.provider.upper(),
            "selected_value": selected.value,
            "currency": selected.currency.upper(),
            "conflict_detected": conflict_detected,
            "conflict_id": conflict_id,
        }

    @staticmethod
    async def list_conflicts(db: AsyncSession) -> List[SourceConflictRecord]:
        res = await db.execute(
            select(SourceConflictRecord).order_by(SourceConflictRecord.detected_at.desc())
        )
        return list(res.scalars().all())
