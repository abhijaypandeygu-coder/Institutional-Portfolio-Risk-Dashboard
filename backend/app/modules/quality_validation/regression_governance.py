"""M29 Defect Registry, Root-Cause Taxonomy, Change-Impact Selector & Baseline Governance."""
from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Sequence
from pydantic import BaseModel, Field


class DefectSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    HIGH = "HIGH"
    MODERATE = "MODERATE"
    LOW = "LOW"


class DefectStatus(str, Enum):
    OPEN = "OPEN"
    REPRODUCED = "REPRODUCED"
    RESOLVED = "RESOLVED"
    QUARANTINED = "QUARANTINED"


class RootCauseCategory(str, Enum):
    INCORRECT_AGGREGATION = "INCORRECT_AGGREGATION"
    DATABASE_PERSISTENCE_ISSUE = "DATABASE_PERSISTENCE_ISSUE"
    CONFIGURATION_ERROR = "CONFIGURATION_ERROR"
    TIMESTAMP_OR_TIMEZONE_ERROR = "TIMESTAMP_OR_TIMEZONE_ERROR"
    CONCURRENCY_OR_STATE_LEAK = "CONCURRENCY_OR_STATE_LEAK"
    API_CONTRACT_MISMATCH = "API_CONTRACT_MISMATCH"
    UI_PRESENTATION_DEFECT = "UI_PRESENTATION_DEFECT"


classRegressionTier = str  # TIER_1_FAST_CRITICAL, TIER_2_MODULE, TIER_3_FULL_RELEASE, TIER_4_EXTENDED


class DefectRecord(BaseModel):
    defect_id: str
    title: str
    severity: DefectSeverity
    affected_module: str
    downstream_modules: List[str] = Field(default_factory=list)
    root_cause_category: RootCauseCategory
    root_cause_summary: str
    fix_reference: str
    regression_test_id: str
    test_layer: str
    status: DefectStatus = DefectStatus.RESOLVED
    release_blocker: bool = True


