"""Reusable financial precision and statistical assertion helpers."""
from decimal import Decimal
import math
from typing import Iterable


def assert_decimal_equal(actual: Decimal, expected: Decimal, quant: Decimal | None = None) -> None:
    """Assert exact Decimal equality, optionally quantized to a specified precision."""
    assert isinstance(actual, Decimal), f"Expected Decimal, got {type(actual).__name__}"
    assert isinstance(expected, Decimal), f"Expected Decimal, got {type(expected).__name__}"
    if quant is not None:
        assert actual.quantize(quant) == expected.quantize(quant), (
            f"Decimal mismatch at {quant}: {actual} != {expected}"
        )
    else:
        assert actual == expected, f"Decimal mismatch: {actual} != {expected}"


def assert_close(
    actual: float,
    expected: float,
    *,
    abs_tol: float = 1e-9,
    rel_tol: float = 1e-6,
) -> None:
    """Assert floating-point closeness with explicit tolerances and NaN/Inf rejection."""
    assert math.isfinite(actual), f"Expected finite actual value, got {actual}"
    assert math.isfinite(expected), f"Expected finite expected value, got {expected}"
    assert math.isclose(actual, expected, rel_tol=rel_tol, abs_tol=abs_tol), (
        f"Float mismatch: actual={actual}, expected={expected} (abs_tol={abs_tol}, rel_tol={rel_tol})"
    )


def assert_probability_range(values: Iterable[float]) -> None:
    """Assert all values lie strictly within [0.0, 1.0]."""
    for v in values:
        assert math.isfinite(v) and 0.0 <= v <= 1.0, f"Value {v} outside [0, 1]"
