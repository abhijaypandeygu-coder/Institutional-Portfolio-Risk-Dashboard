"""Property-based and determinism unit tests (M29.09 & M29.10)."""
from decimal import Decimal
import numpy as np
import pytest
from hypothesis import given, settings as hyp_settings, strategies as st

from backend.app.modules.instrument_reference_data.price_reference.calculations.currency_conversion import (
    convert_currency_price,
)
from backend.app.modules.market_risk.covariance.calculations.covariance_math import (
    calculate_sample_covariance,
)
from backend.app.modules.reporting_attribution_audit.portfolio_performance.services.return_math import (
    calculate_subperiod_twr,
)
from backend.app.modules.scenario_analysis.monte_carlo.calculations.monte_carlo_math import (
    compute_cholesky_factor,
    validate_and_repair_correlation_matrix,
)
from backend.tests.utils.numerical_checks import (
    assert_correlation_matrix,
    assert_positive_semidefinite,
)


@pytest.mark.unit
@pytest.mark.property_based
@pytest.mark.financial_precision
@hyp_settings(max_examples=50)
@given(
    price=st.decimals(min_value=Decimal("0.01"), max_value=Decimal("100000"), places=4),
    fx_rate=st.decimals(min_value=Decimal("0.01"), max_value=Decimal("200"), places=4),
)
def test_currency_conversion_roundtrip_invariant(price: Decimal, fx_rate: Decimal):
    converted = convert_currency_price(price, fx_rate, direction="SOURCE_TO_TARGET", decimal_places=8)
    roundtrip = convert_currency_price(converted, fx_rate, direction="TARGET_TO_SOURCE", decimal_places=4)
    assert abs(roundtrip - price) <= Decimal("0.0010")


@pytest.mark.unit
@pytest.mark.property_based
@pytest.mark.financial_precision
@hyp_settings(max_examples=50)
@given(
    v_start=st.decimals(min_value=Decimal("1"), max_value=Decimal("1000000"), places=2),
    flow=st.decimals(min_value=Decimal("0"), max_value=Decimal("10000"), places=2),
)
def test_twr_zero_net_gain_invariant(v_start: Decimal, flow: Decimal):
    # Ending value == start + flow implies zero investment return
    r = calculate_subperiod_twr(v_start, v_start + flow, net_external_flow=flow)
    assert r == Decimal("0")


@pytest.mark.unit
@pytest.mark.property_based
@pytest.mark.risk_model
@hyp_settings(max_examples=40)
@given(
    xs=st.lists(st.floats(min_value=-0.5, max_value=0.5, allow_nan=False, allow_infinity=False), min_size=5, max_size=30)
)
def test_covariance_non_negative_variance_and_symmetry(xs: list[float]):
    arr = np.array(xs, dtype=float)
    res = calculate_sample_covariance(arr, arr, min_observations=5)
    assert res["is_valid"] is True
    assert res["variance_a"] >= 0.0
    assert res["covariance"] >= -1e-15


@pytest.mark.unit
@pytest.mark.property_based
@pytest.mark.risk_model
@hyp_settings(max_examples=30)
@given(
    off_diag=st.floats(min_value=-0.99, max_value=0.99, allow_nan=False, allow_infinity=False),
)
def test_correlation_repair_produces_valid_psd_deterministically(off_diag: float):
    mat = np.array([
        [1.0, off_diag, 0.9],
        [off_diag, 1.0, -0.9],
        [0.9, -0.9, 1.0],
    ])
    r1, _ = validate_and_repair_correlation_matrix(mat)
    r2, _ = validate_and_repair_correlation_matrix(mat)
    assert np.array_equal(r1, r2)
    assert_correlation_matrix(r1)
    assert_positive_semidefinite(r1)
    chol = compute_cholesky_factor(r1)
    assert np.allclose(chol @ chol.T, r1, atol=1e-7)
