"""M20.08 Strict Calculation Job State Machine & Transition Validator."""
from typing import Dict, Set
from backend.app.modules.calculation_engine.models import CalculationStatus

ALLOWED_TRANSITIONS: Dict[CalculationStatus, Set[CalculationStatus]] = {
    CalculationStatus.CREATED: {
        CalculationStatus.QUEUED,
        CalculationStatus.VALIDATING,
        CalculationStatus.CANCELLED,
    },
    CalculationStatus.QUEUED: {
        CalculationStatus.VALIDATING,
        CalculationStatus.WAITING_FOR_DEPENDENCIES,
        CalculationStatus.RUNNING,
        CalculationStatus.CANCEL_REQUESTED,
        CalculationStatus.CANCELLED,
    },
    CalculationStatus.VALIDATING: {
        CalculationStatus.WAITING_FOR_DEPENDENCIES,
        CalculationStatus.RUNNING,
        CalculationStatus.FAILED,
        CalculationStatus.CANCELLED,
    },
    CalculationStatus.WAITING_FOR_DEPENDENCIES: {
        CalculationStatus.RUNNING,
        CalculationStatus.FAILED,
        CalculationStatus.CANCEL_REQUESTED,
        CalculationStatus.CANCELLED,
    },
    CalculationStatus.RUNNING: {
        CalculationStatus.COMPLETED,
        CalculationStatus.COMPLETED_WITH_WARNINGS,
        CalculationStatus.FAILED,
        CalculationStatus.CANCEL_REQUESTED,
    },
    CalculationStatus.CANCEL_REQUESTED: {
        CalculationStatus.CANCELLED,
        CalculationStatus.COMPLETED,
        CalculationStatus.FAILED,
    },
    CalculationStatus.COMPLETED: {
        CalculationStatus.STALE,
        CalculationStatus.SUPERSEDED,
    },
    CalculationStatus.COMPLETED_WITH_WARNINGS: {
        CalculationStatus.STALE,
        CalculationStatus.SUPERSEDED,
    },
    CalculationStatus.FAILED: {
        # Cannot jump directly from FAILED to COMPLETED without a new retry/QUEUED attempt
        CalculationStatus.QUEUED,
        CalculationStatus.SUPERSEDED,
    },
    CalculationStatus.STALE: {
        CalculationStatus.QUEUED,
        CalculationStatus.SUPERSEDED,
    },
    CalculationStatus.CANCELLED: {
        CalculationStatus.QUEUED,
        CalculationStatus.SUPERSEDED,
    },
    CalculationStatus.SUPERSEDED: set(),
}


def validate_transition(current: CalculationStatus, target: CalculationStatus) -> None:
    """Enforce valid calculation lifecycle state transitions."""
    if target not in ALLOWED_TRANSITIONS.get(current, set()):
        raise ValueError(
            f"Invalid calculation status transition: {current.value} -> {target.value}"
        )
