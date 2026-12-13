"""Independent Known-Answer & Integration Tests for M09 Cross-Asset Pricing & Valuation."""
import math
from datetime import date, datetime, timezone
from decimal import Decimal
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.app.core.database import Base
import backend.app.modules.market_reference_data.models  # noqa: F401
import backend.app.modules.cross_asset_valuation.models  # noqa: F401

from backend.app.modules.cross_asset_valuation.cash_valuation import value_cash_balance
from backend.app.modules.cross_asset_valuation.credit_inflation_commodities_private import (
    price_commodity_forward,
    price_credit_risky_bond,
    price_inflation_linked_bond,
    value_private_asset_comparable,
    value_private_asset_dcf,
)
from backend.app.modules.cross_asset_valuation.curve_engine import (
    bootstrap_par_curve,
    build_interpolated_curve,
    forward_rate_from_dfs,
    rate_to_discount_factor,
)
from backend.app.modules.cross_asset_valuation.derivatives_options import (
    price_equity_forward,
    price_interest_rate_swap,
    price_option_binomial_crr,
    price_option_black76,
    price_option_bsm,
    solve_implied_volatility,
    value_outstanding_forward,
)
from backend.app.modules.cross_asset_valuation.fixed_income import (
    price_fixed_rate_bond,
    price_floating_rate_note,
)
from backend.app.modules.cross_asset_valuation.fx_valuation import (
    price_cross_currency_swap,
    price_fx_forward,
    price_fx_swap,
)
from backend.app.modules.cross_asset_valuation.models import FairValueLevel
from backend.app.modules.cross_asset_valuation.schemas import (
    FairValueAssessmentCreate,
    IpvVerifyRequest,
    ValuationAdjustmentCreate,
    ValuationModelCreate,
)
from backend.app.modules.cross_asset_valuation.service import CrossAssetValuationService
from backend.app.modules.market_reference_data.models import FxRateType
from backend.app.modules.market_reference_data.schemas import FxRateObservationCreate
from backend.app.modules.market_reference_data.service import MarketReferenceDataService


@pytest_asyncio.fixture
async def db_session() -> AsyncSession:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with session_maker() as session:
        yield session
    await engine.dispose()


@pytest.mark.asyncio
async def test_cash_valuation_and_fx_conversion(db_session: AsyncSession):
    ts = datetime(2026, 6, 1, 10, 0, tzinfo=timezone.utc)
    await MarketReferenceDataService.record_fx_rate(
        db_session,
        FxRateObservationCreate(
            pair_code="EUR/USD",
            base_currency="EUR",
            quote_currency="USD",
            rate_type=FxRateType.SPOT,
            mid_rate=Decimal("1.1000"),
            observation_timestamp=ts,
        ),
    )
    res = await value_cash_balance(
        db_session,
        balance_local=Decimal("10000"),
        accrued_interest_local=Decimal("50"),
        local_currency="EUR",
        base_currency="USD",
        as_of=ts,
    )
    assert res["status"] == "CALCULATED"
    assert res["local_value"] == Decimal("10050.0000")
    assert res["base_value"] == Decimal("11055.0000")


def test_yield_curve_bootstrapping_negative_rates_and_forwards():
    # Flat 5% par curve -> bootstrapped DFs and forward rates
    boot = bootstrap_par_curve([(1.0, 0.05), (2.0, 0.05)], frequency=1)
    assert abs(boot[0]["discount_factor"] - (1.0 / 1.05)) < 1e-10
    assert abs(boot[1]["discount_factor"] - (1.0 / (1.05 ** 2))) < 1e-10

    fwd_1_2 = forward_rate_from_dfs(
        boot[0]["discount_factor"], boot[1]["discount_factor"], 1.0, 2.0
    )
    assert abs(fwd_1_2 - math.log(1.05)) < 1e-10

    # Negative rates must be supported without silent rejection
    neg_curve = build_interpolated_curve(
        [(1.0, -0.005), (5.0, 0.010)],
        query_tenors=[3.0],
        interpolation="LINEAR",
        compounding="CONTINUOUS",
    )
    assert neg_curve["diagnostics"]["has_negative_rates"] is True
    assert abs(neg_curve["points"][0]["zero_rate"] - 0.0025) < 1e-10
    assert abs(neg_curve["points"][0]["discount_factor"] - rate_to_discount_factor(0.0025, 3.0)) < 1e-10


