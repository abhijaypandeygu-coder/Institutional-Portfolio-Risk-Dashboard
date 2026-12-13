"""Unit tests for M08-M10 Portfolio Accounting, Cross-Asset Valuation, and Performance."""
from datetime import date
from decimal import Decimal
import math
import pytest

from backend.app.modules.cross_asset_valuation.derivatives_options import (
    price_equity_forward,
    price_option_black76,
    price_option_bsm,
    value_futures_variation,
    value_outstanding_forward,
)
from backend.app.modules.cross_asset_valuation.fixed_income import (
    day_count_fraction,
    price_fixed_rate_bond,
)
from backend.app.modules.cross_asset_valuation.fx_valuation import (
    price_fx_forward,
    price_fx_swap,
)
from backend.app.modules.reporting_attribution_audit.portfolio_performance.services.return_math import (
    calculate_modified_dietz,
    calculate_subperiod_twr,
    compound_returns,
)
from backend.tests.utils.assertions import assert_close, assert_decimal_equal


@pytest.mark.unit
@pytest.mark.calculation
@pytest.mark.financial_precision
def test_twr_modified_dietz_and_compounding():
    # TWR: 100 -> 115 with +5 inflow at boundary => (115 - 5)/100 - 1 = 0.10
    twr = calculate_subperiod_twr(Decimal("100"), Decimal("115"), net_external_flow=Decimal("5"))
    assert_decimal_equal(twr, Decimal("0.10"))
    assert calculate_subperiod_twr(Decimal("0"), Decimal("100")) is None
    assert calculate_subperiod_twr(Decimal("100"), Decimal("50"), net_external_flow=Decimal("60")) is None

    # Modified Dietz: 100 start, +20 midpoint flow, 132 end => (132 - 100 - 20) / (100 + 0.5*20) = 12/110
    md = calculate_modified_dietz(
        v_start=Decimal("100"),
        v_end=Decimal("132"),
        cash_flows=[(date(2026, 1, 16), Decimal("20"))],
        start_date=date(2026, 1, 1),
        end_date=date(2026, 1, 31),
    )
    assert_decimal_equal(md, Decimal("12") / Decimal("110"))
    assert_decimal_equal(
        calculate_modified_dietz(Decimal("100"), Decimal("100"), [], date(2026, 1, 1), date(2026, 1, 1)),
        Decimal("0.0"),
    )

    # Compounding: (1 + 0.10)*(1 - 0.10) - 1 = -0.01
    assert_decimal_equal(compound_returns([Decimal("0.10"), Decimal("-0.10")]), Decimal("-0.01"))


@pytest.mark.unit
@pytest.mark.calculation
def test_fixed_income_day_count_and_bond_pricing():
    assert_close(day_count_fraction(date(2026, 1, 1), date(2026, 7, 1), "ACT/365"), 181.0 / 365.0)
    assert_close(day_count_fraction(date(2026, 1, 1), date(2026, 7, 1), "ACT/360"), 181.0 / 360.0)
    assert_close(day_count_fraction(date(2026, 1, 1), date(2026, 7, 1), "30/360"), 180.0 / 360.0)
    assert day_count_fraction(date(2026, 7, 1), date(2026, 1, 1), "ACT/365") == 0.0

    # Zero-coupon bond: 1000 / (1.05)^2 = 907.029478...
    zcb = price_fixed_rate_bond(face_value=1000.0, coupon_rate=0.0, years_to_maturity=2.0, yield_to_maturity=0.05, frequency=0)
    assert_close(zcb["dirty_price"], 1000.0 / (1.05 ** 2), abs_tol=1e-6)
    assert_close(zcb["macaulay_duration"], 2.0, abs_tol=1e-9)

    # Par coupon bond (coupon == ytm) -> dirty_price == face_value
    par = price_fixed_rate_bond(face_value=100.0, coupon_rate=0.06, years_to_maturity=5.0, yield_to_maturity=0.06, frequency=2)
    assert_close(par["clean_price"], 100.0, abs_tol=1e-6)

    with pytest.raises(ValueError, match="strictly positive"):
        price_fixed_rate_bond(face_value=0.0, coupon_rate=0.05, years_to_maturity=1.0, yield_to_maturity=0.05)