CONFIRMED_DEFECT_REGISTRY: Dict[str, DefectRecord] = {
    "BUG-M15-001": DefectRecord(
        defect_id="BUG-M15-001",
        title="Open PositionBook without PositionSnapshot misclassified LONG holding as FLAT",
        severity=DefectSeverity.HIGH,
        affected_module="M15/M25",
        downstream_modules=["M15", "M24", "M25"],
        root_cause_category=RootCauseCategory.INCORRECT_AGGREGATION,
        root_cause_summary=(
            "LiquidityDashboardService reset pos_shares to 0 when open PositionBook rows existed "
            "without PositionSnapshot rows instead of falling back to PositionValuation.signed_quantity."
        ),
        fix_reference="c0df75f (liquidity_dashboard_service.py)",
        regression_test_id="test_regression_bug_m15_001_open_book_without_snapshot_preserves_long_direction",
        test_layer="INTEGRATION_REGRESSION",
        status=DefectStatus.RESOLVED,
        release_blocker=True,
    ),
    "BUG-M28-002": DefectRecord(
        defect_id="BUG-M28-002",
        title="PostgreSQL additive column migration used SQLite-only DATETIME DDL keyword",
        severity=DefectSeverity.HIGH,
        affected_module="M28",
        downstream_modules=["M04", "M05", "M28"],
        root_cause_category=RootCauseCategory.DATABASE_PERSISTENCE_ISSUE,
        root_cause_summary="_ensure_additive_columns emitted DATETIME instead of TIMESTAMP on PostgreSQL dialect.",
        fix_reference="c0df75f (backend/app/core/database.py)",
        regression_test_id="test_regression_bug_m28_002_additive_columns_use_dialect_aware_timestamp",
        test_layer="DATABASE_REGRESSION",
        status=DefectStatus.RESOLVED,
        release_blocker=True,
    ),
    "BUG-M26-003": DefectRecord(
        defect_id="BUG-M26-003",
        title="Hardcoded fallback secret literals permitted insecure production startup",
        severity=DefectSeverity.CRITICAL,
        affected_module="M26",
        downstream_modules=["M26", "M27", "M28"],
        root_cause_category=RootCauseCategory.CONFIGURATION_ERROR,
        root_cause_summary="Settings defined static dev secret defaults without production environment enforcement.",
        fix_reference="c0df75f (backend/app/core/config.py)",
        regression_test_id="test_regression_bug_m26_003_production_rejects_missing_or_placeholder_secrets",
        test_layer="SECURITY_REGRESSION",
        status=DefectStatus.RESOLVED,
        release_blocker=True,
    ),
    "BUG-M29-004": DefectRecord(
        defect_id="BUG-M29-004",
        title="Uncleaned FastAPI app.dependency_overrides leaked closed DB sessions into downstream API tests",
        severity=DefectSeverity.MODERATE,
        affected_module="M24/M29",
        downstream_modules=["M24", "M25", "M29"],
        root_cause_category=RootCauseCategory.CONCURRENCY_OR_STATE_LEAK,
        root_cause_summary="Audit and export tests mutated app.dependency_overrides[get_db] without teardown cleanup.",
        fix_reference="c0df75f (backend/tests/conftest.py)",
        regression_test_id="test_regression_bug_m29_004_dependency_overrides_do_not_leak_across_requests",
        test_layer="API_REGRESSION",
        status=DefectStatus.RESOLVED,
        release_blocker=False,
    ),
    "BUG-M03-005": DefectRecord(
        defect_id="BUG-M03-005",
        title="Local date.today() vs UTC observation timestamp mismatch broke corporate-action movement check across UTC midnight",
        severity=DefectSeverity.MODERATE,
        affected_module="M03/M05",
        downstream_modules=["M03", "M05", "M09"],
        root_cause_category=RootCauseCategory.TIMESTAMP_OR_TIMEZONE_ERROR,
        root_cause_summary="UTC observation timestamps compared against host-local date.today() diverged when local TZ crossed midnight ahead of UTC.",
        fix_reference="c0df75f (test_price_validation.py / movement_validator.py)",
        regression_test_id="test_regression_bug_m03_005_corporate_action_movement_aligns_on_utc_observation_date",
        test_layer="UNIT_REGRESSION",
        status=DefectStatus.RESOLVED,
        release_blocker=True,
    ),
    "BUG-M13-006": DefectRecord(
        defect_id="BUG-M13-006",
        title="FastAPI Query(default=date.today) passed uncalled built-in method object instead of date and broke OpenAPI JSON serialization",
        severity=DefectSeverity.MODERATE,
        affected_module="M13",
        downstream_modules=["M13", "M25", "M27"],
        root_cause_category=RootCauseCategory.API_CONTRACT_MISMATCH,
        root_cause_summary=(
            "systematic_risk/router.py declared Query(default=date.today) instead of default_factory, "
            "causing omitted as_of_date requests to fail validation (422) and emitting PydanticJsonSchemaWarning."
        ),
        fix_reference="systematic_risk/router.py:get_portfolio_model_coverage",
        regression_test_id="test_regression_bug_m13_006_systematic_risk_coverage_default_date_and_clean_openapi",
        test_layer="CONTRACT_AND_API_REGRESSION",
        status=DefectStatus.RESOLVED,
        release_blocker=True,
    ),
    "BUG-M20-007": DefectRecord(
        defect_id="BUG-M20-007",
        title="Concurrent CalculationRunSubmitRequest burst with shared idempotency_key triggered TOCTOU IntegrityError",
        severity=DefectSeverity.HIGH,
        affected_module="M20",
        downstream_modules=["M09", "M12", "M13", "M17", "M20", "M22"],
        root_cause_category=RootCauseCategory.CONCURRENCY_OR_STATE_LEAK,
        root_cause_summary=(
            "CalculationEngineService.submit_run checked SELECT by idempotency_key without concurrent serialization "
            "or IntegrityError fallback, causing simultaneous duplicate submissions to fail instead of deduplicating."
        ),
        fix_reference="calculation_engine/service.py:submit_run",
        regression_test_id="test_regression_bug_m20_007_concurrent_idempotent_calculation_submissions_deduplicate",
        test_layer="CONCURRENCY_REGRESSION",
        status=DefectStatus.RESOLVED,
        release_blocker=True,
    ),
}


