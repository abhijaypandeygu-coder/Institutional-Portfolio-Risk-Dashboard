"""Sequence Continuity & Completeness Validation Engine (M03.03)."""
from typing import Any, Dict, List


def validate_sequence_stream(
    sequence_numbers: List[int],
    scope_type: str = "CHANNEL",
    allow_reset: bool = False,
) -> Dict[str, Any]:
    """
    Validate event sequence continuity (Expected = Previous + 1) within the specified scope.
    Detects gaps, duplicates, out-of-order events, and sequence resets.
    """
    if not sequence_numbers:
        return {
            "scope_type": scope_type.upper(),
            "event_count": 0,
            "is_continuous": True,
            "book_state_reliable": True,
            "gaps": [],
            "duplicates": [],
            "out_of_order": [],
            "resets": [],
        }

    seen = set()
    gaps: List[Dict[str, int]] = []
    duplicates: List[int] = []
    out_of_order: List[Dict[str, int]] = []
    resets: List[Dict[str, int]] = []

    prev = sequence_numbers[0]
    seen.add(prev)

    for idx in range(1, len(sequence_numbers)):
        curr = sequence_numbers[idx]
        if curr in seen:
            duplicates.append(curr)
            continue

        expected = prev + 1
        if curr == expected:
            seen.add(curr)
            prev = curr
        elif curr > expected:
            gaps.append({"expected": expected, "received": curr, "missing_count": curr - expected})
            seen.add(curr)
            prev = curr
        else:
            # curr < expected (and not in seen)
            if allow_reset and curr == 1:
                resets.append({"index": idx, "previous": prev, "reset_to": curr})
                seen = {curr}
                prev = curr
            else:
                out_of_order.append({"index": idx, "expected": expected, "received": curr})
                seen.add(curr)

    is_continuous = len(gaps) == 0 and len(duplicates) == 0 and len(out_of_order) == 0
    book_reliable = len(gaps) == 0 and len(out_of_order) == 0

    return {
        "scope_type": scope_type.upper(),
        "event_count": len(sequence_numbers),
        "is_continuous": is_continuous,
        "book_state_reliable": book_reliable,
        "recovery_required": len(gaps) > 0,
        "gaps": gaps,
        "duplicates": duplicates,
        "out_of_order": out_of_order,
        "resets": resets,
    }


def assess_dataset_completeness(
    expected_records: int,
    received_records: int,
    valid_records: int,
    rejected_records: int,
    quarantined_records: int,
    economically_valid_records: int,
) -> Dict[str, Any]:
    """
    Compute completeness metrics while explicitly distinguishing record completeness
    from economic correctness.
    """
    if expected_records < 0:
        raise ValueError("expected_records cannot be negative.")
    missing = max(0, expected_records - received_records)
    coverage_pct = (received_records / expected_records * 100.0) if expected_records > 0 else 100.0
    structural_valid_pct = (valid_records / expected_records * 100.0) if expected_records > 0 else 100.0
    economic_valid_pct = (economically_valid_records / expected_records * 100.0) if expected_records > 0 else 100.0

    return {
        "expected_records": expected_records,
        "received_records": received_records,
        "valid_records": valid_records,
        "missing_records": missing,
        "rejected_records": rejected_records,
        "quarantined_records": quarantined_records,
        "economically_valid_records": economically_valid_records,
        "record_coverage_pct": round(coverage_pct, 4),
        "structural_validity_pct": round(structural_valid_pct, 4),
        "economic_correctness_pct": round(economic_valid_pct, 4),
        "completeness_vs_economic_gap_pct": round(coverage_pct - economic_valid_pct, 4),
    }
