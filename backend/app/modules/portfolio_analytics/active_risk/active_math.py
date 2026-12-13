"""Mathematical Engine for Active Exposure, Ex-Post & Ex-Ante Tracking Error."""
import math
from typing import Any, Dict, List, Optional
import numpy as np


def compute_active_and_relative_exposures(
    portfolio_weights: Dict[str, float],
    benchmark_weights: Dict[str, float],
) -> Dict[str, Any]:
    """
    Compute Active Weight (w_p - w_b), Relative Ratio (w_p / w_b when w_b != 0),
    and Active Share = 0.5 * sum(|w_p - w_b|).
    """
    keys = sorted(set(portfolio_weights.keys()) | set(benchmark_weights.keys()))
    items: List[Dict[str, Any]] = []
    abs_diff_sum = 0.0
    net_active_sum = 0.0

    for k in keys:
        wp = float(portfolio_weights.get(k, 0.0))
        wb = float(benchmark_weights.get(k, 0.0))
        aw = wp - wb
        rel_ratio: Optional[float] = (wp / wb) if abs(wb) > 1e-12 else None
        abs_diff_sum += abs(aw)
        net_active_sum += aw
        items.append({
            "key": k,
            "portfolio_weight": wp,
            "benchmark_weight": wb,
            "active_weight": aw,
            "relative_ratio": rel_ratio,
            "positioning": "OVERWEIGHT" if aw > 1e-9 else ("UNDERWEIGHT" if aw < -1e-9 else "NEUTRAL"),
        })

    return {
        "items": items,
        "active_share": 0.5 * abs_diff_sum,
        "net_active_weight": net_active_sum,
    }


def compute_ex_post_tracking_error(
    portfolio_returns: List[float],
    benchmark_returns: List[float],
    periods_per_year: int = 252,
    ddof: int = 1,
) -> Dict[str, Any]:
    """
    Ex-post Tracking Error = std(R_p - R_b, ddof) * sqrt(periods_per_year).
    """
    n = len(portfolio_returns)
    if n < 2 or len(benchmark_returns) != n:
        raise ValueError("portfolio_returns and benchmark_returns must have equal length >= 2.")
    if periods_per_year <= 0:
        raise ValueError("periods_per_year must be positive.")

    active = np.array(portfolio_returns, dtype=float) - np.array(benchmark_returns, dtype=float)
    mean_active = float(np.mean(active))
    std_active = float(np.std(active, ddof=ddof))
    te_ann = std_active * math.sqrt(periods_per_year)
    ann_active_ret = mean_active * periods_per_year
    info_ratio = (ann_active_ret / te_ann) if te_ann > 1e-12 else None

    return {
        "methodology": "EX_POST_HISTORICAL",
        "observation_count": n,
        "periods_per_year": periods_per_year,
        "ddof": ddof,
        "period_tracking_error": std_active,
        "annualized_tracking_error": te_ann,
        "annualized_active_return": ann_active_ret,
        "information_ratio": info_ratio,
    }


def compute_ex_ante_tracking_error(
    active_weights: List[float],
    covariance_matrix: List[List[float]],
    asset_ids: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Ex-ante Tracking Error: TE^2 = w_a^T Sigma w_a.
    Decomposes active variance and Euler active volatility contributions.
    """
    wa = np.array(active_weights, dtype=float)
    sigma = np.array(covariance_matrix, dtype=float)
    k = len(wa)
    if k == 0 or sigma.shape != (k, k):
        raise ValueError("covariance_matrix must be square and match active_weights length.")
    if not np.allclose(sigma, sigma.T, atol=1e-10):
        raise ValueError("covariance_matrix is not symmetric.")

    sigma_wa = sigma @ wa
    te_var = float(wa.T @ sigma_wa)
    if te_var < -1e-12:
        raise ValueError("covariance_matrix produced negative active variance (not PSD).")
    te_var = max(0.0, te_var)
    te_vol = math.sqrt(te_var)

    var_contribs = wa * sigma_wa
    vol_contribs = (var_contribs / te_vol) if te_vol > 1e-12 else np.zeros(k)

    labels = asset_ids if asset_ids and len(asset_ids) == k else [f"ASSET_{i}" for i in range(k)]
    decomposition = [
        {
            "id": labels[i],
            "active_weight": float(wa[i]),
            "variance_contribution": float(var_contribs[i]),
            "volatility_contribution": float(vol_contribs[i]),
            "pct_of_active_variance": float(var_contribs[i] / te_var * 100.0) if te_var > 1e-12 else 0.0,
        }
        for i in range(k)
    ]

    return {
        "methodology": "EX_ANTE_COVARIANCE",
        "ex_ante_active_variance": te_var,
        "ex_ante_tracking_error": te_vol,
        "decomposition": decomposition,
    }
