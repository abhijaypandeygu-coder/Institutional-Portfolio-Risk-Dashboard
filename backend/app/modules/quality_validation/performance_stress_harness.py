"""M29.06 Performance, Concurrency, Stress, Spike, Soak & Telemetry Harness."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from decimal import Decimal
import gc
import math
import os
import platform
import threading
import time
import tracemalloc
from typing import Any, Awaitable, Callable, Dict, List, Mapping, Optional, Sequence
import numpy as np
import psutil
from pydantic import BaseModel, Field

from backend.app.core.config import settings

_FORBIDDEN_STRESS_ENVIRONMENTS = {"production", "prod"}


class WorkloadProfileSpec(BaseModel):
    name: str
    concurrency: int
    total_requests: int
    max_duration_seconds: float


WORKLOAD_PROFILES: Dict[str, WorkloadProfileSpec] = {
    "LIGHT": WorkloadProfileSpec(name="LIGHT", concurrency=2, total_requests=10, max_duration_seconds=15.0),
    "NORMAL": WorkloadProfileSpec(name="NORMAL", concurrency=5, total_requests=25, max_duration_seconds=25.0),
    "HEAVY": WorkloadProfileSpec(name="HEAVY", concurrency=10, total_requests=50, max_duration_seconds=35.0),
    "PEAK": WorkloadProfileSpec(name="PEAK", concurrency=16, total_requests=64, max_duration_seconds=45.0),
    "BURST": WorkloadProfileSpec(name="BURST", concurrency=24, total_requests=48, max_duration_seconds=30.0),
}

DATASET_TIERS: Dict[str, Dict[str, int]] = {
    "SMALL": {"securities": 10, "observations": 60, "scenarios": 5},
    "MEDIUM": {"securities": 50, "observations": 252, "scenarios": 15},
    "LARGE": {"securities": 250, "observations": 504, "scenarios": 40},
    "EXTREME": {"securities": 1000, "observations": 756, "scenarios": 100},
}


class LatencyPercentiles(BaseModel):
    min_ms: float
    mean_ms: float
    p50_ms: float
    p90_ms: float
    p95_ms: float
    p99_ms: float
    max_ms: float


class ResourceTelemetry(BaseModel):
    rss_before_mb: float
    rss_after_mb: float
    rss_delta_mb: float
    tracemalloc_peak_kb: float
    cpu_time_delta_sec: float
    threads_before: int
    threads_after: int


class PerformanceTestReport(BaseModel):
    test_id: str
    category: str
    executed_at_utc: str
    environment: str
    hardware_summary: str
    workload_profile: str
    dataset_tier: str
    total_operations: int
    successful_operations: int
    failed_operations: int
    timeout_operations: int
    error_rate: float
    duration_sec: float
    ops_per_sec: float
    successful_ops_per_sec: float
    latency: LatencyPercentiles
    resources: ResourceTelemetry
    status_distribution: Dict[str, int] = Field(default_factory=dict)
    financial_validation_passed: bool = True
    finding_status: str = "PASSED"
    notes: List[str] = Field(default_factory=list)


def enforce_stress_test_safety(
    *,
    concurrency: int,
    total_operations: int,
    duration_seconds: float = 10.0,
    max_concurrency_ceiling: int = 64,
    max_operations_ceiling: int = 2500,
    max_duration_ceiling: float = 120.0,
) -> None:
    """Guard against accidental stress/load execution in production or unbounded workloads."""
    env = (os.getenv("ENVIRONMENT") or settings.ENVIRONMENT or "development").strip().lower()
    if env in _FORBIDDEN_STRESS_ENVIRONMENTS:
        raise RuntimeError(
            f"Refusing to run M29.06 load/stress workload in '{env}' environment."
        )
    if concurrency < 1 or concurrency > max_concurrency_ceiling:
        raise ValueError(f"Concurrency {concurrency} exceeds safety ceiling {max_concurrency_ceiling}")
    if total_operations < 1 or total_operations > max_operations_ceiling:
        raise ValueError(f"Total operations {total_operations} exceeds safety ceiling {max_operations_ceiling}")
    if duration_seconds <= 0 or duration_seconds > max_duration_ceiling:
        raise ValueError(f"Duration {duration_seconds}s exceeds safety ceiling {max_duration_ceiling}s")


def compute_percentiles(samples_ms: Sequence[float]) -> LatencyPercentiles:
    """Calculate min, mean, p50, p90, p95, p99, and max latency in milliseconds."""
    if not samples_ms:
        return LatencyPercentiles(
            min_ms=0.0, mean_ms=0.0, p50_ms=0.0, p90_ms=0.0, p95_ms=0.0, p99_ms=0.0, max_ms=0.0
        )
    arr = np.sort(np.asarray(samples_ms, dtype=float))
    return LatencyPercentiles(
        min_ms=round(float(arr[0]), 4),
        mean_ms=round(float(np.mean(arr)), 4),
        p50_ms=round(float(np.percentile(arr, 50)), 4),
        p90_ms=round(float(np.percentile(arr, 90)), 4),
        p95_ms=round(float(np.percentile(arr, 95)), 4),
        p99_ms=round(float(np.percentile(arr, 99)), 4),
        max_ms=round(float(arr[-1]), 4),
    )


def generate_synthetic_portfolio_dataset(tier: str = "MEDIUM", seed: int = 2026) -> Dict[str, Any]:
    """Generate deterministic multi-security positions + return matrix with exact known Decimal totals."""
    cfg = DATASET_TIERS[tier.upper()]
    n_sec = cfg["securities"]
    n_obs = cfg["observations"]
    rng = np.random.default_rng(seed)

    positions: List[Dict[str, Any]] = []
    expected_long = Decimal("0")
    expected_short = Decimal("0")

    for i in range(n_sec):
        is_short = (i % 4 == 3)
        qty = Decimal(str((-1 if is_short else 1) * (10 + (i % 50) * 5)))
        price = Decimal(str(50 + (i % 200))).quantize(Decimal("0.01"))
        mv = qty * price
        if mv >= Decimal("0"):
            expected_long += mv
        else:
            expected_short += abs(mv)
        positions.append(
            {
                "instrument_id": f"SYN_INST_{i:04d}",
                "symbol": f"SYN{i:04d}",
                "quantity": float(qty),
                "signed_quantity": qty,
                "price": float(price),
                "market_value": mv,
                "currency": "USD",
            }
        )

    returns_matrix = rng.normal(loc=0.0003, scale=0.014, size=(n_obs, n_sec))
    portfolio_returns = np.mean(returns_matrix, axis=1)

    return {
        "tier": tier.upper(),
        "num_securities": n_sec,
        "num_observations": n_obs,
        "num_scenarios": cfg["scenarios"],
        "positions": positions,
        "returns_matrix": returns_matrix,
        "portfolio_returns": portfolio_returns,
        "expected_long_exposure": expected_long,
        "expected_short_exposure": expected_short,
        "expected_gross_exposure": expected_long + expected_short,
        "expected_net_exposure": expected_long - expected_short,
    }


async def run_async_workload(
    *,
    test_id: str,
    category: str,
    operation: Callable[[int], Awaitable[str]],
    concurrency: int,
    total_operations: int,
    workload_profile: str = "CUSTOM",
    dataset_tier: str = "SMALL",
    per_op_timeout_sec: float = 15.0,
) -> PerformanceTestReport:
    """Execute bounded concurrent async operations with percentile and resource telemetry."""
    enforce_stress_test_safety(concurrency=concurrency, total_operations=total_operations)
    gc.collect()

    proc = psutil.Process(os.getpid())
    rss_before = proc.memory_info().rss / (1024 * 1024)
    cpu_times_before = proc.cpu_times()
    threads_before = threading.active_count()

    was_tracing = tracemalloc.is_tracing()
    if not was_tracing:
        tracemalloc.start()
    else:
        tracemalloc.reset_peak()

    sem = asyncio.Semaphore(concurrency)
    latencies_ms: List[float] = []
    status_dist: Dict[str, int] = {}
    succeeded = 0
    failed = 0
    timed_out = 0

    async def _worker(idx: int) -> None:
        nonlocal succeeded, failed, timed_out
        async with sem:
            t0 = time.perf_counter()
            try:
                status_tag = await asyncio.wait_for(operation(idx), timeout=per_op_timeout_sec)
                elapsed = (time.perf_counter() - t0) * 1000.0
                latencies_ms.append(elapsed)
                status_dist[status_tag] = status_dist.get(status_tag, 0) + 1
                if status_tag.startswith(("2", "OK")):
                    succeeded += 1
                else:
                    failed += 1
            except asyncio.TimeoutError:
                elapsed = (time.perf_counter() - t0) * 1000.0
                latencies_ms.append(elapsed)
                timed_out += 1
                failed += 1
                status_dist["TIMEOUT"] = status_dist.get("TIMEOUT", 0) + 1
            except Exception as exc:
                elapsed = (time.perf_counter() - t0) * 1000.0
                latencies_ms.append(elapsed)
                failed += 1
                tag = f"EXC:{type(exc).__name__}"
                status_dist[tag] = status_dist.get(tag, 0) + 1

    start_wall = time.perf_counter()
    await asyncio.gather(*(_worker(i) for i in range(total_operations)))
    duration_sec = max(time.perf_counter() - start_wall, 1e-6)

    _, peak_bytes = tracemalloc.get_traced_memory()
    if not was_tracing:
        tracemalloc.stop()

    rss_after = proc.memory_info().rss / (1024 * 1024)
    cpu_times_after = proc.cpu_times()
    cpu_delta = (cpu_times_after.user - cpu_times_before.user) + (
        cpu_times_after.system - cpu_times_before.system
    )
    threads_after = threading.active_count()

    error_rate = failed / total_operations if total_operations else 0.0
    hw = f"{platform.system()} {platform.release()} | Python {platform.python_version()} | CPUs={os.cpu_count()}"

    return PerformanceTestReport(
        test_id=test_id,
        category=category,
        executed_at_utc=datetime.now(timezone.utc).isoformat(),
        environment=settings.ENVIRONMENT,
        hardware_summary=hw,
        workload_profile=workload_profile,
        dataset_tier=dataset_tier,
        total_operations=total_operations,
        successful_operations=succeeded,
        failed_operations=failed,
        timeout_operations=timed_out,
        error_rate=round(error_rate, 4),
        duration_sec=round(duration_sec, 4),
        ops_per_sec=round(total_operations / duration_sec, 2),
        successful_ops_per_sec=round(succeeded / duration_sec, 2),
        latency=compute_percentiles(latencies_ms),
        resources=ResourceTelemetry(
            rss_before_mb=round(rss_before, 2),
            rss_after_mb=round(rss_after, 2),
            rss_delta_mb=round(rss_after - rss_before, 2),
            tracemalloc_peak_kb=round(peak_bytes / 1024.0, 2),
            cpu_time_delta_sec=round(max(0.0, cpu_delta), 4),
            threads_before=threads_before,
            threads_after=threads_after,
        ),
        status_distribution=status_dist,
        finding_status="PASSED" if failed == 0 else "WARNING",
    )


def compare_against_performance_baseline(
    report: PerformanceTestReport,
    baseline: Mapping[str, Any],
) -> Dict[str, Any]:
    """Compare measured P95 latency, memory growth, and error rate against versioned ceilings."""
    max_p95_ms = float(baseline["max_p95_ms"])
    max_error_rate = float(baseline.get("max_error_rate", 0.0))
    max_rss_delta_mb = float(baseline.get("max_rss_delta_mb", 128.0))

    p95_ok = report.latency.p95_ms <= max_p95_ms
    err_ok = report.error_rate <= max_error_rate
    mem_ok = report.resources.rss_delta_mb <= max_rss_delta_mb
    fin_ok = report.financial_validation_passed

    return {
        "test_id": report.test_id,
        "baseline_version": baseline.get("version", "1.0.0"),
        "passed": bool(p95_ok and err_ok and mem_ok and fin_ok),
        "p95_ms": report.latency.p95_ms,
        "max_p95_ms": max_p95_ms,
        "error_rate": report.error_rate,
        "max_error_rate": max_error_rate,
        "rss_delta_mb": report.resources.rss_delta_mb,
        "max_rss_delta_mb": max_rss_delta_mb,
        "financial_validation_passed": fin_ok,
    }
