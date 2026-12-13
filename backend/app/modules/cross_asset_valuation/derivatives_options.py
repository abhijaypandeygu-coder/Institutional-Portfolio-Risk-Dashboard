"""M09 Derivative, Swap, Option Pricing (BSM, Black-76, Binomial CRR) & Implied Volatility Engine."""
import math
from typing import Any, Dict, List
from scipy.optimize import brentq
from scipy.stats import norm


def price_equity_forward(
    spot: float,
    risk_free_rate: float,
    dividend_yield: float,
    time_to_maturity_years: float,
) -> float:
    """Idealized equity/index forward price: F_{0,T} = S_0 * exp((r - q) * T)."""
    return spot * math.exp((risk_free_rate - dividend_yield) * time_to_maturity_years)


def value_outstanding_forward(
    spot: float,
    contractual_forward_price: float,
    risk_free_rate: float,
    dividend_yield: float,
    time_to_maturity_years: float,
    quantity: float = 1.0,
    is_long: bool = True,
) -> Dict[str, float]:
    """
    Mark-to-market value of an existing forward contract (distinct from forward price).
    Long MTM = quantity * (S_0 * exp(-qT) - K * exp(-rT)).
    """
    fair_fwd = price_equity_forward(spot, risk_free_rate, dividend_yield, time_to_maturity_years)
    sign = 1.0 if is_long else -1.0
    mtm = sign * quantity * (
        spot * math.exp(-dividend_yield * time_to_maturity_years)
        - contractual_forward_price * math.exp(-risk_free_rate * time_to_maturity_years)
    )
    return {
        "fair_forward_price": fair_fwd,
        "contractual_forward_price": contractual_forward_price,
        "mtm_value": mtm,
    }


def value_futures_variation(
    current_settlement_price: float,
    previous_settlement_price: float,
    contracts: float,
    contract_multiplier: float,
) -> Dict[str, float]:
    """Futures daily mark-to-market variation margin (distinct from gross notional)."""
    notional = contracts * current_settlement_price * contract_multiplier
    variation_margin = contracts * (current_settlement_price - previous_settlement_price) * contract_multiplier
    return {
        "settlement_price": current_settlement_price,
        "gross_notional_exposure": notional,
        "variation_margin_pnl": variation_margin,
    }


def price_interest_rate_swap(
    notional: float,
    fixed_rate: float,
    floating_forward_rates: List[float],
    discount_factors: List[float],
    year_fractions: List[float],
    pay_fixed: bool = True,
) -> Dict[str, float]:
    """
    Single-currency Interest-Rate Swap valuation using distinct projection (forward_rates)
    and discount (discount_factors) curves: PV_swap = PV_receive - PV_pay.
    """
    n = len(discount_factors)
    if n == 0 or len(floating_forward_rates) != n or len(year_fractions) != n:
        raise ValueError("floating_forward_rates, discount_factors, and year_fractions must have equal non-zero length.")

    pv_fixed = sum(
        notional * fixed_rate * year_fractions[i] * discount_factors[i]
        for i in range(n)
    )
    pv_floating = sum(
        notional * floating_forward_rates[i] * year_fractions[i] * discount_factors[i]
        for i in range(n)
    )

    if pay_fixed:
        pv_receive, pv_pay = pv_floating, pv_fixed
    else:
        pv_receive, pv_pay = pv_fixed, pv_floating

    return {
        "pv_fixed_leg": pv_fixed,
        "pv_floating_leg": pv_floating,
        "pv_receive": pv_receive,
        "pv_pay": pv_pay,
        "swap_pv": pv_receive - pv_pay,
    }


