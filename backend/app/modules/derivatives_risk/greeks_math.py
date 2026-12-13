"""Mathematical Engine for M14 Option Greeks, Second-Order Sensitivities & Nonlinear Repricing."""
import math
from typing import Any, Dict
from scipy.stats import norm


def compute_bsm_greeks(
    spot: float,
    strike: float,
    time_to_expiry_years: float,
    risk_free_rate: float,
    implied_vol: float,
    option_type: str,
    dividend_yield: float = 0.0,
    quantity: float = 1.0,
    contract_multiplier: float = 1.0,
) -> Dict[str, Any]:
    """
    Black-Scholes-Merton analytical price, primary Greeks (Delta, Gamma, Vega, Theta, Rho),
    and second-order Greeks (Vanna, Volga, Charm, Speed, Zomma), scaled by quantity * multiplier.
    """
    opt = option_type.upper()
    if opt not in ("CALL", "PUT"):
        raise ValueError(f"Unsupported option_type: {option_type}")
    if spot <= 0 or strike <= 0 or implied_vol <= 0:
        raise ValueError("spot, strike, and implied_vol must be strictly positive.")

    scale = quantity * contract_multiplier
    if time_to_expiry_years <= 1e-9:
        intrinsic = max(0.0, spot - strike) if opt == "CALL" else max(0.0, strike - spot)
        delta_unit = (1.0 if spot > strike else 0.0) if opt == "CALL" else (-1.0 if spot < strike else 0.0)
        return {
            "unit_price": intrinsic,
            "position_value": intrinsic * scale,
            "delta": delta_unit * scale,
            "gamma": 0.0,
            "vega": 0.0,
            "theta_daily": 0.0,
            "rho": 0.0,
            "vanna": 0.0,
            "volga": 0.0,
            "charm": 0.0,
            "speed": 0.0,
            "zomma": 0.0,
            "at_expiry": True,
        }

    t = time_to_expiry_years
    sqrt_t = math.sqrt(t)
    disc_q = math.exp(-dividend_yield * t)
    disc_r = math.exp(-risk_free_rate * t)

    d1 = (math.log(spot / strike) + (risk_free_rate - dividend_yield + 0.5 * implied_vol ** 2) * t) / (implied_vol * sqrt_t)
    d2 = d1 - implied_vol * sqrt_t

    pdf_d1 = float(norm.pdf(d1))
    cdf_d1 = float(norm.cdf(d1))
    cdf_d2 = float(norm.cdf(d2))

    if opt == "CALL":
        unit_price = spot * disc_q * cdf_d1 - strike * disc_r * cdf_d2
        delta_u = disc_q * cdf_d1
        theta_annual_u = (
            -(spot * disc_q * pdf_d1 * implied_vol) / (2.0 * sqrt_t)
            - risk_free_rate * strike * disc_r * cdf_d2
            + dividend_yield * spot * disc_q * cdf_d1
        )
        rho_u = strike * t * disc_r * cdf_d2
        charm_u = disc_q * (
            dividend_yield * cdf_d1
            - pdf_d1 * (2.0 * (risk_free_rate - dividend_yield) * t - d2 * implied_vol * sqrt_t) / (2.0 * t * implied_vol * sqrt_t)
        )
    else:
        cdf_neg_d1 = float(norm.cdf(-d1))
        cdf_neg_d2 = float(norm.cdf(-d2))
        unit_price = strike * disc_r * cdf_neg_d2 - spot * disc_q * cdf_neg_d1
        delta_u = disc_q * (cdf_d1 - 1.0)
        theta_annual_u = (
            -(spot * disc_q * pdf_d1 * implied_vol) / (2.0 * sqrt_t)
            + risk_free_rate * strike * disc_r * cdf_neg_d2
            - dividend_yield * spot * disc_q * cdf_neg_d1
        )
        rho_u = -strike * t * disc_r * cdf_neg_d2
        charm_u = disc_q * (
            -dividend_yield * cdf_neg_d1
            - pdf_d1 * (2.0 * (risk_free_rate - dividend_yield) * t - d2 * implied_vol * sqrt_t) / (2.0 * t * implied_vol * sqrt_t)
        )

    gamma_u = (disc_q * pdf_d1) / (spot * implied_vol * sqrt_t)
    vega_u = spot * disc_q * pdf_d1 * sqrt_t  # per 1.0 (100%) vol
    vanna_u = -disc_q * pdf_d1 * (d2 / implied_vol)
    volga_u = vega_u * (d1 * d2 / implied_vol)
    speed_u = -(gamma_u / spot) * (d1 / (implied_vol * sqrt_t) + 1.0)
    zomma_u = gamma_u * ((d1 * d2 - 1.0) / implied_vol)

    return {
        "unit_price": unit_price,
        "position_value": unit_price * scale,
        "delta": delta_u * scale,
        "gamma": gamma_u * scale,
        "vega": (vega_u * 0.01) * scale,  # per 1% vol change
        "theta_daily": (theta_annual_u / 365.0) * scale,
        "rho": (rho_u * 0.01) * scale,  # per 1% rate change
        "vanna": vanna_u * scale,
        "volga": volga_u * scale,
        "charm": charm_u * scale,
        "speed": speed_u * scale,
        "zomma": zomma_u * scale,
        "at_expiry": False,
    }


