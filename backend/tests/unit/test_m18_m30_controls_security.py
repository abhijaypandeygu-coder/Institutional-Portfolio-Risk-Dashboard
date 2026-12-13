"""Unit tests for M18-M30 Controls, Alerts, and Security utilities."""
from decimal import Decimal
import pytest

from backend.app.core.security import (
    ROLE_HIERARCHY,
    SecretReference,
    SecretsManager,
    UserRole,
)
from backend.app.modules.risk_alerts.calculations.risk_alerts_math import (
    build_deduplication_key,
    calculate_drawdown_magnitude,
    calculate_relative_var_pct,
    calculate_threshold_proximity,
    calculate_volatility_change,
    evaluate_threshold_state,
)
from backend.app.modules.risk_limits.breach_detection.calculations.breach_detection_math import (
    OP_GREATER_THAN,
    OP_INSIDE_RANGE,
    OP_OUTSIDE_RANGE,
    THRESHOLD_TYPE_MAX,
    calculate_utilization_and_magnitude,
    evaluate_boundary_violation,
)
from backend.tests.utils.assertions import assert_decimal_equal


@pytest.mark.unit
@pytest.mark.security
def test_secret_reference_validation_and_env_resolution(monkeypatch):
    ref = SecretReference("secret://kite/api_key")
    assert ref.scope == "kite"
    assert ref.key_name == "api_key"
    assert ref.env_var_name == "SECRET_REF_KITE_API_KEY"
    assert SecretReference.is_valid_uri("secret://upstox/token") is True
    assert SecretReference.is_valid_uri("http://invalid/uri") is False

    monkeypatch.delenv("SECRET_REF_KITE_API_KEY", raising=False)
    assert SecretsManager.exists(ref) is False
    assert SecretsManager.resolve(ref, actor="unit_test") is None

    monkeypatch.setenv("SECRET_REF_KITE_API_KEY", "ephemeral_test_value")
    assert SecretsManager.exists(ref) is True
    assert SecretsManager.resolve(ref, actor="unit_test") == "ephemeral_test_value"

    with pytest.raises(ValueError, match="Invalid secret URI"):
        SecretReference("invalid://uri")

    assert ROLE_HIERARCHY[UserRole.ADMIN] > ROLE_HIERARCHY[UserRole.OPERATOR] > ROLE_HIERARCHY[UserRole.READ_ONLY]


@pytest.mark.unit
@pytest.mark.validation
def test_breach_detection_operators_utilization_and_invalid_operator():
    assert evaluate_boundary_violation(Decimal("10.1"), Decimal("10.0"), OP_GREATER_THAN) is True
    assert evaluate_boundary_violation(Decimal("10.0"), Decimal("10.0"), OP_GREATER_THAN) is False
    assert evaluate_boundary_violation(Decimal("15"), Decimal("5"), OP_OUTSIDE_RANGE, Decimal("10")) is True
    assert evaluate_boundary_violation(Decimal("7"), Decimal("5"), OP_INSIDE_RANGE, Decimal("10")) is True

    util, mag, excess = calculate_utilization_and_magnitude(Decimal("120"), Decimal("100"), THRESHOLD_TYPE_MAX)
    assert_decimal_equal(util, Decimal("1.2000"))
    assert_decimal_equal(mag, Decimal("20.0000"))
    assert_decimal_equal(excess, Decimal("20.0000"))

    with pytest.raises(ValueError, match="Unsupported comparison operator"):
        evaluate_boundary_violation(Decimal("1"), Decimal("2"), "INVALID_OP")


@pytest.mark.unit
@pytest.mark.calculation
def test_risk_alerts_proximity_hysteresis_and_dedup_key():
    assert_decimal_equal(calculate_threshold_proximity(Decimal("80"), Decimal("100")), Decimal("80.00"))
    assert_decimal_equal(calculate_relative_var_pct(Decimal("50000"), Decimal("1000000")), Decimal("5.00"))
    delta, delta_pct = calculate_volatility_change(Decimal("0.22"), Decimal("0.20"))
    assert_decimal_equal(delta, Decimal("0.0200"))
    assert_decimal_equal(delta_pct, Decimal("10.00"))
    assert_decimal_equal(calculate_drawdown_magnitude(Decimal("-0.125")), Decimal("0.1250"))

    # Hysteresis lifecycle: NORMAL -> APPROACHING -> WARNING -> CRITICAL -> RECOVERING -> RECOVERED
    s1, c1 = evaluate_threshold_state(Decimal("85"), Decimal("100"), Decimal("120"), current_state="NORMAL")
    assert s1 == "APPROACHING" and c1 is True
    s2, _ = evaluate_threshold_state(Decimal("125"), Decimal("100"), Decimal("120"), current_state="WARNING")
    assert s2 == "CRITICAL"
    s3, _ = evaluate_threshold_state(Decimal("95"), Decimal("100"), Decimal("120"), recovery_threshold=Decimal("90"), current_state="CRITICAL")
    assert s3 == "RECOVERING"
    s4, _ = evaluate_threshold_state(Decimal("88"), Decimal("100"), Decimal("120"), recovery_threshold=Decimal("90"), current_state="RECOVERING")
    # From CRITICAL/WARNING below recovery_threshold -> RECOVERED
    s5, _ = evaluate_threshold_state(Decimal("88"), Decimal("100"), Decimal("120"), recovery_threshold=Decimal("90"), current_state="CRITICAL")
    assert s5 == "RECOVERED"

    assert build_deduplication_key("var_breach", "PORT_1", "VAR_99") == "VAR_BREACH:PORT_1:VAR_99:NONE"