def price_option_bsm(
    spot: float,
    strike: float,
    time_to_expiry_years: float,
    risk_free_rate: float,
    volatility: float,
    option_type: str,
    dividend_yield: float = 0.0,
) -> Dict[str, Any]:
    """Black-Scholes-Merton European option pricing."""
    opt = option_type.upper()
    if opt not in ("CALL", "PUT"):
        raise ValueError(f"Unsupported option_type: {option_type}")
    if time_to_expiry_years <= 1e-9:
        intrinsic = max(0.0, spot - strike) if opt == "CALL" else max(0.0, strike - spot)
        return {"model": "BLACK_SCHOLES_MERTON", "price": intrinsic, "intrinsic_value": intrinsic, "time_value": 0.0}

    sqrt_t = math.sqrt(time_to_expiry_years)
    d1 = (math.log(spot / strike) + (risk_free_rate - dividend_yield + 0.5 * volatility ** 2) * time_to_expiry_years) / (volatility * sqrt_t)
    d2 = d1 - volatility * sqrt_t
    disc_q = math.exp(-dividend_yield * time_to_expiry_years)
    disc_r = math.exp(-risk_free_rate * time_to_expiry_years)

    if opt == "CALL":
        price = spot * disc_q * float(norm.cdf(d1)) - strike * disc_r * float(norm.cdf(d2))
        intrinsic = max(0.0, spot - strike)
    else:
        price = strike * disc_r * float(norm.cdf(-d2)) - spot * disc_q * float(norm.cdf(-d1))
        intrinsic = max(0.0, strike - spot)

    return {
        "model": "BLACK_SCHOLES_MERTON",
        "price": price,
        "intrinsic_value": intrinsic,
        "time_value": max(0.0, price - intrinsic),
    }


def price_option_black76(
    forward_price: float,
    strike: float,
    time_to_expiry_years: float,
    risk_free_rate: float,
    volatility: float,
    option_type: str,
) -> Dict[str, Any]:
    """Black-76 pricing for options on futures and forwards."""
    opt = option_type.upper()
    if opt not in ("CALL", "PUT"):
        raise ValueError(f"Unsupported option_type: {option_type}")
    disc_r = math.exp(-risk_free_rate * time_to_expiry_years)
    if time_to_expiry_years <= 1e-9:
        intrinsic = disc_r * (max(0.0, forward_price - strike) if opt == "CALL" else max(0.0, strike - forward_price))
        return {"model": "BLACK_76", "price": intrinsic, "intrinsic_value": intrinsic, "time_value": 0.0}

    sqrt_t = math.sqrt(time_to_expiry_years)
    d1 = (math.log(forward_price / strike) + 0.5 * (volatility ** 2) * time_to_expiry_years) / (volatility * sqrt_t)
    d2 = d1 - volatility * sqrt_t

    if opt == "CALL":
        price = disc_r * (forward_price * float(norm.cdf(d1)) - strike * float(norm.cdf(d2)))
        intrinsic = max(0.0, (forward_price - strike) * disc_r)
    else:
        price = disc_r * (strike * float(norm.cdf(-d2)) - forward_price * float(norm.cdf(-d1)))
        intrinsic = max(0.0, (strike - forward_price) * disc_r)

    return {
        "model": "BLACK_76",
        "price": price,
        "intrinsic_value": intrinsic,
        "time_value": max(0.0, price - intrinsic),
    }


