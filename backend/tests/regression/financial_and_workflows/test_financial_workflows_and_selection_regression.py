"""M29.04, M29.10, M29.11 & M29.12 Financial Known-Answer Baselines, Change-Impact & Performance Regression."""
from decimal import Decimal
import json
from pathlib import Path
import numpy as np
import pytest

from backend.app.modules.cross_asset_valuation.derivatives_options import price_option_bsm
from backend.app.modules.cross_asset_valuation.fixed_income import price_fixed_rate_bond
from backend.app.modules.infrastructure_platform.testing_infrastructure.datasets.deterministic_datasets import (
    PORTFOLIO_REFERENCE_DATASET_V1,
)
from backend.app.modules.infrastructure_platform.testing_infrastructure.reference.math_reference import (
    FinancialMathReference,
)
from backend.app.modules.infrastructure_platform.testing_infrastructure.services.benchmark_service import (
    PerformanceBenchmarkService,
)
from backend.app.modules.instrument_reference_data.corporate_actions.calculations.dividend_calculator import (
    compute_cash_dividend_factor,
)
from backend.app.modules.market_risk.beta.calculations.beta_math import calculate_ols_beta
from backend.app.modules.quality_validation.regression_governance import (
    select_regression_plan,
)
from backend.tests.utils.assertions import assert_close, assert_decimal_equal


@pytest.mark.regression
@pytest.mark.calculation_regression
def test_versioned_financial_known_answer_baselines_v1():
    """Verify approved golden financial calculation fixtures in financial_baselines_v1.json."""
    fixture_path = Path(__file__).resolve().parents[2] / "regression_fixtures" / "financial_baselines_v1.json"
    corpus = json.loads(fixture_path.read_text(encoding="utf-8"))
    assert corpus["corpus_version"] == "1.0.0"

    by_id = {f["fixture_id"]: f for f in corpus["fixtures"]}

    # 1. REG-FIN-EXPOSURE-001 (Decimal exactness)
    f_exp = by_id["REG-FIN-EXPOSURE-001"]["expected"]
    exp_res = FinancialMathReference.calculate_gross_and_net_exposure(
        PORTFOLIO_REFERENCE_DATASET_V1["positions"]
    )
    for key in ("long_exposure", "short_exposure", "gross_exposure", "net_exposure"):
        assert_decimal_equal(exp_res[key], Decimal(f_exp[key]))

    # 2. REG-FIN-BOND-ZCB-002 (Bond DCF pricing)
    f_bond = by_id["REG-FIN-BOND-ZCB-002"]
    bond_res = price_fixed_rate_bond(**f_bond["inputs"])
    assert_close(bond_res["dirty_price"], f_bond["expected"]["dirty_price"], abs_tol=f_bond["abs_tolerance"])
    assert_close(bond_res["macaulay_duration"], f_bond["expected"]["macaulay_duration"], abs_tol=f_bond["abs_tolerance"])

    # 3. REG-FIN-BSM-CALL-003 (Black-Scholes-Merton European Call)
    f_bsm = by_id["REG-FIN-BSM-CALL-003"]
    bsm_res = price_option_bsm(**f_bsm["inputs"])
    assert_close(bsm_res["price"], f_bsm["expected"]["price"], abs_tol=f_bsm["abs_tolerance"])

    # 4. REG-FIN-DIV-FACTOR-004 (Corporate action net dividend factor)
    f_div = by_id["REG-FIN-DIV-FACTOR-004"]
    div_in = f_div["inputs"]
    div_res = compute_cash_dividend_factor(
        pre_event_price=Decimal(div_in["pre_event_price"]),
        dividend_amount=Decimal(div_in["dividend_amount"]),
        withholding_tax_rate=Decimal(div_in["withholding_tax_rate"]),
        use_net_basis=div_in["use_net_basis"],
    )
    assert_decimal_equal(div_res["effective_dividend"], Decimal(f_div["expected"]["effective_dividend"]))
    assert_decimal_equal(div_res["price_factor"], Decimal(f_div["expected"]["price_factor"]))
    assert_decimal_equal(div_res["quantity_factor"], Decimal(f_div["expected"]["quantity_factor"]))


@pytest.mark.regression
@pytest.mark.workflow_regression
def test_change_impact_regression_selector_maps_downstream_modules():
    """Verify change-impact analyzer selects downstream modules, contracts, E2E, and release flags accurately."""
    val_plan = select_regression_plan(["backend/app/modules/cross_asset_valuation/fixed_income.py"])
    assert "M09" in val_plan["affected_modules"]
    assert "M11" in val_plan["affected_modules"]
    assert "backend/tests/contracts" in val_plan["selected_suites"]
    assert val_plan["require_e2e"] is False

    ui_plan = select_regression_plan(["frontend/src/components/AppShell.tsx"])
    assert ui_plan["affected_modules"] == ["M25"]
    assert ui_plan["require_e2e"] is True

    core_plan = select_regression_plan(["backend/app/core/database.py"])
    assert core_plan["require_full_release_suite"] is True
    assert "backend/tests/integration" in core_plan["selected_suites"]


@pytest.mark.regression
@pytest.mark.performance
def test_bsm_and_ols_beta_performance_regression_thresholds():
    """Verify BSM option pricing and 252-day OLS beta regression remain within sub-10ms p95 latency."""
    bsm_metrics = PerformanceBenchmarkService.measure_function_performance(
        lambda: price_option_bsm(100.0, 100.0, 1.0, 0.05, 0.20, "CALL"),
        warmup_iterations=5,
        measured_iterations=60,
    )
    assert bsm_metrics["latency_ms"]["p95"] < 10.0

    rng = np.random.default_rng(2026)
    bench = rng.normal(0.0004, 0.01, size=252)
    asset = 0.0002 + 1.2 * bench + rng.normal(0.0, 0.004, size=252)
    beta_metrics = PerformanceBenchmarkService.measure_function_performance(
        lambda: calculate_ols_beta(asset, bench),
        warmup_iterations=5,
        measured_iterations=60,
    )
    assert beta_metrics["latency_ms"]["p95"] < 10.0
