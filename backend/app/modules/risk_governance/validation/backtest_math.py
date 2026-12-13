"""Mathematical Engine for M21 VaR Backtesting (Kupiec POF, Christoffersen Independence & Conditional Coverage)."""
import math
from typing import Any, Dict, List, Optional
from scipy.stats import chi2


def compute_var_backtest_statistics(
    predicted_var: List[float],
    realized_losses: List[float],
    confidence_level: float,
    dates: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Evaluate VaR backtesting using positive-loss convention (exception when realized_loss > predicted_var).
    Computes:
    - Exception count, rate, expected exceptions, chronology, max consecutive cluster
    - Kupiec Proportion of Failures (POF) LR_pof & p-value (chi2 df=1)
    - Christoffersen Independence LR_ind & p-value (chi2 df=1)
    - Conditional Coverage LR_cc = LR_pof + LR_ind & p-value (chi2 df=2)
    """
    n = len(predicted_var)
    if n == 0 or len(realized_losses) != n:
        raise ValueError("predicted_var and realized_losses must be non-empty and of equal length.")
    if not (0.0 < confidence_level < 1.0):
        raise ValueError("confidence_level must be strictly between 0 and 1.")

    p = 1.0 - confidence_level  # expected exception probability
    indicators: List[int] = []
    exceptions: List[Dict[str, Any]] = []

    max_cluster = 0
    current_cluster = 0
    for i in range(n):
        is_exc = 1 if realized_losses[i] > predicted_var[i] else 0
        indicators.append(is_exc)
        if is_exc:
            current_cluster += 1
            max_cluster = max(max_cluster, current_cluster)
            exceptions.append({
                "index": i,
                "date": dates[i] if dates and i < len(dates) else None,
                "predicted_var": predicted_var[i],
                "realized_loss": realized_losses[i],
                "excess_loss": realized_losses[i] - predicted_var[i],
            })
        else:
            current_cluster = 0

    x = sum(indicators)
    p_hat = x / n

    # Kupiec POF Likelihood Ratio
    eps = 1e-12
    p_c = min(max(p, eps), 1.0 - eps)
    if x == 0:
        log_l_unconstrained = n * math.log(1.0)
    elif x == n:
        log_l_unconstrained = n * math.log(1.0)
    else:
        log_l_unconstrained = (n - x) * math.log(1.0 - p_hat) + x * math.log(p_hat)

    log_l_null = (n - x) * math.log(1.0 - p_c) + x * math.log(p_c)
    lr_pof = max(0.0, -2.0 * (log_l_null - log_l_unconstrained))
    p_value_pof = float(chi2.sf(lr_pof, df=1))

    # Christoffersen Independence Test (transitions)
    n00 = n01 = n10 = n11 = 0
    for i in range(1, n):
        prev, curr = indicators[i - 1], indicators[i]
        if prev == 0 and curr == 0:
            n00 += 1
        elif prev == 0 and curr == 1:
            n01 += 1
        elif prev == 1 and curr == 0:
            n10 += 1
        else:
            n11 += 1

    total_trans = n00 + n01 + n10 + n11
    if total_trans > 0 and (n01 + n11) > 0 and (n00 + n10) > 0:
        pi = (n01 + n11) / total_trans
        pi0 = n01 / (n00 + n01) if (n00 + n01) > 0 else 0.0
        pi1 = n11 / (n10 + n11) if (n10 + n11) > 0 else 0.0

        def _term(count: int, prob: float) -> float:
            if count == 0:
                return 0.0
            return count * math.log(min(max(prob, eps), 1.0 - eps))

        ll_ind_null = _term(n00 + n10, 1.0 - pi) + _term(n01 + n11, pi)
        ll_ind_alt = _term(n00, 1.0 - pi0) + _term(n01, pi0) + _term(n10, 1.0 - pi1) + _term(n11, pi1)
        lr_ind = max(0.0, -2.0 * (ll_ind_null - ll_ind_alt))
    else:
        lr_ind = 0.0

    p_value_ind = float(chi2.sf(lr_ind, df=1))
    lr_cc = lr_pof + lr_ind
    p_value_cc = float(chi2.sf(lr_cc, df=2))

    return {
        "observation_count": n,
        "confidence_level": confidence_level,
        "expected_exception_rate": p,
        "expected_exceptions": n * p,
        "exception_count": x,
        "observed_exception_rate": p_hat,
        "max_consecutive_exceptions": max_cluster,
        "kupiec_lr_pof": lr_pof,
        "kupiec_p_value": p_value_pof,
        "christoffersen_lr_ind": lr_ind,
        "christoffersen_p_value": p_value_ind,
        "conditional_coverage_lr_cc": lr_cc,
        "conditional_coverage_p_value": p_value_cc,
        "transitions": {"n00": n00, "n01": n01, "n10": n10, "n11": n11},
        "exceptions": exceptions,
    }