def price_option_binomial_crr(
    spot: float,
    strike: float,
    time_to_expiry_years: float,
    risk_free_rate: float,
    volatility: float,
    option_type: str,
    exercise_style: str = "AMERICAN",
    dividend_yield: float = 0.0,
    steps: int = 100,
) -> Dict[str, Any]:
    """Cox-Ross-Rubinstein Binomial Tree supporting American and European exercise."""
    opt = option_type.upper()
    style = exercise_style.upper()
    if opt not in ("CALL", "PUT"):
        raise ValueError(f"Unsupported option_type: {option_type}")
    if style not in ("AMERICAN", "EUROPEAN"):
        raise ValueError(f"Unsupported exercise_style: {exercise_style}")

    if time_to_expiry_years <= 1e-9:
        intrinsic = max(0.0, spot - strike) if opt == "CALL" else max(0.0, strike - spot)
        return {"model": f"BINOMIAL_CRR_{style}", "price": intrinsic, "steps": steps}

    dt = time_to_expiry_years / steps
    u = math.exp(volatility * math.sqrt(dt))
    d = 1.0 / u
    disc = math.exp(-risk_free_rate * dt)
    p = (math.exp((risk_free_rate - dividend_yield) * dt) - d) / (u - d)
    if not (0.0 <= p <= 1.0):
        raise ValueError("Binomial tree risk-neutral probability out of [0, 1] bounds.")

    # Terminal payoffs
    values = [0.0] * (steps + 1)
    for i in range(steps + 1):
        s_t = spot * (u ** (steps - i)) * (d ** i)
        values[i] = max(0.0, s_t - strike) if opt == "CALL" else max(0.0, strike - s_t)

    # Backward induction
    for step in range(steps - 1, -1, -1):
        for i in range(step + 1):
            cont = disc * (p * values[i] + (1.0 - p) * values[i + 1])
            if style == "AMERICAN":
                s_node = spot * (u ** (step - i)) * (d ** i)
                exer = max(0.0, s_node - strike) if opt == "CALL" else max(0.0, strike - s_node)
                values[i] = max(cont, exer)
            else:
                values[i] = cont

    return {
        "model": f"BINOMIAL_CRR_{style}",
        "price": values[0],
        "steps": steps,
    }


def solve_implied_volatility(
    market_price: float,
    spot: float,
    strike: float,
    time_to_expiry_years: float,
    risk_free_rate: float,
    option_type: str,
    dividend_yield: float = 0.0,
    vol_low: float = 1e-4,
    vol_high: float = 5.0,
    tol: float = 1e-7,
) -> Dict[str, Any]:
    """
    Solve for BSM Implied Volatility using Brent's method.
    Checks no-arbitrage bounds; fails closed with SOLVER_FAILED rather than fabricating IV.
    """
    opt = option_type.upper()
    if time_to_expiry_years <= 1e-9 or spot <= 0 or strike <= 0:
        return {"status": "SOLVER_FAILED", "implied_volatility": None, "reason": "Invalid expiry, spot, or strike."}

    disc_q = math.exp(-dividend_yield * time_to_expiry_years)
    disc_r = math.exp(-risk_free_rate * time_to_expiry_years)
    if opt == "CALL":
        lower_bound = max(0.0, spot * disc_q - strike * disc_r)
        upper_bound = spot * disc_q
    elif opt == "PUT":
        lower_bound = max(0.0, strike * disc_r - spot * disc_q)
        upper_bound = strike * disc_r
    else:
        return {"status": "SOLVER_FAILED", "implied_volatility": None, "reason": f"Unsupported option_type: {opt}"}

    if market_price < lower_bound - 1e-8 or market_price > upper_bound + 1e-8:
        return {
            "status": "SOLVER_FAILED",
            "implied_volatility": None,
            "reason": f"Market price {market_price} violates no-arbitrage bounds [{lower_bound:.6f}, {upper_bound:.6f}].",
        }

    def _obj(vol: float) -> float:
        return price_option_bsm(spot, strike, time_to_expiry_years, risk_free_rate, vol, opt, dividend_yield)["price"] - market_price

    try:
        f_low = _obj(vol_low)
        f_high = _obj(vol_high)
        if f_low * f_high > 0:
            return {
                "status": "SOLVER_FAILED",
                "implied_volatility": None,
                "reason": "Root not bracketed within volatility search bounds.",
            }
        iv = float(brentq(_obj, vol_low, vol_high, xtol=tol, maxiter=100))
        return {"status": "CONVERGED", "implied_volatility": iv}
    except Exception as exc:
        return {"status": "SOLVER_FAILED", "implied_volatility": None, "reason": str(exc)}
