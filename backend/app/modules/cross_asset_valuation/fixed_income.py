"""M09 Fixed-Income Pricing, Clean/Dirty Price, Accrued Interest & Duration/Convexity."""
from datetime import date
import math
from typing import Any, Dict, List, Optional


def day_count_fraction(start: date, end: date, convention: str = "ACT/ACT") -> float:
    """Compute year fraction between two dates under documented day-count conventions."""
    if end <= start:
        return 0.0
    conv = convention.upper()
    if conv == "ACT/365":
        return (end - start).days / 365.0
    if conv == "ACT/360":
        return (end - start).days / 360.0
    if conv == "30/360":
        d1 = min(start.day, 30)
        d2 = 30 if (end.day == 31 and d1 == 30) else end.day
        days_360 = 360 * (end.year - start.year) + 30 * (end.month - start.month) + (d2 - d1)
        return days_360 / 360.0
    # Default ACT/ACT
    return (end - start).days / 365.25


def price_fixed_rate_bond(
    face_value: float,
    coupon_rate: float,
    years_to_maturity: float,
    yield_to_maturity: float,
    frequency: int = 2,
    credit_spread: float = 0.0,
    accrued_fraction_of_period: float = 0.0,
    day_count_convention: str = "ACT/ACT",
) -> Dict[str, Any]:
    """
    Price a fixed-rate or zero-coupon bond via cash-flow discounting.
    Returns Dirty Price, Accrued Interest, Clean Price (Dirty - Accrued),
    Macaulay Duration, Modified Duration, Convexity, and DV01.
    """
    if face_value <= 0:
        raise ValueError("face_value must be strictly positive.")
    if years_to_maturity <= 0:
        return {
            "dirty_price": face_value,
            "accrued_interest": 0.0,
            "clean_price": face_value,
            "macaulay_duration": 0.0,
            "modified_duration": 0.0,
            "convexity": 0.0,
            "dv01": 0.0,
            "day_count_convention": day_count_convention,
        }

    total_yield = yield_to_maturity + credit_spread

    if frequency == 0 or coupon_rate == 0.0:
        # Zero-coupon bond (annual compounding convention)
        dirty = face_value / ((1.0 + total_yield) ** years_to_maturity)
        mac_dur = years_to_maturity
        mod_dur = mac_dur / (1.0 + total_yield)
        convexity = (years_to_maturity * (years_to_maturity + 1.0)) / ((1.0 + total_yield) ** 2)
        dv01 = dirty * mod_dur * 0.0001
        return {
            "dirty_price": dirty,
            "accrued_interest": 0.0,
            "clean_price": dirty,
            "macaulay_duration": mac_dur,
            "modified_duration": mod_dur,
            "convexity": convexity,
            "dv01": dv01,
            "day_count_convention": day_count_convention,
        }

    n_remaining = max(1, int(math.ceil(years_to_maturity * frequency)))
    coupon_pmt = face_value * (coupon_rate / frequency)
    y_per = total_yield / frequency
    if y_per <= -1.0:
        raise ValueError("Periodic yield must be > -1.0.")

    # Time in periods to each cash flow: first cash flow is at (1 - accrued_fraction_of_period)
    accrued_interest = coupon_pmt * accrued_fraction_of_period
    dirty_price = 0.0
    weighted_time_pv = 0.0
    weighted_conv_pv = 0.0

    for k in range(1, n_remaining + 1):
        period_t = k - accrued_fraction_of_period
        if period_t <= 0:
            period_t = float(k)
        years_t = period_t / frequency
        cf = coupon_pmt + (face_value if k == n_remaining else 0.0)
        df = (1.0 + y_per) ** (-period_t)
        pv = cf * df
        dirty_price += pv
        weighted_time_pv += years_t * pv
        weighted_conv_pv += pv * period_t * (period_t + 1.0) / ((frequency ** 2) * ((1.0 + y_per) ** 2))

    clean_price = dirty_price - accrued_interest
    mac_dur = weighted_time_pv / dirty_price if dirty_price > 0 else 0.0
    mod_dur = mac_dur / (1.0 + y_per)
    convexity = weighted_conv_pv / dirty_price if dirty_price > 0 else 0.0
    dv01 = dirty_price * mod_dur * 0.0001

    return {
        "dirty_price": dirty_price,
        "accrued_interest": accrued_interest,
        "clean_price": clean_price,
        "macaulay_duration": mac_dur,
        "modified_duration": mod_dur,
        "convexity": convexity,
        "dv01": dv01,
        "effective_yield": total_yield,
        "day_count_convention": day_count_convention,
    }


def price_floating_rate_note(
    face_value: float,
    reference_rate: float,
    quoted_margin_bps: float,
    discount_margin_bps: float,
    years_to_maturity: float,
    frequency: int = 4,
) -> Dict[str, Any]:
    """Price a Floating-Rate Note (FRN) by discounting projected floating coupons + par."""
    n = max(1, int(math.ceil(years_to_maturity * frequency)))
    proj_rate = reference_rate + quoted_margin_bps / 10000.0
    disc_rate = reference_rate + discount_margin_bps / 10000.0
    coupon_pmt = face_value * (proj_rate / frequency)
    y_per = disc_rate / frequency

    pv = 0.0
    for k in range(1, n + 1):
        cf = coupon_pmt + (face_value if k == n else 0.0)
        pv += cf * ((1.0 + y_per) ** (-k))

    return {
        "dirty_price": pv,
        "clean_price": pv,
        "projected_coupon_rate": proj_rate,
        "discount_rate": disc_rate,
    }
