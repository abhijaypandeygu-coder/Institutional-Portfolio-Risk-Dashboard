"""M09 Yield Curve Construction, Bootstrapping, Discount Factors & Forward Rates."""
import math
from typing import Any, Dict, List, Tuple
import numpy as np
from scipy.interpolate import CubicSpline


def rate_to_discount_factor(
    zero_rate: float, tenor_years: float, compounding: str = "CONTINUOUS"
) -> float:
    """Convert zero rate to discount factor under CONTINUOUS or ANNUAL compounding."""
    if tenor_years <= 0.0:
        return 1.0
    comp = compounding.upper()
    if comp == "CONTINUOUS":
        return math.exp(-zero_rate * tenor_years)
    if comp == "ANNUAL":
        if zero_rate <= -1.0:
            raise ValueError("Annual rate must be > -1.0.")
        return (1.0 + zero_rate) ** (-tenor_years)
    raise ValueError(f"Unsupported compounding convention: {compounding}")


def discount_factor_to_zero_rate(
    df: float, tenor_years: float, compounding: str = "CONTINUOUS"
) -> float:
    """Extract zero rate from discount factor."""
    if df <= 0.0:
        raise ValueError("Discount factor must be strictly positive.")
    if tenor_years <= 0.0:
        return 0.0
    comp = compounding.upper()
    if comp == "CONTINUOUS":
        return -math.log(df) / tenor_years
    if comp == "ANNUAL":
        return df ** (-1.0 / tenor_years) - 1.0
    raise ValueError(f"Unsupported compounding convention: {compounding}")


def forward_rate_from_dfs(df1: float, df2: float, t1: float, t2: float) -> float:
    """Continuously compounded forward rate f(t1, t2) = (ln DF1 - ln DF2) / (t2 - t1)."""
    if t2 <= t1:
        raise ValueError("t2 must be strictly greater than t1.")
    if df1 <= 0.0 or df2 <= 0.0:
        raise ValueError("Discount factors must be strictly positive.")
    return (math.log(df1) - math.log(df2)) / (t2 - t1)


def bootstrap_par_curve(
    par_quotes: List[Tuple[float, float]],
    frequency: int = 1,
) -> List[Dict[str, float]]:
    """
    Bootstrap discount factors and continuously compounded zero rates from par bond/swap quotes
    sorted by maturity in years (uniform period spacing 1/frequency).
    Each quote is (maturity_years, par_rate).
    """
    sorted_q = sorted(par_quotes, key=lambda x: x[0])
    seen_t = set()
    for t, _ in sorted_q:
        if t <= 0:
            raise ValueError("Maturity must be positive.")
        if t in seen_t:
            raise ValueError(f"Duplicate tenor detected: {t}")
        seen_t.add(t)

    dt = 1.0 / frequency
    known_dfs: Dict[float, float] = {}
    results: List[Dict[str, float]] = []

    for t, par_rate in sorted_q:
        # Sum of prior coupon DFs up to t - dt
        prior_sum = 0.0
        n_periods = int(round(t * frequency))
        for k in range(1, n_periods):
            tk = round(k * dt, 6)
            if tk not in known_dfs:
                # Linear interpolate zero rate if intermediate tenor missing
                avail_t = sorted(known_dfs.keys())
                if not avail_t:
                    raise ValueError(f"Missing intermediate tenor {tk} for bootstrapping {t}.")
                avail_r = [discount_factor_to_zero_rate(known_dfs[x], x, "CONTINUOUS") for x in avail_t]
                r_interp = float(np.interp(tk, avail_t, avail_r))
                known_dfs[tk] = math.exp(-r_interp * tk)
            prior_sum += known_dfs[tk]

        coupon = par_rate * dt
        df_t = (1.0 - coupon * prior_sum) / (1.0 + coupon)
        if df_t <= 0.0:
            raise ValueError(f"Bootstrapping produced non-positive DF at tenor {t}.")
        known_dfs[round(t, 6)] = df_t
        zr = discount_factor_to_zero_rate(df_t, t, "CONTINUOUS")
        results.append({"tenor_years": t, "par_rate": par_rate, "discount_factor": df_t, "zero_rate": zr})

    return results


def build_interpolated_curve(
    tenor_points: List[Tuple[float, float]],
    query_tenors: List[float],
    interpolation: str = "LINEAR",
    compounding: str = "CONTINUOUS",
) -> Dict[str, Any]:
    """
    Interpolate zero rates and discount factors from observed (tenor_years, zero_rate) pairs.
    Supports negative interest rates without silent rejection.
    """
    if len(tenor_points) < 2:
        raise ValueError("At least 2 tenor points are required for curve interpolation.")

    sorted_pts = sorted(tenor_points, key=lambda x: x[0])
    tenors = [p[0] for p in sorted_pts]
    if len(set(tenors)) != len(tenors):
        raise ValueError("Duplicate tenors detected in curve inputs.")
    rates = [p[1] for p in sorted_pts]
    dfs = [rate_to_discount_factor(r, t, compounding) for t, r in sorted_pts]

    interp_mode = interpolation.upper()
    out_points: List[Dict[str, float]] = []

    if interp_mode == "CUBIC":
        cs = CubicSpline(tenors, rates, bc_type="natural")
        for qt in query_tenors:
            r_q = float(cs(qt))
            df_q = rate_to_discount_factor(r_q, qt, compounding)
            out_points.append({"tenor_years": qt, "zero_rate": r_q, "discount_factor": df_q})
    elif interp_mode == "LOG_LINEAR_DF":
        log_dfs = [math.log(d) for d in dfs]
        for qt in query_tenors:
            log_df_q = float(np.interp(qt, tenors, log_dfs))
            df_q = math.exp(log_df_q)
            r_q = discount_factor_to_zero_rate(df_q, qt, compounding)
            out_points.append({"tenor_years": qt, "zero_rate": r_q, "discount_factor": df_q})
    elif interp_mode == "LINEAR":
        for qt in query_tenors:
            r_q = float(np.interp(qt, tenors, rates))
            df_q = rate_to_discount_factor(r_q, qt, compounding)
            out_points.append({"tenor_years": qt, "zero_rate": r_q, "discount_factor": df_q})
    else:
        raise ValueError(f"Unsupported interpolation method: {interpolation}")

    # Diagnostics
    has_negative_rates = any(r < 0.0 for r in rates)
    df_monotonic = all(dfs[i] >= dfs[i + 1] for i in range(len(dfs) - 1))

    return {
        "interpolation": interp_mode,
        "compounding": compounding.upper(),
        "points": out_points,
        "diagnostics": {
            "has_negative_rates": has_negative_rates,
            "discount_factors_monotone_decreasing": df_monotonic,
            "input_tenor_count": len(tenors),
        },
    }
