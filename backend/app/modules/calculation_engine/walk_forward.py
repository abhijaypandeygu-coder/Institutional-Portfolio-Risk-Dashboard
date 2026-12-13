"""M20.10 Walk-Forward Validation & Backtesting Orchestration (Research Isolated)."""
import math
from typing import Any, Dict, List
import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.calculation_engine.models import BacktestRunRecord
from backend.app.modules.calculation_engine.schemas import WalkForwardBacktestRequest


def generate_walk_forward_windows(
    total_obs: int,
    train_window_size: int,
    test_window_size: int,
    window_mode: str = "ROLLING",
    embargo_periods: int = 0,
) -> List[Dict[str, int]]:
    """
    Generate strictly chronological (train_start, train_end, test_start, test_end) windows
    with optional embargo_periods gap to prevent look-ahead leakage.
    """
    mode = window_mode.upper()
    if mode not in ("ROLLING", "EXPANDING"):
        raise ValueError(f"Unsupported window_mode: {window_mode}")
    if total_obs < train_window_size + embargo_periods + test_window_size:
        raise ValueError("Insufficient observations for even one walk-forward window.")

    windows: List[Dict[str, int]] = []
    train_end = train_window_size

    while train_end + embargo_periods + test_window_size <= total_obs:
        train_start = 0 if mode == "EXPANDING" else (train_end - train_window_size)
        test_start = train_end + embargo_periods
        test_end = test_start + test_window_size
        windows.append({
            "window_index": len(windows),
            "train_start": train_start,
            "train_end": train_end,
            "test_start": test_start,
            "test_end": test_end,
        })
        train_end += test_window_size

    return windows


async def execute_walk_forward_backtest(
    db: AsyncSession, req: WalkForwardBacktestRequest
) -> BacktestRunRecord:
    """
    Execute rolling or expanding walk-forward evaluation in a strictly isolated research context.
    Uses out-of-sample mean forecast from each training window as baseline estimator.
    """
    obs = np.asarray(req.observations, dtype=float)
    windows = generate_walk_forward_windows(
        total_obs=len(obs),
        train_window_size=req.train_window_size,
        test_window_size=req.test_window_size,
        window_mode=req.window_mode,
        embargo_periods=req.embargo_periods,
    )

    window_summaries: List[Dict[str, Any]] = []
    all_errors: List[float] = []

    for w in windows:
        train_slice = obs[w["train_start"]:w["train_end"]]
        test_slice = obs[w["test_start"]:w["test_end"]]
        forecast = float(np.mean(train_slice))
        errors = test_slice - forecast
        mae = float(np.mean(np.abs(errors)))
        mse = float(np.mean(errors ** 2))
        all_errors.extend(errors.tolist())

        window_summaries.append({
            **w,
            "train_count": len(train_slice),
            "test_count": len(test_slice),
            "in_sample_estimate": forecast,
            "oos_mae": mae,
            "oos_rmse": math.sqrt(mse),
        })

    err_arr = np.asarray(all_errors, dtype=float)
    overall_metrics = {
        "window_count": len(windows),
        "total_oos_observations": len(err_arr),
        "oos_mae": float(np.mean(np.abs(err_arr))),
        "oos_mse": float(np.mean(err_arr ** 2)),
        "oos_rmse": math.sqrt(float(np.mean(err_arr ** 2))),
        "forecast_bias": float(np.mean(err_arr)),
    }

    rec = BacktestRunRecord(
        model_code=req.model_code.upper(),
        model_version=req.model_version,
        window_mode=req.window_mode.upper(),
        start_date=req.start_date,
        end_date=req.end_date,
        train_window_size=req.train_window_size,
        test_window_size=req.test_window_size,
        embargo_periods=req.embargo_periods,
        is_research_isolated=True,
        windows_summary=window_summaries,
        evaluation_metrics=overall_metrics,
    )
    db.add(rec)
    await db.flush()
    await db.refresh(rec)
    return rec