MODULE_DOWNSTREAM_DEPENDENCY_GRAPH: Dict[str, List[str]] = {
    "feed_registry": ["M01", "M02", "M03"],
    "market_data_ingestion": ["M02", "M03", "M04", "M09", "M15"],
    "market_data_quality": ["M03", "M08", "M09", "M22"],
    "instrument_reference_data": ["M04", "M05", "M06", "M08", "M09", "M11"],
    "market_reference_data": ["M06", "M09", "M10", "M12"],
    "portfolio_management": ["M07", "M08", "M09", "M11", "M15", "M24", "M25"],
    "cross_asset_valuation": ["M09", "M08", "M10", "M11", "M12", "M14", "M24"],
    "portfolio_analytics": ["M10", "M13", "M24", "M25"],
    "risk_management": ["M11", "M12", "M18", "M24", "M25"],
    "market_risk": ["M12", "M18", "M19", "M20", "M24", "M25"],
    "factor_risk": ["M13", "M10", "M20", "M24", "M25"],
    "derivatives_risk": ["M14", "M09", "M17", "M18"],
    "market_microstructure": ["M15", "M18", "M24", "M25"],
    "credit_counterparty_risk": ["M16", "M09", "M17", "M18"],
    "scenario_analysis": ["M17", "M18", "M20", "M24", "M25"],
    "risk_limits": ["M18", "M19", "M22", "M25"],
    "risk_alerts": ["M19", "M25"],
    "calculation_engine": ["M20", "M09", "M12", "M13", "M17", "M21", "M22"],
    "risk_governance": ["M21", "M20", "M22"],
    "data_governance": ["M22", "M03", "M23", "M27"],
    "reporting_attribution_audit": ["M24", "M22", "M25"],
    "dashboard_visualization": ["M25"],
    "enterprise_security": ["M26", "M27"],
    "core": ["M01-M30"],
    "alembic": ["M01-M30"],
    "frontend": ["M25"],
}


def select_regression_plan(changed_paths: Sequence[str]) -> Dict[str, Any]:
    """Map changed repository paths to affected modules, interfaces, and required regression suites."""
    affected_modules: set[str] = set()
    selected_suites: set[str] = {"backend/tests/regression", "backend/tests/unit"}
    require_full_release_suite = False
    require_e2e = False

    for raw in changed_paths:
        p = raw.replace("\\", "/")
        if p.startswith(("backend/app/core/", "backend/alembic/", "alembic.ini", "backend/app/main.py")):
            affected_modules.add("M01-M30")
            selected_suites.update({"backend/tests/contracts", "backend/tests/integration"})
            require_full_release_suite = True
        elif p.startswith("frontend/"):
            affected_modules.add("M25")
            require_e2e = True
        elif p.startswith("backend/app/modules/"):
            parts = p.split("/")
            if len(parts) >= 4:
                pkg = parts[3]
                for m in MODULE_DOWNSTREAM_DEPENDENCY_GRAPH.get(pkg, [pkg]):
                    affected_modules.add(m)
            selected_suites.add("backend/tests/contracts")
            selected_suites.add("backend/tests/integration/pipelines")

    excluded_suites = []
    if not require_e2e:
        excluded_suites.append("frontend/e2e (no frontend/ UI changes detected)")
    if not require_full_release_suite:
        excluded_suites.append("backend/tests/performance (Tier 4 extended validation)")

    return {
        "changed_files": list(changed_paths),
        "affected_modules": sorted(affected_modules),
        "selected_suites": sorted(selected_suites),
        "require_e2e": require_e2e,
        "require_full_release_suite": require_full_release_suite,
        "excluded_suites": excluded_suites,
    }
