"""Mathematical Engine for BHB, Brinson-Fachler & Carino Multi-Period Attribution."""
import math
from typing import Any, Dict, List, Optional


def compute_single_period_brinson(
    segments: List[Dict[str, Any]],
    methodology: str = "BRINSON_FACHLER",
    reported_portfolio_return: Optional[float] = None,
    reported_benchmark_return: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Single-period Brinson attribution (BHB or Brinson-Fachler).
    Each segment dict has: segment_id, wp, wb, rp, rb.
    """
    meth = methodology.upper()
    if meth not in ("BRINSON_HOOD_BEEBOWER", "BRINSON_FACHLER"):
        raise ValueError(f"Unsupported Brinson methodology: {methodology}")

    total_rp = sum(float(s["wp"]) * float(s["rp"]) for s in segments)
    total_rb = sum(float(s["wb"]) * float(s["rb"]) for s in segments)
    computed_active = total_rp - total_rb

    total_alloc = 0.0
    total_sel = 0.0
    total_inter = 0.0
    segment_results: List[Dict[str, Any]] = []

    for s in segments:
        wp = float(s["wp"])
        wb = float(s["wb"])
        rp = float(s["rp"])
        rb = float(s["rb"])

        if meth == "BRINSON_HOOD_BEEBOWER":
            alloc = (wp - wb) * rb
        else:
            alloc = (wp - wb) * (rb - total_rb)

        sel = wb * (rp - rb)
        inter = (wp - wb) * (rp - rb)
        total_eff = alloc + sel + inter

        total_alloc += alloc
        total_sel += sel
        total_inter += inter
        segment_results.append({
            "segment_id": s["segment_id"],
            "portfolio_weight": wp,
            "benchmark_weight": wb,
            "portfolio_return": rp,
            "benchmark_return": rb,
            "allocation_effect": alloc,
            "selection_effect": sel,
            "interaction_effect": inter,
            "total_effect": total_eff,
        })

    explained_active = total_alloc + total_sel + total_inter
    if reported_portfolio_return is not None and reported_benchmark_return is not None:
        ref_active = reported_portfolio_return - reported_benchmark_return
    else:
        ref_active = computed_active

    residual = ref_active - explained_active

    return {
        "methodology": meth,
        "portfolio_return": total_rp,
        "benchmark_return": total_rb,
        "active_return": ref_active,
        "allocation_effect": total_alloc,
        "selection_effect": total_sel,
        "interaction_effect": total_inter,
        "explained_active_return": explained_active,
        "attribution_residual": residual,
        "segments": segment_results,
    }


def _carino_factor(rp: float, rb: float) -> float:
    if rp <= -1.0 or rb <= -1.0:
        raise ValueError("Period returns must be strictly greater than -100% (-1.0) for Carino linking.")
    diff = rp - rb
    if abs(diff) < 1e-12:
        return 1.0 / (1.0 + rp)
    return (math.log(1.0 + rp) - math.log(1.0 + rb)) / diff


def compute_carino_linked_attribution(
    periods: List[Dict[str, Any]],
    methodology: str = "BRINSON_FACHLER",
) -> Dict[str, Any]:
    """
    Multi-period Carino-linked Brinson attribution.
    Reconciles periodic Allocation, Selection, and Interaction effects to
    cumulative active return (R_{p,cum} - R_{b,cum}).
    """
    if not periods:
        raise ValueError("At least one period is required for multi-period attribution.")

    single_results = [
        compute_single_period_brinson(p["segments"], methodology=methodology)
        for p in periods
    ]

    cum_rp = 1.0
    cum_rb = 1.0
    for r in single_results:
        cum_rp *= 1.0 + r["portfolio_return"]
        cum_rb *= 1.0 + r["benchmark_return"]
    cum_rp -= 1.0
    cum_rb -= 1.0
    cum_active = cum_rp - cum_rb

    K = _carino_factor(cum_rp, cum_rb)

    linked_alloc = 0.0
    linked_sel = 0.0
    linked_inter = 0.0
    segment_totals: Dict[str, Dict[str, float]] = {}

    for p_input, r in zip(periods, single_results):
        k_t = _carino_factor(r["portfolio_return"], r["benchmark_return"])
        scale = k_t / K if abs(K) > 1e-12 else 1.0

        linked_alloc += r["allocation_effect"] * scale
        linked_sel += r["selection_effect"] * scale
        linked_inter += r["interaction_effect"] * scale

        for seg in r["segments"]:
            sid = seg["segment_id"]
            if sid not in segment_totals:
                segment_totals[sid] = {
                    "allocation_effect": 0.0,
                    "selection_effect": 0.0,
                    "interaction_effect": 0.0,
                    "total_effect": 0.0,
                }
            segment_totals[sid]["allocation_effect"] += seg["allocation_effect"] * scale
            segment_totals[sid]["selection_effect"] += seg["selection_effect"] * scale
            segment_totals[sid]["interaction_effect"] += seg["interaction_effect"] * scale
            segment_totals[sid]["total_effect"] += seg["total_effect"] * scale

    explained = linked_alloc + linked_sel + linked_inter
    residual = cum_active - explained

    return {
        "methodology": methodology.upper(),
        "linking_methodology": "CARINO",
        "period_count": len(periods),
        "cumulative_portfolio_return": cum_rp,
        "cumulative_benchmark_return": cum_rb,
        "cumulative_active_return": cum_active,
        "linked_allocation_effect": linked_alloc,
        "linked_selection_effect": linked_sel,
        "linked_interaction_effect": linked_inter,
        "reconciliation_residual": residual,
        "segment_contributions": [
            {"segment_id": sid, **vals} for sid, vals in sorted(segment_totals.items())
        ],
    }
