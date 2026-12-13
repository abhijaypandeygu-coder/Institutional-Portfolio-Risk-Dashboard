"""FastAPI Router for M10 Active Exposure & Tracking Error."""
from fastapi import APIRouter, HTTPException
from backend.app.modules.portfolio_analytics.active_risk.active_math import (
    compute_active_and_relative_exposures,
    compute_ex_ante_tracking_error,
    compute_ex_post_tracking_error,
)
from backend.app.modules.portfolio_analytics.active_risk.schemas import (
    ActiveExposureRequest,
    ExAnteTrackingErrorRequest,
    ExPostTrackingErrorRequest,
)

router = APIRouter(prefix="/api/v1/analytics", tags=["M10 Active Exposure & Tracking Error"])


@router.post("/active-exposure")
async def calculate_active_exposure(payload: ActiveExposureRequest):
    return compute_active_and_relative_exposures(
        payload.portfolio_weights, payload.benchmark_weights
    )


@router.post("/tracking-error/ex-post")
async def calculate_ex_post_te(payload: ExPostTrackingErrorRequest):
    try:
        return compute_ex_post_tracking_error(
            payload.portfolio_returns,
            payload.benchmark_returns,
            payload.periods_per_year,
            payload.ddof,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/tracking-error/ex-ante")
async def calculate_ex_ante_te(payload: ExAnteTrackingErrorRequest):
    try:
        return compute_ex_ante_tracking_error(
            payload.active_weights, payload.covariance_matrix, payload.asset_ids
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
