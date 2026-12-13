"""M25 Explainable Risk, Drill-Down, Scenario Comparison & Preferences Router."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.dashboard_visualization.explainable_ux.contracts import (
    DashboardUserPreference,
)
from backend.app.modules.dashboard_visualization.explainable_ux.service import (
    ExplainableUxService,
)

router = APIRouter(prefix="/api/v1/dashboard/ux", tags=["M25 Explainable UX & Drill-Down"])


class PreferenceUpdateRequest(BaseModel):
    user_id: str = "default-analyst"
    preferred_portfolio_id: Optional[str] = None
    preferred_currency: str = "USD"
    default_horizon_days: int = 1
    saved_filters: Dict[str, Any] = Field(default_factory=dict)


@router.get("/metrics/{portfolio_id}/explain")
async def get_explainable_metrics(portfolio_id: str) -> List[Dict[str, Any]]:
    metrics = ExplainableUxService.get_portfolio_explainable_metrics(portfolio_id)
    return [m.model_dump(mode="json") for m in metrics]


@router.get("/portfolios/{portfolio_id}/drilldown")
async def get_portfolio_drilldown(portfolio_id: str) -> Dict[str, Any]:
    return ExplainableUxService.build_portfolio_drilldown(portfolio_id)


@router.get("/scenarios/{portfolio_id}/compare")
async def compare_scenarios(portfolio_id: str) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    rows = ExplainableUxService.compare_scenarios_ux(
        baseline_valuation_ts=now,
        baseline_model_version="2.1.0",
        scenarios=[
            {
                "scenario_id": "SCN_2008_GFC",
                "scenario_name": "2008 Global Financial Crisis Shock",
                "scenario_category": "HISTORICAL_STRESS",
                "valuation_timestamp": now,
                "model_version": "2.1.0",
                "baseline_nav": 5000000.0,
                "scenario_nav": 3825000.0,
                "pnl_delta": -1175000.0,
                "var_99_delta": 215000.0,
            },
            {
                "scenario_id": "SCN_RATE_UP_200BP",
                "scenario_name": "Parallel Yield Curve +200bps",
                "scenario_category": "HYPOTHETICAL_SHOCK",
                "valuation_timestamp": now - timedelta(hours=2),
                "model_version": "2.0.0",
                "baseline_nav": 5000000.0,
                "scenario_nav": 4710000.0,
                "pnl_delta": -290000.0,
                "var_99_delta": 48500.0,
            },
        ],
    )
    return {
        "portfolio_id": portfolio_id,
        "baseline_valuation_timestamp": now.isoformat(),
        "baseline_model_version": "2.1.0",
        "comparisons": [r.model_dump(mode="json") for r in rows],
    }


@router.get("/preferences")
async def get_preferences(
    user_id: str = "default-analyst", db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    pref = (
        await db.execute(
            select(DashboardUserPreference).where(DashboardUserPreference.user_id == user_id)
        )
    ).scalar_one_or_none()
    if pref is None:
        return {
            "user_id": user_id,
            "preferred_portfolio_id": None,
            "preferred_currency": "USD",
            "default_horizon_days": 1,
            "saved_filters": {},
        }
    return {
        "user_id": pref.user_id,
        "preferred_portfolio_id": pref.preferred_portfolio_id,
        "preferred_currency": pref.preferred_currency,
        "default_horizon_days": pref.default_horizon_days,
        "saved_filters": pref.saved_filters,
    }


@router.put("/preferences")
async def update_preferences(
    req: PreferenceUpdateRequest, db: AsyncSession = Depends(get_db)
) -> Dict[str, Any]:
    pref = await ExplainableUxService.upsert_user_preference(
        db=db,
        user_id=req.user_id,
        preferred_portfolio_id=req.preferred_portfolio_id,
        preferred_currency=req.preferred_currency,
        default_horizon_days=req.default_horizon_days,
        saved_filters=req.saved_filters,
    )
    await db.commit()
    return {
        "user_id": pref.user_id,
        "preferred_portfolio_id": pref.preferred_portfolio_id,
        "preferred_currency": pref.preferred_currency,
        "default_horizon_days": pref.default_horizon_days,
        "saved_filters": pref.saved_filters,
    }