def evaluate_nonlinear_repricing(
    spot: float,
    strike: float,
    time_to_expiry_years: float,
    risk_free_rate: float,
    implied_vol: float,
    option_type: str,
    spot_shock_pct: float,
    vol_shock_abs: float = 0.0,
    rate_shock_abs: float = 0.0,
    dividend_yield: float = 0.0,
    quantity: float = 1.0,
    contract_multiplier: float = 1.0,
) -> Dict[str, Any]:
    """
    Compare Delta-Normal, Delta-Gamma, Delta-Gamma-Vega approximations against Full Repricing.
    Flags when linear approximation becomes unreliable.
    """
    base = compute_bsm_greeks(
        spot, strike, time_to_expiry_years, risk_free_rate, implied_vol,
        option_type, dividend_yield, quantity, contract_multiplier,
    )
    shocked_spot = max(1e-6, spot * (1.0 + spot_shock_pct))
    shocked_vol = max(1e-6, implied_vol + vol_shock_abs)
    shocked_rate = risk_free_rate + rate_shock_abs

    repriced = compute_bsm_greeks(
        shocked_spot, strike, time_to_expiry_years, shocked_rate, shocked_vol,
        option_type, dividend_yield, quantity, contract_multiplier,
    )

    ds = shocked_spot - spot
    dvol_pct_pts = (shocked_vol - implied_vol) * 100.0
    dr_pct_pts = (shocked_rate - risk_free_rate) * 100.0

    full_pnl = repriced["position_value"] - base["position_value"]
    delta_pnl = base["delta"] * ds
    delta_gamma_pnl = delta_pnl + 0.5 * base["gamma"] * (ds ** 2)
    dgv_pnl = delta_gamma_pnl + base["vega"] * dvol_pct_pts + base["rho"] * dr_pct_pts

    approx_error = abs(full_pnl - delta_pnl)
    rel_error = approx_error / max(1e-6, abs(full_pnl)) if abs(full_pnl) > 1e-6 else 0.0
    linear_unreliable = rel_error > 0.10

    return {
        "base_value": base["position_value"],
        "shocked_value": repriced["position_value"],
        "full_repricing_pnl": full_pnl,
        "delta_normal_pnl": delta_pnl,
        "delta_gamma_pnl": delta_gamma_pnl,
        "delta_gamma_vega_pnl": dgv_pnl,
        "linear_approximation_error": approx_error,
        "linear_approximation_unreliable": linear_unreliable,
        "recommended_method": "FULL_REPRICING" if linear_unreliable else "DELTA_GAMMA",
    }
