import math
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from hypothesis import given, settings, strategies as st
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from backend.app.core.database import Base
from backend.app.modules.derivatives_risk.greeks_math import compute_bsm_greeks
from backend.app.modules.infrastructure_platform.testing_infrastructure.reference.math_reference import (
    FinancialMathReference,
)
from backend.app.modules.quality_validation.registry_and_golden import (
    TestValidationRegistryService,
)
from backend.app.modules.quality_validation.verification_and_shadow import (
    ValidationAndShadowService,
)


@pytest.fixture
async def db_session():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session
    await engine.dispose()


def _independent_bsm_call_price(s: float, k: float, t: float, r: float, q: float, sigma: float) -> float:
    """Independent analytical BSM call price via error-function CDF (separate from scipy.stats.norm)."""
    def _cdf(x: float) -> float:
        return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

    d1 = (math.log(s / k) + (r - q + 0.5 * sigma * sigma) * t) / (sigma * math.sqrt(t))
    d2 = d1 - sigma * math.sqrt(t)
    return s * math.exp(-q * t) * _cdf(d1) - k * math.exp(-r * t) * _cdf(d2)


def test_bsm_greeks_put_call_parity_finite_diff_and_edge_cases():
    s, k, t, r, q, sigma = 105.0, 100.0, 0.5, 0.04, 0.01, 0.25

    call_res = compute_bsm_greeks(s, k, t, r, sigma, "CALL", dividend_yield=q)
    put_res = compute_bsm_greeks(s, k, t, r, sigma, "PUT", dividend_yield=q)

    # 1. Metamorphic Put-Call Parity: C - P == S*e^(-qT) - K*e^(-rT)
    parity_lhs = call_res["unit_price"] - put_res["unit_price"]
    parity_rhs = s * math.exp(-q * t) - k * math.exp(-r * t)
    assert abs(parity_lhs - parity_rhs) < 1e-10

    # 2. Independent Finite-Difference Greeks Verification (using independent erf-based pricer)
    ds = 1e-4 * s
    dv = 1e-4
    c_up = _independent_bsm_call_price(s + ds, k, t, r, q, sigma)
    c_dn = _independent_bsm_call_price(s - ds, k, t, r, q, sigma)
    c_mid = _independent_bsm_call_price(s, k, t, r, q, sigma)
    fd_delta = (c_up - c_dn) / (2.0 * ds)
    fd_gamma = (c_up - 2.0 * c_mid + c_dn) / (ds ** 2)

    v_up = _independent_bsm_call_price(s, k, t, r, q, sigma + dv)
    v_dn = _independent_bsm_call_price(s, k, t, r, q, sigma - dv)
    fd_vega = (v_up - v_dn) / (2.0 * dv)

    assert abs(call_res["unit_price"] - c_mid) < 1e-10
    assert abs(call_res["delta"] - fd_delta) < 1e-6
    assert abs(call_res["gamma"] - fd_gamma) < 1e-5
    # compute_bsm_greeks reports vega per 1% (0.01) volatility move
    assert abs(call_res["vega"] - fd_vega * 0.01) < 1e-5

    # 3. Expiry boundary & invalid input guards
    exp_res = compute_bsm_greeks(s, k, 0.0, r, sigma, "CALL")
    assert exp_res["at_expiry"] is True
    assert exp_res["unit_price"] == pytest.approx(5.0)

    with pytest.raises(ValueError):
        compute_bsm_greeks(-10.0, k, t, r, sigma, "CALL")
    with pytest.raises(ValueError):
        compute_bsm_greeks(s, k, t, r, sigma, "STRADDLE")


@given(
    values=st.lists(
        st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False),
        min_size=1,
        max_size=15,
    ),
    scale=st.floats(min_value=0.1, max_value=10.0, allow_nan=False, allow_infinity=False),
)
@settings(max_examples=25)
def test_property_exposure_scaling_and_order_independence(values, scale):
    positions = [{"market_value": Decimal(str(round(v, 4)))} for v in values]
    scaled_positions = [{"market_value": Decimal(str(round(v * scale, 4)))} for v in values]
    reversed_positions = list(reversed(positions))

    base = FinancialMathReference.calculate_gross_and_net_exposure(positions)
    rev = FinancialMathReference.calculate_gross_and_net_exposure(reversed_positions)
    scaled = FinancialMathReference.calculate_gross_and_net_exposure(scaled_positions)

    # Order independence
    assert abs(float(base["gross_exposure"]) - float(rev["gross_exposure"])) < 1e-6
    assert abs(float(base["net_exposure"]) - float(rev["net_exposure"])) < 1e-6

    # Non-negativity of gross exposure and linear scaling invariance
    assert float(base["gross_exposure"]) >= abs(float(base["net_exposure"])) - 1e-6
    assert abs(float(scaled["gross_exposure"]) - float(base["gross_exposure"]) * scale) < 1e-1