def test_fixed_income_par_bond_zero_coupon_and_frn():
    # Par bond: coupon_rate == yield_to_maturity (5%) -> clean_price == 100.0
    par = price_fixed_rate_bond(
        face_value=100.0,
        coupon_rate=0.05,
        years_to_maturity=5.0,
        yield_to_maturity=0.05,
        frequency=2,
        accrued_fraction_of_period=0.0,
    )
    assert abs(par["clean_price"] - 100.0) < 1e-9
    assert abs(par["dirty_price"] - (par["clean_price"] + par["accrued_interest"])) < 1e-12

    # Zero-coupon 4-year bond: Macaulay duration == 4.0
    zc = price_fixed_rate_bond(
        face_value=1000.0,
        coupon_rate=0.0,
        years_to_maturity=4.0,
        yield_to_maturity=0.06,
        frequency=0,
    )
    assert abs(zc["dirty_price"] - 1000.0 / (1.06 ** 4)) < 1e-9
    assert abs(zc["macaulay_duration"] - 4.0) < 1e-9

    # FRN trading at par when quoted_margin == discount_margin
    frn = price_floating_rate_note(
        face_value=100.0,
        reference_rate=0.04,
        quoted_margin_bps=100.0,
        discount_margin_bps=100.0,
        years_to_maturity=3.0,
    )
    assert abs(frn["dirty_price"] - 100.0) < 1e-9


def test_options_bsm_black76_binomial_and_implied_vol():
    s, k, t, r, q, vol = 100.0, 100.0, 1.0, 0.05, 0.02, 0.25
    bsm_c = price_option_bsm(s, k, t, r, vol, "CALL", dividend_yield=q)
    bsm_p = price_option_bsm(s, k, t, r, vol, "PUT", dividend_yield=q)
    # Put-Call Parity
    assert abs((bsm_c["price"] - bsm_p["price"]) - (s * math.exp(-q * t) - k * math.exp(-r * t))) < 1e-9

    # Implied Volatility must recover exact 0.25
    iv_res = solve_implied_volatility(bsm_c["price"], s, k, t, r, "CALL", dividend_yield=q)
    assert iv_res["status"] == "CONVERGED"
    assert abs(iv_res["implied_volatility"] - vol) < 1e-6

    # Invalid arbitrage-violating price must fail closed (never fabricate IV)
    iv_bad = solve_implied_volatility(150.0, s, k, t, r, "CALL", dividend_yield=q)
    assert iv_bad["status"] == "SOLVER_FAILED"
    assert iv_bad["implied_volatility"] is None

    # Black-76 with F = S * exp((r-q)T) must match BSM!
    fwd = price_equity_forward(s, r, q, t)
    b76_c = price_option_black76(fwd, k, t, r, vol, "CALL")
    assert abs(b76_c["price"] - bsm_c["price"]) < 1e-8

    # American Put >= European Put in CRR Binomial Tree
    eu_p = price_option_binomial_crr(s, k, t, r, vol, "PUT", "EUROPEAN", dividend_yield=0.0, steps=80)
    am_p = price_option_binomial_crr(s, k, t, r, vol, "PUT", "AMERICAN", dividend_yield=0.0, steps=80)
    assert am_p["price"] >= eu_p["price"] - 1e-9

    # Swap PV = 0 when fixed_rate == floating_forward_rates
    sw = price_interest_rate_swap(
        notional=1_000_000,
        fixed_rate=0.04,
        floating_forward_rates=[0.04, 0.04],
        discount_factors=[0.98, 0.96],
        year_fractions=[0.5, 0.5],
    )
    assert abs(sw["swap_pv"]) < 1e-9

    # Outstanding forward MTM
    fwd_mtm = value_outstanding_forward(100.0, fwd, r, q, t, quantity=10.0)
    assert abs(fwd_mtm["mtm_value"]) < 1e-9


