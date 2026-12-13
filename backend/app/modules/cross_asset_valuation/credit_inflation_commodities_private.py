"""M09 Credit-Sensitive, Inflation-Linked, Commodity & Private Asset Valuation."""
import math
from typing import Any, Dict, List


def survival_probability(hazard_rate: float, time_years: float) -> float:
    """Survival probability S(t) = exp(-lambda * t) under constant hazard rate."""
    if hazard_rate < 0:
        raise ValueError("hazard_rate cannot be negative.")
    return math.exp(-hazard_rate * time_years)


def price_credit_risky_bond(
    face_value: float,
    coupon_rate: float,
    risk_free_rate: float,
    hazard_rate: float,
    recovery_rate: float,
    years_to_maturity: float,
    frequency: int = 2,
) -> Dict[str, float]:
    """
    Credit-sensitive bond pricing with survival-weighted coupons/principal
    and discrete-period default recovery cash flows.
    """
    if not (0.0 <= recovery_rate <= 1.0):
        raise ValueError("recovery_rate must be in [0, 1].")
    dt = 1.0 / frequency
    n = max(1, int(round(years_to_maturity * frequency)))
    coupon = face_value * (coupon_rate / frequency)

    pv_coupons = 0.0
    pv_recovery = 0.0
    prev_s = 1.0

    for k in range(1, n + 1):
        tk = k * dt
        df = math.exp(-risk_free_rate * tk)
        s_t = survival_probability(hazard_rate, tk)
        default_prob_in_period = max(0.0, prev_s - s_t)
        pv_coupons += coupon * df * s_t
        pv_recovery += (face_value * recovery_rate) * df * default_prob_in_period
        prev_s = s_t

    df_mat = math.exp(-risk_free_rate * (n * dt))
    s_mat = survival_probability(hazard_rate, n * dt)
    pv_principal = face_value * df_mat * s_mat
    total_pv = pv_coupons + pv_principal + pv_recovery

    return {
        "dirty_price": total_pv,
        "pv_survival_coupons": pv_coupons,
        "pv_survival_principal": pv_principal,
        "pv_expected_recovery": pv_recovery,
        "survival_probability_at_maturity": s_mat,
        "lgd": 1.0 - recovery_rate,
    }


def price_inflation_linked_bond(
    real_face_value: float,
    real_coupon_rate: float,
    real_yield: float,
    reference_cpi: float,
    base_cpi: float,
    years_to_maturity: float,
    frequency: int = 2,
    deflation_floor: bool = True,
) -> Dict[str, float]:
    """
    Inflation-linked bond valuation using Index Ratio = reference_cpi / base_cpi.
    Supports optional deflation floor on principal redemption.
    """
    if base_cpi <= 0 or reference_cpi <= 0:
        raise ValueError("base_cpi and reference_cpi must be strictly positive.")
    index_ratio = reference_cpi / base_cpi
    principal_ratio = max(1.0, index_ratio) if deflation_floor else index_ratio

    n = max(1, int(round(years_to_maturity * frequency)))
    y_per = real_yield / frequency
    indexed_coupon = real_face_value * index_ratio * (real_coupon_rate / frequency)
    indexed_principal = real_face_value * principal_ratio

    pv = 0.0
    for k in range(1, n + 1):
        cf = indexed_coupon + (indexed_principal if k == n else 0.0)
        pv += cf * ((1.0 + y_per) ** (-k))

    return {
        "dirty_price": pv,
        "index_ratio": index_ratio,
        "principal_index_ratio": principal_ratio,
        "indexed_principal": indexed_principal,
        "deflation_floor_applied": deflation_floor and index_ratio < 1.0,
    }


def price_commodity_forward(
    spot_price: float,
    financing_rate: float,
    storage_cost_rate: float,
    convenience_yield: float,
    time_to_maturity_years: float,
) -> Dict[str, float]:
    """
    Commodity forward price: F_{0,T} = S_0 * exp((r + u - y) * T).
    """
    if spot_price <= 0:
        raise ValueError("spot_price must be strictly positive.")
    net_carry = financing_rate + storage_cost_rate - convenience_yield
    fwd = spot_price * math.exp(net_carry * time_to_maturity_years)
    return {
        "spot_price": spot_price,
        "forward_price": fwd,
        "net_carry_rate": net_carry,
    }


def value_private_asset_dcf(
    projected_cash_flows: List[float],
    terminal_value: float,
    discount_rate: float,
) -> Dict[str, float]:
    """Discounted Cash Flow (DCF) valuation for private equity / real assets."""
    if discount_rate <= -1.0:
        raise ValueError("discount_rate must be > -1.0.")
    n = len(projected_cash_flows)
    pv_cfs = sum(cf / ((1.0 + discount_rate) ** (i + 1)) for i, cf in enumerate(projected_cash_flows))
    pv_tv = terminal_value / ((1.0 + discount_rate) ** max(1, n))
    return {
        "model": "PRIVATE_DCF",
        "pv_cash_flows": pv_cfs,
        "pv_terminal_value": pv_tv,
        "enterprise_fair_value": pv_cfs + pv_tv,
        "valuation_status": "ESTIMATED",
    }


def value_private_asset_comparable(
    metric_value: float,
    peer_multiple: float,
    illiquidity_discount_pct: float = 0.0,
) -> Dict[str, float]:
    """Comparable-multiple valuation for private investments with explicit illiquidity discount."""
    gross = metric_value * peer_multiple
    net = gross * (1.0 - illiquidity_discount_pct / 100.0)
    return {
        "model": "COMPARABLE_MULTIPLES",
        "gross_implied_value": gross,
        "illiquidity_discount_pct": illiquidity_discount_pct,
        "estimated_fair_value": net,
        "valuation_status": "ESTIMATED",
    }
