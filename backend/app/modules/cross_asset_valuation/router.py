"""FastAPI Router for M09 Cross-Asset Pricing, Valuation & Fair Value Hierarchy."""
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.cross_asset_valuation.cash_valuation import value_cash_balance
from backend.app.modules.cross_asset_valuation.curve_engine import (
    bootstrap_par_curve,
    build_interpolated_curve,
)
from backend.app.modules.cross_asset_valuation.derivatives_options import (
    price_option_binomial_crr,
    price_option_black76,
    price_option_bsm,
    solve_implied_volatility,
)
from backend.app.modules.cross_asset_valuation.fixed_income import price_fixed_rate_bond
from backend.app.modules.cross_asset_valuation.fx_valuation import (
    price_fx_forward,
    price_fx_swap,
)
from backend.app.modules.cross_asset_valuation.schemas import (
    BondPriceRequest,
    CashValuationRequest,
    CurveBootstrapRequest,
    CurveBuildRequest,
    FairValueAssessmentCreate,
    FairValueAssessmentResponse,
    FxForwardPriceRequest,
    FxSwapPriceRequest,
    ImpliedVolRequest,
    IpvRecordResponse,
    IpvVerifyRequest,
    OptionPriceRequest,
    ValuationAdjustmentCreate,
    ValuationAdjustmentResponse,
    ValuationModelCreate,
    ValuationModelResponse,
)
from backend.app.modules.cross_asset_valuation.service import CrossAssetValuationService

router = APIRouter(prefix="/api/v1/valuation", tags=["M09 Cross-Asset Pricing & Valuation"])


@router.post("/models", response_model=ValuationModelResponse)
async def register_valuation_model(
    payload: ValuationModelCreate, db: AsyncSession = Depends(get_db)
):
    return await CrossAssetValuationService.register_model(db, payload)


@router.get("/models", response_model=List[ValuationModelResponse])
async def list_valuation_models(db: AsyncSession = Depends(get_db)):
    return await CrossAssetValuationService.list_models(db)


@router.post("/cash")
async def value_cash(payload: CashValuationRequest, db: AsyncSession = Depends(get_db)):
    return await value_cash_balance(
        db,
        balance_local=payload.balance_local,
        accrued_interest_local=payload.accrued_interest_local,
        local_currency=payload.local_currency,
        base_currency=payload.base_currency,
        is_cash_equivalent=payload.is_cash_equivalent,
        is_restricted=payload.is_restricted,
        as_of=payload.as_of,
    )


@router.post("/curves/build")
async def build_yield_curve(payload: CurveBuildRequest):
    try:
        return build_interpolated_curve(
            payload.tenor_points,
            payload.query_tenors,
            interpolation=payload.interpolation,
            compounding=payload.compounding,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/curves/bootstrap")
async def bootstrap_curve(payload: CurveBootstrapRequest):
    try:
        return {"bootstrapped_points": bootstrap_par_curve(payload.par_quotes, payload.frequency)}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/bonds/price")
async def price_bond(payload: BondPriceRequest):
    try:
        return price_fixed_rate_bond(
            face_value=payload.face_value,
            coupon_rate=payload.coupon_rate,
            years_to_maturity=payload.years_to_maturity,
            yield_to_maturity=payload.yield_to_maturity,
            frequency=payload.frequency,
            credit_spread=payload.credit_spread,
            accrued_fraction_of_period=payload.accrued_fraction_of_period,
            day_count_convention=payload.day_count_convention,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/options/price")
async def price_option(payload: OptionPriceRequest):
    mod = payload.model.upper()
    try:
        if mod == "BLACK_SCHOLES_MERTON":
            return price_option_bsm(
                payload.spot_or_forward,
                payload.strike,
                payload.time_to_expiry_years,
                payload.risk_free_rate,
                payload.volatility,
                payload.option_type,
                payload.dividend_yield,
            )
        if mod == "BLACK_76":
            return price_option_black76(
                payload.spot_or_forward,
                payload.strike,
                payload.time_to_expiry_years,
                payload.risk_free_rate,
                payload.volatility,
                payload.option_type,
            )
        if mod == "BINOMIAL_CRR":
            return price_option_binomial_crr(
                payload.spot_or_forward,
                payload.strike,
                payload.time_to_expiry_years,
                payload.risk_free_rate,
                payload.volatility,
                payload.option_type,
                payload.exercise_style,
                payload.dividend_yield,
                payload.steps,
            )
        raise ValueError(f"Unsupported option pricing model: {payload.model}")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/options/implied-volatility")
async def compute_implied_vol(payload: ImpliedVolRequest):
    return solve_implied_volatility(
        market_price=payload.market_price,
        spot=payload.spot,
        strike=payload.strike,
        time_to_expiry_years=payload.time_to_expiry_years,
        risk_free_rate=payload.risk_free_rate,
        option_type=payload.option_type,
        dividend_yield=payload.dividend_yield,
    )


@router.post("/fx/forwards/price")
async def price_fx_fwd(payload: FxForwardPriceRequest):
    try:
        return price_fx_forward(**payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/fx/swaps/price")
async def price_fx_swp(payload: FxSwapPriceRequest):
    try:
        return price_fx_swap(**payload.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/fair-value/assess", response_model=FairValueAssessmentResponse)
async def assess_fair_value(
    payload: FairValueAssessmentCreate, db: AsyncSession = Depends(get_db)
):
    try:
        return await CrossAssetValuationService.assess_fair_value(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/ipv/verify", response_model=IpvRecordResponse)
async def verify_independent_price(
    payload: IpvVerifyRequest, db: AsyncSession = Depends(get_db)
):
    return await CrossAssetValuationService.verify_independent_price(db, payload)


@router.get("/ipv/exceptions", response_model=List[IpvRecordResponse])
async def list_ipv_exceptions(db: AsyncSession = Depends(get_db)):
    return await CrossAssetValuationService.list_ipv_exceptions(db)


@router.post("/adjustments", response_model=ValuationAdjustmentResponse)
async def record_valuation_adjustment(
    payload: ValuationAdjustmentCreate, db: AsyncSession = Depends(get_db)
):
    return await CrossAssetValuationService.record_adjustment(db, payload)