@pytest.mark.unit
@pytest.mark.calculation
def test_fx_forward_cip_and_fx_swap():
    spot, r_d, r_f, t = 83.0, 0.06, 0.04, 1.0
    expected_fwd = spot * math.exp((r_d - r_f) * t)
    res_buy = price_fx_forward(spot, expected_fwd, 100_000.0, r_d, r_f, t, buy_foreign_currency=True)
    assert_close(res_buy["fair_forward_rate"], expected_fwd, abs_tol=1e-9)
    assert_close(res_buy["mtm_domestic"], 0.0, abs_tol=1e-9)

    # Off-market strike: buying below fair forward yields positive MTM, selling yields negative opposite MTM
    buy_itm = price_fx_forward(spot, 82.0, 100_000.0, r_d, r_f, t, buy_foreign_currency=True)
    sell_itm = price_fx_forward(spot, 82.0, 100_000.0, r_d, r_f, t, buy_foreign_currency=False)
    assert buy_itm["mtm_domestic"] > 0.0
    assert_close(buy_itm["mtm_domestic"], -sell_itm["mtm_domestic"], abs_tol=1e-9)

    swap = price_fx_swap(spot, 83.1, 84.5, 50_000.0, r_d, r_f, 0.25, 1.0)
    assert_close(swap["swap_pv_domestic"], swap["near_leg_pv_domestic"] + swap["far_leg_pv_domestic"], abs_tol=1e-9)

    with pytest.raises(ValueError):
        price_fx_forward(0.0, 83.0, 1000.0, r_d, r_f, t)


@pytest.mark.unit
@pytest.mark.calculation
@pytest.mark.risk_model
def test_derivatives_forwards_futures_and_bsm_put_call_parity():
    fwd = price_equity_forward(spot=100.0, risk_free_rate=0.05, dividend_yield=0.02, time_to_maturity_years=1.0)
    assert_close(fwd, 100.0 * math.exp(0.03), abs_tol=1e-9)

    mtm = value_outstanding_forward(100.0, fwd, 0.05, 0.02, 1.0, quantity=10.0, is_long=True)
    assert_close(mtm["mtm_value"], 0.0, abs_tol=1e-8)

    fut = value_futures_variation(2510.0, 2500.0, contracts=4.0, contract_multiplier=50.0)
    assert_close(fut["variation_margin_pnl"], 2000.0, abs_tol=1e-9)

    # Put-Call Parity: C - P = S*exp(-qT) - K*exp(-rT)
    s, k, t, r, q, vol = 105.0, 100.0, 0.5, 0.05, 0.01, 0.25
    call = price_option_bsm(s, k, t, r, vol, "CALL", dividend_yield=q)
    put = price_option_bsm(s, k, t, r, vol, "PUT", dividend_yield=q)
    parity_rhs = s * math.exp(-q * t) - k * math.exp(-r * t)
    assert_close(call["price"] - put["price"], parity_rhs, abs_tol=1e-8)

    # Expiry intrinsic value
    exp_call = price_option_bsm(105.0, 100.0, 0.0, r, vol, "CALL")
    assert_close(exp_call["price"], 5.0, abs_tol=1e-9)

    # Black-76 symmetry at F == K -> Call == Put
    b76_c = price_option_black76(100.0, 100.0, 1.0, 0.04, 0.20, "CALL")
    b76_p = price_option_black76(100.0, 100.0, 1.0, 0.04, 0.20, "PUT")
    assert_close(b76_c["price"], b76_p["price"], abs_tol=1e-8)

    with pytest.raises(ValueError, match="Unsupported option_type"):
        price_option_bsm(s, k, t, r, vol, "STRADDLE")
