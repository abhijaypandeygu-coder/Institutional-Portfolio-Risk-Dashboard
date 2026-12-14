"""Canonical UTC timestamp normalization for M15 Market Microstructure calculations.

Consolidates duplicated `_normalize_tz` helpers previously defined independently across
`liquidity_math.py`, `impact_math.py`, and `depth_math.py`.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional


def normalize_utc_timestamp(dt: Optional[datetime]) -> Optional[datetime]:
    """Ensure a datetime is timezone-aware UTC.

    Naive datetimes are treated as UTC; timezone-aware datetimes are converted to UTC.
    Returns None when given None.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


# Backward-compatible alias for existing internal callers and package re-exports
_normalize_tz = normalize_utc_timestamp
