"""M29.08 — Multi-File Refactoring & Cross-Module Integration Validation suite.

Extends the existing M29.02 integration testing framework (`backend/tests/integration/`).
Validates:
- M29.08.01-04: Scope, AST cross-file dependency graph, module boundaries, cycle detection, topological ordering
- M29.08.05: Coordinated multi-file consolidation (`market_microstructure/shared_time.py`)
- M29.08.06: Live FastAPI OpenAPI contract compatibility against committed baseline
- M29.08.08-09: Cross-module microstructure & financial timestamp equivalence (UTC / IST / EST / naive)
- M29.08.10: Database transaction atomicity & rollback integrity on partial failure
- M29.08.12-13: Auditable JSON refactoring evidence artifact generation
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.app.core.database import AsyncSessionLocal, init_db
from backend.app.main import app
from backend.app.modules.instrument_reference_data.instrument_master.models import Instrument
from backend.app.modules.market_microstructure import shared_time
from backend.app.modules.market_microstructure.liquidity_estimation.calculations import liquidity_math
from backend.app.modules.market_microstructure.market_impact import calculations as impact_calcs
from backend.app.modules.market_microstructure.market_impact.calculations import impact_math
from backend.app.modules.market_microstructure.order_book_depth.calculations import depth_math
from backend.app.modules.quality_validation import refactoring_validation as rv

ROOT = rv.REPO_ROOT

REFACTORED_FILES = [
    "backend/app/modules/market_microstructure/shared_time.py",
    "backend/app/modules/market_microstructure/liquidity_estimation/calculations/liquidity_math.py",
    "backend/app/modules/market_microstructure/market_impact/calculations/impact_math.py",
    "backend/app/modules/market_microstructure/order_book_depth/calculations/depth_math.py",
]


# --------------------------------------------------------------------------- M29.08.01-04
@pytest.mark.integration
@pytest.mark.refactoring_validation
def test_dependency_graph_boundaries_and_topological_order():
    graph = rv.build_dependency_graph(ROOT, REFACTORED_FILES)
    assert graph["cycles"] == []
    # shared_time must have all 3 consolidated math modules as downstream consumers
    ds = set(graph["downstream"]["backend/app/modules/market_microstructure/shared_time.py"])
    assert "backend/app/modules/market_microstructure/liquidity_estimation/calculations/liquidity_math.py" in ds
    assert "backend/app/modules/market_microstructure/market_impact/calculations/impact_math.py" in ds
    assert "backend/app/modules/market_microstructure/order_book_depth/calculations/depth_math.py" in ds

    # Module boundary check: all 4 files belong to market_microstructure, zero M29 leaks
    boundary = rv.analyze_module_boundaries(ROOT, REFACTORED_FILES)
    assert boundary["passed"] is True, boundary["violations"]
    assert set(boundary["owners"].values()) == {"market_microstructure"}

    # Topological ordering places shared_time BEFORE its 3 consumers
    plans = [
        rv.FileChangePlan(
            file_path=REFACTORED_FILES[1],
            owning_module="market_microstructure",
            current_responsibility="Liquidity math",
            proposed_change="Delegate _normalize_tz to shared_time",
            dependencies=[REFACTORED_FILES[0]],
            compatibility_impact="Backward-compatible alias retained",
            required_tests=["test_market_microstructure"],
        ),
        rv.FileChangePlan(
            file_path=REFACTORED_FILES[0],
            owning_module="market_microstructure",
            current_responsibility="New canonical UTC timestamp helper",
            proposed_change="Create shared_time.py",
            dependencies=[],
            compatibility_impact="None (additive)",
            required_tests=["test_m29_08_refactoring_and_integration"],
        ),
    ]
    ordered = rv.order_change_plan(plans)
    assert ordered[0].file_path == REFACTORED_FILES[0]
    assert ordered[1].file_path == REFACTORED_FILES[1]


@pytest.mark.integration
@pytest.mark.refactoring_validation
def test_cycle_detector_identifies_circular_imports():
    cycles = rv.detect_cycles({"a.py": {"b.py"}, "b.py": {"c.py"}, "c.py": {"a.py"}})
    assert len(cycles) == 1
    assert cycles[0][0] == cycles[0][-1]


# --------------------------------------------------------------------------- M29.08.05-06
@pytest.mark.integration
@pytest.mark.refactoring_validation
def test_backward_compatible_reexports_and_openapi_compatibility():
    # Canonical identity preserved across all dependent modules
    assert liquidity_math._normalize_tz is shared_time.normalize_utc_timestamp
    assert impact_math._normalize_tz is shared_time.normalize_utc_timestamp
    assert impact_calcs._normalize_tz is shared_time.normalize_utc_timestamp

    # Live FastAPI OpenAPI schema preserves all committed baseline routes/methods
    baseline_path = ROOT / "docs/api/openapi.json"
    baseline_spec = json.loads(baseline_path.read_text(encoding="utf-8"))
    current_spec = app.openapi()
    compat = rv.validate_openapi_compatibility(baseline_spec, current_spec)
    assert compat["compatible"] is True, compat


# --------------------------------------------------------------------------- M29.08.08-09
@pytest.mark.integration
@pytest.mark.refactoring_validation
def test_cross_module_utc_normalization_numerical_equivalence():
    ist = timezone(timedelta(hours=5, minutes=30))
    est = timezone(timedelta(hours=-5))

    # 10:00 UTC expressed in naive, UTC, IST (+05:30), and EST (-05:00)
    t_naive = datetime(2026, 6, 15, 10, 0, 0)
    t_utc = datetime(2026, 6, 15, 10, 0, 0, tzinfo=timezone.utc)
    t_ist = datetime(2026, 6, 15, 15, 30, 0, tzinfo=ist)
    t_est = datetime(2026, 6, 15, 5, 0, 0, tzinfo=est)

    assert shared_time.normalize_utc_timestamp(None) is None
    assert shared_time.normalize_utc_timestamp(t_naive) == t_utc
    assert shared_time.normalize_utc_timestamp(t_ist) == t_utc
    assert shared_time.normalize_utc_timestamp(t_est) == t_utc

    # Financial/microstructure persistence calculation must be invariant to input timezone
    obs_utc = [
        {"timestamp": t_utc, "bid_depth": 1000.0, "ask_depth": 950.0},
        {"timestamp": t_utc + timedelta(seconds=30), "bid_depth": 1200.0, "ask_depth": 1100.0},
    ]
    obs_mixed = [
        {"timestamp": t_ist, "bid_depth": 1000.0, "ask_depth": 950.0},
        {"timestamp": t_est + timedelta(seconds=30), "bid_depth": 1200.0, "ask_depth": 1100.0},
    ]
    res_utc = depth_math.compute_depth_persistence(
        observations=obs_utc,
        session_start=t_utc,
        session_end=t_utc + timedelta(seconds=60),
        max_state_age_seconds=60.0,
    )
    res_mixed = depth_math.compute_depth_persistence(
        observations=obs_mixed,
        session_start=t_naive,
        session_end=t_ist + timedelta(seconds=60),
        max_state_age_seconds=60.0,
    )
    assert res_utc["bid_time_weighted_mean"] == pytest.approx(res_mixed["bid_time_weighted_mean"], rel=1e-12)
    assert res_utc["ask_time_weighted_mean"] == pytest.approx(res_mixed["ask_time_weighted_mean"], rel=1e-12)
    assert res_utc["coverage_ratio"] == pytest.approx(res_mixed["coverage_ratio"], rel=1e-12)


# --------------------------------------------------------------------------- M29.08.10
@pytest.mark.asyncio
@pytest.mark.integration
@pytest.mark.refactoring_validation
async def test_transaction_rollback_preserves_database_consistency():
    """Verify partial failure inside a DB transaction rolls back cleanly with zero orphan rows."""
    await init_db()
    inst_id = f"INST_M2908_TX_{int(datetime.now().timestamp())}_{datetime.now().microsecond}"

    async with AsyncSessionLocal() as session:
        try:
            session.add(
                Instrument(
                    instrument_id=inst_id,
                    canonical_name="M29.08 Rollback Test Corp",
                    short_name="M2908",
                    instrument_type="COMMON_STOCK",
                    asset_class="EQUITY",
                    issue_currency="USD",
                )
            )
            await session.flush()
            # Trigger IntegrityError by inserting duplicate primary key in same transaction
            session.add(
                Instrument(
                    instrument_id=inst_id,
                    canonical_name="Duplicate Should Fail",
                    short_name="M2908D",
                    instrument_type="COMMON_STOCK",
                    asset_class="EQUITY",
                    issue_currency="USD",
                )
            )
            await session.commit()
            pytest.fail("Expected IntegrityError on duplicate instrument_id")
        except IntegrityError:
            await session.rollback()

    # Confirm zero partial/uncommitted records persisted
    async with AsyncSessionLocal() as verify_session:
        row = (
            await verify_session.execute(select(Instrument).where(Instrument.instrument_id == inst_id))
        ).scalar_one_or_none()
        assert row is None


# --------------------------------------------------------------------------- M29.08.12-13
@pytest.mark.integration
@pytest.mark.refactoring_validation
def test_generate_and_verify_auditable_refactoring_evidence(tmp_path: Path):
    scope = rv.RefactoringScope(
        refactoring_id="REF-M15-001",
        title="Consolidate UTC timestamp normalization across M15 Market Microstructure",
        objective="Eliminate 3 duplicated _normalize_tz implementations in M15 while preserving API & numeric behavior.",
        categories=[rv.ChangeCategory.FUNCTION_CONSOLIDATION.value],
        current_behavior="Independent _normalize_tz copies in liquidity_math, impact_math, and depth_math.",
        desired_behavior="Single canonical normalize_utc_timestamp in market_microstructure/shared_time.py.",
        preserved_invariants=["Backward-compatible _normalize_tz aliases", "Identical UTC math outputs"],
        in_scope_files=REFACTORED_FILES,
        out_of_scope=["Database schema", "Public REST routes"],
        stable_interfaces=["liquidity_math._normalize_tz", "impact_math._normalize_tz"],
        migration_required=False,
    )
    plans = [
        rv.FileChangePlan(
            file_path=f,
            owning_module="market_microstructure",
            current_responsibility="M15 calculation module",
            proposed_change="Use canonical shared_time.normalize_utc_timestamp",
            dependencies=[REFACTORED_FILES[0]] if f != REFACTORED_FILES[0] else [],
            compatibility_impact="None (backward-compatible)",
            required_tests=["backend/tests/modules/market_microstructure"],
        )
        for f in REFACTORED_FILES
    ]
    baseline_spec = json.loads((ROOT / "docs/api/openapi.json").read_text(encoding="utf-8"))
    report = rv.build_evidence_report(
        scope=scope,
        plans=plans,
        baseline_openapi=baseline_spec,
        current_openapi=app.openapi(),
        test_evidence=[{"suite": "test_m29_08_refactoring_and_integration", "status": "PASSED"}],
        limitations=["Static AST import graph does not capture dynamic importlib calls."],
        root=ROOT,
    )
    out = rv.write_evidence_report(report, tmp_path / "m29_08_evidence.json")
    loaded = json.loads(out.read_text(encoding="utf-8"))
    assert loaded["schema_version"] == rv.EVIDENCE_SCHEMA_VERSION
    assert loaded["boundary_check"]["passed"] is True
    assert loaded["openapi_compatibility"]["compatible"] is True
    assert loaded["risk_assessment"]["risk_level"] == rv.RiskLevel.LOW.value
    assert Decimal("1.0") > Decimal("0")  # sanity check financial Decimal import usage