def test_fx_forward_swap_credit_inflation_commodity_private():
    # FX Forward at fair forward -> MTM = 0
    fair_fx_fwd = 85.0 * math.exp((0.06 - 0.04) * 1.0)
    fx0 = price_fx_forward(85.0, fair_fx_fwd, 1000.0, 0.06, 0.04, 1.0)
    assert abs(fx0["mtm_domestic"]) < 1e-9

    # FX Forward off-market
    fx1 = price_fx_forward(85.0, 84.0, 1000.0, 0.06, 0.04, 1.0, buy_foreign_currency=True)
    assert fx1["mtm_domestic"] > 0.0

    # FX Swap & Cross-Currency Swap
    fx_sw = price_fx_swap(85.0, 85.1, 86.0, 1000.0, 0.06, 0.04, 0.25, 1.0)
    assert "swap_pv_domestic" in fx_sw
    ccs = price_cross_currency_swap(1.10, 1100.0, 1000.0, [55.0], [0.95], [50.0], [0.95])
    assert abs(ccs["swap_pv_domestic"]) < 1e-9

    # Credit-risky bond < Risk-free bond
    cr_bond = price_credit_risky_bond(100.0, 0.05, 0.04, hazard_rate=0.03, recovery_rate=0.40, years_to_maturity=3.0)
    rf_bond = price_credit_risky_bond(100.0, 0.05, 0.04, hazard_rate=0.0, recovery_rate=0.40, years_to_maturity=3.0)
    assert cr_bond["dirty_price"] < rf_bond["dirty_price"]

    # Inflation-linked bond with deflation floor
    ilb = price_inflation_linked_bond(100.0, 0.02, 0.01, reference_cpi=95.0, base_cpi=100.0, years_to_maturity=2.0, deflation_floor=True)
    assert ilb["deflation_floor_applied"] is True
    assert ilb["indexed_principal"] == 100.0

    # Commodity forward
    cmd = price_commodity_forward(80.0, 0.05, 0.02, 0.03, 1.0)
    assert abs(cmd["forward_price"] - 80.0 * math.exp(0.04)) < 1e-9

    # Private DCF & Multiples
    dcf = value_private_asset_dcf([100.0, 110.0], terminal_value=1000.0, discount_rate=0.10)
    expected_dcf = 100.0 / 1.1 + 110.0 / (1.1 ** 2) + 1000.0 / (1.1 ** 2)
    assert abs(dcf["enterprise_fair_value"] - expected_dcf) < 1e-9
    mult = value_private_asset_comparable(50.0, 12.0, illiquidity_discount_pct=20.0)
    assert abs(mult["estimated_fair_value"] - 480.0) < 1e-9


@pytest.mark.asyncio
async def test_fair_value_hierarchy_ipv_and_adjustments(db_session: AsyncSession):
    await CrossAssetValuationService.register_model(
        db_session,
        ValuationModelCreate(
            model_code="BSM_V1",
            model_name="Black-Scholes-Merton",
            supported_asset_classes=["DERIVATIVES"],
            purpose="European option pricing",
            mathematical_formula="S*exp(-qT)*N(d1) - K*exp(-rT)*N(d2)",
        ),
    )

    with pytest.raises(ValueError):
        await CrossAssetValuationService.assess_fair_value(
            db_session,
            FairValueAssessmentCreate(
                instrument_id="PRIV_1",
                valuation_date=date(2026, 6, 1),
                fair_value_level=FairValueLevel.LEVEL_1,
                unobservable_inputs=["illiquidity_discount"],
                rationale="Invalid L1 test",
            ),
        )

    fv = await CrossAssetValuationService.assess_fair_value(
        db_session,
        FairValueAssessmentCreate(
            instrument_id="PRIV_1",
            valuation_date=date(2026, 6, 1),
            fair_value_level=FairValueLevel.LEVEL_3,
            unobservable_inputs=["manager_dcf_discount_rate"],
            rationale="Significant unobservable DCF discount rate",
        ),
    )
    assert fv.fair_value_level == "LEVEL_3"

    ipv_exc = await CrossAssetValuationService.verify_independent_price(
        db_session,
        IpvVerifyRequest(
            instrument_id="BOND_1",
            valuation_date=date(2026, 6, 1),
            currency="USD",
            primary_price=Decimal("102.50"),
            primary_source="VENDOR_A",
            independent_price=Decimal("100.00"),
            independent_source="VENDOR_B",
            tolerance_pct=Decimal("1.0"),
        ),
    )
    assert ipv_exc.status == "EXCEPTION"
    assert ipv_exc.rel_difference_pct == Decimal("2.500000")

    excs = await CrossAssetValuationService.list_ipv_exceptions(db_session)
    assert len(excs) == 1

    adj = await CrossAssetValuationService.record_adjustment(
        db_session,
        ValuationAdjustmentCreate(
            instrument_id="BOND_1",
            adjustment_type="LIQUIDITY",
            amount=Decimal("-0.50"),
            currency="USD",
            methodology="Bid-ask mid-to-bid liquidity haircut",
            effective_date=date(2026, 6, 1),
        ),
    )
    assert adj.adjustment_type == "LIQUIDITY"
