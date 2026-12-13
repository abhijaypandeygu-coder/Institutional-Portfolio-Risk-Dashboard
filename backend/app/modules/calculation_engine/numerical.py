"""M20.05 Vectorized Numerical Computation, Chunked Processing & Benchmarking."""
import time
import tracemalloc
from typing import Any, Callable, Dict, List, Tuple
import numpy as np


def chunked_portfolio_returns(
    weights: np.ndarray,
    asset_returns: np.ndarray,
    chunk_size: int = 10000,
) -> np.ndarray:
    """
    Memory-bounded vectorized portfolio return calculation: R_p = R @ w,
    processed in row chunks to prevent memory exhaustion on large simulations.
    """
    if asset_returns.ndim != 2 or weights.ndim != 1:
        raise ValueError("Expected 2D asset_returns and 1D weights.")
    if asset_returns.shape[1] != weights.shape[0]:
        raise ValueError("Dimension mismatch between asset_returns columns and weights.")

    n_rows = asset_returns.shape[0]
    out = np.empty(n_rows, dtype=float)
    for start in range(0, n_rows, chunk_size):
        end = min(start + chunk_size, n_rows)
        out[start:end] = asset_returns[start:end] @ weights
    return out


def benchmark_workload(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Dict[str, Any]:
    """Measure execution duration (ms) and peak Python memory allocation (KB)."""
    tracemalloc.start()
    t0 = time.perf_counter()
    result = fn(*args, **kwargs)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {
        "result": result,
        "duration_ms": round(elapsed_ms, 3),
        "peak_memory_kb": round(peak_bytes / 1024.0, 2),
    }
