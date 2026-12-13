"""Unit tests for M11-M17 Quantitative Risk (Beta, Sharpe, Covariance, Monte Carlo)."""
import math
import numpy as np
import pytest

from backend.app.modules.market_risk.beta.calculations.beta_math import calculate_ols_beta
from backend.app.modules.market_risk.beta.models import BetaRegressionStatus
from backend.app.modules.market_risk.covariance.calculations.covariance_math import (
    calculate_sample_covariance,
)
from backend.app.modules.market_risk.covariance.models import DenominatorPolicy
from backend.app.modules.market_risk.sharpe_sortino.calculations.ratio_math import (
    calculate_sharpe_ratio,
    convert_rate_to_period_return,
)
from backend.app.modules.market_risk.sharpe_sortino.models import (
    DayCountConvention,
    RateConvention,
    RatioCalculationStatus,
)
from backend.app.modules.scenario_analysis.monte_carlo.calculations.monte_carlo_math import (
    compute_cholesky_factor,
    validate_and_repair_correlation_matrix,
)
from backend.tests.utils.assertions import assert_close
from backend.tests.utils.numerical_checks import (
    assert_correlation_matrix,
    assert_positive_semidefinite,
)


@pytest.mark.unit
@pytest.mark.calculation
@pytest.mark.risk_model
def test_ols_beta_exact_linear_and_edge_cases():
    bench = np.array([-0.02, -0.01, 0.0, 0.01, 0.02, 0.03], dtype=float)
    asset = 0.005 + 1.5 * bench
    res = calculate_ols_beta(asset, bench, min_observations=5)
    assert res["status"] == BetaRegressionStatus.VALID
    assert_close(res["beta"], 1.5, abs_tol=1e-9)
    assert_close(res["alpha"], 0.005, abs_tol=1e-9)
    assert_close(res["r_squared"], 1.0, abs_tol=1e-9)

    # Insufficient observations
    short = calculate_ols_beta(asset[:3], bench[:3], min_observations=5)
    assert short["status"] == BetaRegressionStatus.INSUFFICIENT_OBSERVATIONS
    assert short["beta"] is None

    # Zero benchmark variance
    flat_bench = np.full(6, 0.01)
    zero_var = calculate_ols_beta(asset, flat_bench, min_observations=5)
    assert zero_var["status"] == BetaRegressionStatus.ZERO_BENCHMARK_VARIANCE
    assert zero_var["beta"] is None


@pytest.mark.unit
@pytest.mark.calculation
@pytest.mark.risk_model
def test_sharpe_ratio_and_rate_conventions():
    r_simple = convert_rate_to_period_return(
        0.0365, RateConvention.SIMPLE_ANNUAL_RATE, DayCountConvention.ACTUAL_365, days_in_period=1
    )
    assert_close(r_simple, 0.0001, abs_tol=1e-12)

    r_cont = convert_rate_to_period_return(
        0.05, RateConvention.CONTINUOUSLY_COMPOUNDED, DayCountConvention.ACTUAL_365, days_in_period=365
    )
    assert_close(r_cont, math.exp(0.05) - 1.0, abs_tol=1e-12)

    rp = np.array([0.02, 0.04, 0.02, 0.04, 0.03], dtype=float)
    rf = np.full(5, 0.01, dtype=float)
    res = calculate_sharpe_ratio(rp, rf, annualization_factor=252.0, min_observations=5)
    assert res["status"] == RatioCalculationStatus.VALID
    assert res["period_sharpe"] > 0.0
    assert_close(res["annualized_sharpe"], res["period_sharpe"] * math.sqrt(252.0), abs_tol=1e-9)

    insuff = calculate_sharpe_ratio(rp[:2], rf[:2], min_observations=5)
    assert insuff["status"] == RatioCalculationStatus.INSUFFICIENT_OBSERVATIONS
    assert insuff["period_sharpe"] is None


@pytest.mark.unit
@pytest.mark.calculation
@pytest.mark.risk_model
def test_sample_and_population_covariance_boundaries():
    x = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    y = 2.0 * x
    unbiased = calculate_sample_covariance(x, y, DenominatorPolicy.UNBIASED_SAMPLE, min_observations=5)
    pop = calculate_sample_covariance(x, y, DenominatorPolicy.POPULATION, min_observations=5)
    assert unbiased["is_valid"] is True
    # Sample var(x) = 2.5 => cov(x, 2x) = 5.0; Pop var(x) = 2.0 => cov(x, 2x) = 4.0
    assert_close(unbiased["covariance"], 5.0, abs_tol=1e-9)
    assert_close(pop["covariance"], 4.0, abs_tol=1e-9)
    assert_close(unbiased["correlation"], 1.0, abs_tol=1e-9)

    # Insufficient observations
    bad = calculate_sample_covariance(x[:2], y[:2], min_observations=5)
    assert bad["is_valid"] is False


@pytest.mark.unit
@pytest.mark.calculation
@pytest.mark.risk_model
def test_monte_carlo_correlation_repair_and_cholesky():
    # Non-PSD, asymmetric, out-of-bounds correlation matrix
    broken = np.array([
        [1.0, 0.95, 0.90],
        [0.85, 1.0, -0.95],
        [0.90, -0.95, 1.0],
    ])
    repaired, was_repaired = validate_and_repair_correlation_matrix(broken)
    assert was_repaired is True
    assert_correlation_matrix(repaired)
    assert_positive_semidefinite(repaired)

    chol = compute_cholesky_factor(repaired)
    assert np.allclose(chol @ chol.T, repaired, atol=1e-7)
