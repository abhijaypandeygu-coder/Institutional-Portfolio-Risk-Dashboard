"""M09 Independent Valuation Controls Router."""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.cross_asset_valuation.ipv_controls import (
    PriceAnomalyEvent,
    PriceSourceRegistry,
    ValuationOverrideRequest,
)
from backend.app.modules.cross_asset_valuation.models import (
    FairValueAssessment,
    IndependentPriceVerification,
)

router = APIRouter(prefix="/api/v1/valuation/controls", tags=["M09 Independent Valuation Controls"])


@router.get("/overview")
async def get_ipv_controls_overview(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    sources_count = (await db.execute(select(func.count(PriceSourceRegistry.id)))).scalar_one()
    ipv_total = (await db.execute(select(func.count(IndependentPriceVerification.id)))).scalar_one()
    ipv_exceptions = (
        await db.execute(
            select(func.count(IndependentPriceVerification.id)).where(
                IndependentPriceVerification.status == "EXCEPTION"
            )
        )
    ).scalar_one()
    anomalies_open = (
        await db.execute(
            select(func.count(PriceAnomalyEvent.id)).where(PriceAnomalyEvent.status == "DETECTED")
        )
    ).scalar_one()
    overrides_pending = (
        await db.execute(
            select(func.count(ValuationOverrideRequest.id)).where(
                ValuationOverrideRequest.status == "SUBMITTED"
            )
        )
    ).scalar_one()
    level3_count = (
        await db.execute(
            select(func.count(FairValueAssessment.id)).where(
                FairValueAssessment.fair_value_level == "LEVEL_3"
            )
        )
    ).scalar_one()

    return {
        "registered_price_sources": sources_count,
        "ipv_checks_total": ipv_total,
        "ipv_exceptions": ipv_exceptions,
        "open_price_anomalies": anomalies_open,
        "pending_overrides": overrides_pending,
        "level3_valuations": level3_count,
    }


@router.get("/price-sources")
async def list_price_sources(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(PriceSourceRegistry))).scalars().all()
    return [
        {
            "source_code": r.source_code,
            "provider_name": r.provider_name,
            "source_type": r.source_type,
            "independence_class": r.independence_class,
            "upstream_dependency": r.upstream_dependency,
            "priority_rank": r.priority_rank,
            "approval_status": r.approval_status,
        }
        for r in rows
    ]


@router.get("/anomalies")
async def list_price_anomalies(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(PriceAnomalyEvent))).scalars().all()
    return [
        {
            "anomaly_id": r.anomaly_id,
            "instrument_id": r.instrument_id,
            "anomaly_type": r.anomaly_type,
            "observed_price": float(r.observed_price),
            "deviation_pct": float(r.deviation_pct) if r.deviation_pct is not None else None,
            "status": r.status,
            "reason": r.reason,
        }
        for r in rows
    ]


@router.get("/overrides")
async def list_valuation_overrides(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(ValuationOverrideRequest))).scalars().all()
    return [
        {
            "override_id": r.override_id,
            "instrument_id": r.instrument_id,
            "currency": r.currency,
            "original_price": float(r.original_price),
            "proposed_price": float(r.proposed_price),
            "requester_id": r.requester_id,
            "approver_id": r.approver_id,
            "status": r.status,
        }
        for r in rows
    ]
