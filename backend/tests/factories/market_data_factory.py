"""Deterministic synthetic market-data series factories for unit tests."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import numpy as np


def make_return_series(
    n: int = 60,
    mean: float = 0.0005,
    std: float = 0.012,
    seed: int = 42,
) -> list[float]:
    """Generate a deterministic return series using an isolated NumPy Generator."""
    rng = np.random.default_rng(seed)
    return [float(x) for x in rng.normal(loc=mean, scale=std, size=n)]


def make_price_series(
    start_price: Decimal = Decimal("100.00"),
    returns: list[Decimal] | None = None,
) -> list[tuple[date, Decimal]]:
    """Build a deterministic daily (date, price) series from Decimal returns."""
    rets = returns or [Decimal("0.01"), Decimal("-0.005"), Decimal("0.02"), Decimal("0.00"), Decimal("-0.01")]
    base = date(2026, 1, 2)
    out: list[tuple[date, Decimal]] = [(base, start_price)]
    cur = start_price
    for idx, r in enumerate(rets, start=1):
        cur = (cur * (Decimal("1") + r)).quantize(Decimal("0.0001"))
        out.append((base + timedelta(days=idx), cur))
    return out


def make_utc_timestamps(count: int = 5, step_minutes: int = 1) -> list[datetime]:
    """Return deterministic UTC-aware timestamps."""
    start = datetime(2026, 1, 5, 14, 30, tzinfo=timezone.utc)
    return [start + timedelta(minutes=i * step_minutes) for i in range(count)]
