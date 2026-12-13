"""M09 FX Forward, FX Swap & Cross-Currency Swap Valuation Engine."""
import math
from typing import Any, Dict, List


def price_fx_forward(
    spot_dom_per_for: float,
    contractual_forward_rate: float,
    foreign_notional: float,
    domestic_rate: float,
    foreign_rate: float,
    time_to_maturity_years: float,
    buy_foreign_currency: bool = True,
) -> Dict[str, float]:
    """
    FX Forward Pricing & Mark-to-Market Valuation.
    S_0 is domestic currency per 1 unit of foreign currency.
    Fair forward: F_{0,T} = S_0 * exp((r_d - r_f) * T).
    Contractual MTM (in domestic currency) = sign * N_for * (F_{0,T} - K) * exp(-r_d * T).
    """
    if spot_dom_per_for <= 0 or contractual_forward_rate <= 0:
        raise ValueError("spot_dom_per_for and contractual_forward_rate must be positive.")

    df_dom = math.exp(-domestic_rate * time_to_maturity_years)
    df_for = math.exp(-foreign_rate * time_to_maturity_years)
    fair_fwd = spot_dom_per_for * (df_for / df_dom)
    forward_points = fair_fwd - spot_dom_per_for

    sign = 1.0 if buy_foreign_currency else -1.0
    mtm_domestic = sign * foreign_notional * (fair_fwd - contractual_forward_rate) * df_dom

    return {
        "spot_rate": spot_dom_per_for,
        "fair_forward_rate": fair_fwd,
        "forward_points": forward_points,
        "contractual_forward_rate": contractual_forward_rate,
        "mtm_domestic": mtm_domestic,
        "discount_factor_domestic": df_dom,
        "discount_factor_foreign": df_for,
    }


def price_fx_swap(
    spot_dom_per_for: float,
    near_rate: float,
    far_rate: float,
    foreign_notional: float,
    domestic_rate: float,
    foreign_rate: float,
    near_years: float,
    far_years: float,
    buy_for_near_sell_for_far: bool = True,
) -> Dict[str, float]:
    """
    FX Swap Valuation: combines near-leg and far-leg FX forward PV in domestic currency.
    """
    near_res = price_fx_forward(
        spot_dom_per_for=spot_dom_per_for,
        contractual_forward_rate=near_rate,
        foreign_notional=foreign_notional,
        domestic_rate=domestic_rate,
        foreign_rate=foreign_rate,
        time_to_maturity_years=near_years,
        buy_foreign_currency=buy_for_near_sell_for_far,
    )
    far_res = price_fx_forward(
        spot_dom_per_for=spot_dom_per_for,
        contractual_forward_rate=far_rate,
        foreign_notional=foreign_notional,
        domestic_rate=domestic_rate,
        foreign_rate=foreign_rate,
        time_to_maturity_years=far_years,
        buy_foreign_currency=not buy_for_near_sell_for_far,
    )
    return {
        "near_leg_pv_domestic": near_res["mtm_domestic"],
        "far_leg_pv_domestic": far_res["mtm_domestic"],
        "swap_pv_domestic": near_res["mtm_domestic"] + far_res["mtm_domestic"],
    }


def price_cross_currency_swap(
    spot_dom_per_for: float,
    domestic_notional: float,
    foreign_notional: float,
    domestic_cashflows: List[float],
    domestic_discount_factors: List[float],
    foreign_cashflows: List[float],
    foreign_discount_factors: List[float],
    receive_domestic_pay_foreign: bool = True,
    include_principal_exchange: bool = True,
) -> Dict[str, Any]:
    """
    Cross-Currency Swap Valuation with currency-specific discount curves and principal exchanges.
    """
    if len(domestic_cashflows) != len(domestic_discount_factors) or len(foreign_cashflows) != len(foreign_discount_factors):
        raise ValueError("Cashflows and discount factors lengths must match for each leg.")

    pv_dom_coupons = sum(cf * df for cf, df in zip(domestic_cashflows, domestic_discount_factors))
    pv_for_coupons = sum(cf * df for cf, df in zip(foreign_cashflows, foreign_discount_factors))

    pv_dom_principal = domestic_notional * domestic_discount_factors[-1] if (include_principal_exchange and domestic_discount_factors) else 0.0
    pv_for_principal = foreign_notional * foreign_discount_factors[-1] if (include_principal_exchange and foreign_discount_factors) else 0.0

    pv_dom_total = pv_dom_coupons + pv_dom_principal
    pv_for_total_in_for = pv_for_coupons + pv_for_principal
    pv_for_total_in_dom = pv_for_total_in_for * spot_dom_per_for

    swap_pv_dom = (pv_dom_total - pv_for_total_in_dom) if receive_domestic_pay_foreign else (pv_for_total_in_dom - pv_dom_total)
    return {
        "pv_domestic_leg": pv_dom_total,
        "pv_foreign_leg_native": pv_for_total_in_for,
        "pv_foreign_leg_domestic": pv_for_total_in_dom,
        "swap_pv_domestic": swap_pv_dom,
    }