@pytest.mark.asyncio
async def test_golden_portfolio_immutability_and_independent_valuation(db_session):
    await TestValidationRegistryService.register_test_case(
        db_session,
        test_name="BSM Put-Call Parity & FD Greeks",
        category="INDEPENDENT_VALUATION",
        owning_module="M14",
        calculation_name="compute_bsm_greeks",
        tolerance_type="ABSOLUTE",
        tolerance_value=1e-6,
    )

    fixture = await TestValidationRegistryService.create_reference_portfolio(
        db_session,
        portfolio_code="REF_PORT_A",
        category="LONG_ONLY",
        reporting_currency="USD",
        inputs_payload={"positions": [{"symbol": "AAPL", "qty": 100, "price": 200.0}]},
        expected_outputs={"nav": 20000.0, "gross_exposure": 20000.0},
        version=1,
        approved_by="model-validator",
    )
    assert len(fixture.dataset_checksum) == 64

    # Silent update to frozen golden dataset must be blocked
    with pytest.raises(ValueError, match="freeze-locked"):
        await TestValidationRegistryService.update_golden_outputs(
            db_session,
            portfolio_code="REF_PORT_A",
            version=1,
            new_expected_outputs={"nav": 21000.0},
        )

    now = datetime.now(timezone.utc)
    # Reject incompatible timestamp comparison
    with pytest.raises(ValueError, match="timestamp"):
        await ValidationAndShadowService.verify_independent_valuation(
            db_session,
            instrument_id="AAPL-OPT-100C",
            production_model="BSM_M14",
            reference_method="ERF_ANALYTICAL_M29",
            production_currency="USD",
            reference_currency="USD",
            production_timestamp=now,
            reference_timestamp=now + timedelta(minutes=5),
            production_value=10.50,
            reference_value=10.50,
        )

    ind_price = _independent_bsm_call_price(105.0, 100.0, 0.5, 0.04, 0.01, 0.25)
    prod_price = compute_bsm_greeks(105.0, 100.0, 0.5, 0.04, 0.25, "CALL", dividend_yield=0.01)["unit_price"]
    check = await ValidationAndShadowService.verify_independent_valuation(
        db_session,
        instrument_id="OPT-CALL-105",
        production_model="BSM_M14",
        reference_method="ERF_ANALYTICAL_M29",
        production_currency="USD",
        reference_currency="USD",
        production_timestamp=now,
        reference_timestamp=now,
        production_value=prod_price,
        reference_value=ind_price,
        tolerance=1e-6,
    )
    assert check.classification == "WITHIN_TOLERANCE"


@pytest.mark.asyncio
async def test_reconciliation_mutation_killing_and_shadow_run_isolation(db_session):
    # 1. Reconciliation break preservation
    recon = await ValidationAndShadowService.record_reconciliation(
        db_session,
        recon_type="NAV",
        source_a="M08_ACCOUNTING_LEDGER",
        source_b="CUSTODIAN_FEED",
        value_a=1_000_000.0,
        value_b=999_500.0,
        tolerance=10.0,
    )
    assert recon.status == "BREAK_UNRESOLVED"
    assert recon.difference == 500.0

    # 2. Mutation testing on net exposure calculation (kills arithmetic/sign mutants)
    def _killed_check(fn) -> bool:
        sample = [{"market_value": Decimal("100")}, {"market_value": Decimal("-40")}]
        try:
            res = fn(sample)
            return abs(float(res["net_exposure"]) - 60.0) > 1e-6
        except Exception:
            return True

    mutants = [
        lambda pos: {"net_exposure": sum(abs(p["market_value"]) for p in pos)},  # Mutant 1: abs instead of signed sum
        lambda pos: {"net_exposure": -sum(p["market_value"] for p in pos)},      # Mutant 2: sign flip
        lambda pos: {"net_exposure": sum(p["market_value"] for p in pos) * Decimal("100")},  # Mutant 3: scaling error
    ]
    killed = sum(1 for m in mutants if _killed_check(m))
    assert killed == len(mutants)

    mut_run = await ValidationAndShadowService.record_mutation_run(
        db_session,
        target_module="M11",
        target_function="calculate_gross_and_net_exposure",
        total_mutants=len(mutants),
        killed_mutants=killed,
    )
    assert mut_run.mutation_score_pct == 100.0

    # 3. Isolated Production Shadow Run
    shadow = await ValidationAndShadowService.execute_shadow_comparison(
        db_session,
        mode="VALUATION",
        candidate_version="v2.1-candidate",
        production_version="v2.0-prod",
        input_snapshot_id="SNAP_20261213",
        production_output={"nav": 1_000_000.0, "var_99": 42_500.0},
        candidate_output={"nav": 1_000_000.0, "var_99": 42_500.0},
    )
    assert shadow.is_non_production is True
    assert shadow.approved_for_promotion is False
    assert shadow.discrepancy_class == "EXACT_MATCH"
