"""Independent Known-Answer & Integration Tests for M14, M16, M20, M21 Risk Framework."""
import math
from datetime import date
from decimal import Decimal
import pytest
import pytest_asyncio
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.app.core.database import Base
import backend.app.modules.risk_governance.parameters.models  # noqa: F401
import backend.app.modules.risk_governance.validation.models  # noqa: F401
import backend.app.modules.derivatives_risk.models  # noqa: F401
import backend.app.modules.credit_counterparty_risk.models  # noqa: F401

from backend.app.modules.credit_counterparty_risk.models import CounterpartyType
from backend.app.modules.credit_counterparty_risk.schemas import (
    CollateralCreate,
    CounterpartyCreate,
    CounterpartyExposureRequest,
    CreditEclRequest,
    NettingSetCreate,
)
from backend.app.modules.credit_counterparty_risk.service import CreditCounterpartyService
from backend.app.modules.derivatives_risk.greeks_math import (
    compute_bsm_greeks,
    evaluate_nonlinear_repricing,
)
from backend.app.modules.derivatives_risk.models import MarginSource
from backend.app.modules.derivatives_risk.schemas import (
    GreeksCalculationRequest,
    MarginRequirementCreate,
    MarginStressRequest,
)
from backend.app.modules.derivatives_risk.service import DerivativesRiskService
from backend.app.modules.risk_governance.integrated_risk.service import IntegratedRiskService
from backend.app.modules.risk_governance.parameters.schemas import RiskParameterConfigCreate
from backend.app.modules.risk_governance.parameters.service import RiskParameterService
from backend.app.modules.risk_governance.validation.backtest_math import (
    compute_var_backtest_statistics,
)
from backend.app.modules.risk_governance.validation.schemas import (
    MethodologyDocCreate,
    ModelValidationCreate,
    VarBacktestRequest,
)
from backend.app.modules.risk_governance.validation.service import RiskValidationService


@pytest_asyncio.fixture
async def db_session() -> AsyncSession:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with session_maker() as session:
        yield session
    await engine.dispose()


@pytest.mark.asyncio
async def test_m20_parameter_governance_and_scaling_rule(db_session: AsyncSession):
    with pytest.raises(ValidationError):
        RiskParameterConfigCreate(
            portfolio_scope="PORT_1",
            methodology="PARAMETRIC_VAR",
            confidence_level=Decimal("0.99"),
            holding_horizon_days=10,
            lookback_observations=252,
            allow_sqrt_t_scaling=True,
            scaling_justification=None,
            effective_date=date(2026, 6, 1),
        )

    v1 = await RiskParameterService.create_or_version_config(
        db_session,
        RiskParameterConfigCreate(
            portfolio_scope="PORT_1",
            methodology="HISTORICAL_VAR",
            confidence_level=Decimal("0.95"),
            holding_horizon_days=1,
            lookback_observations=252,
            effective_date=date(2026, 6, 1),
        ),
    )
    assert v1.version == 1
    assert v1.is_active is True

    v2 = await RiskParameterService.create_or_version_config(
        db_session,
        RiskParameterConfigCreate(
            config_family_id=v1.config_family_id,
            portfolio_scope="PORT_1",
            methodology="HISTORICAL_VAR",
            confidence_level=Decimal("0.99"),
            holding_horizon_days=10,
            lookback_observations=500,
            effective_date=date(2026, 6, 2),
            change_reason="Upgrade to 99% 10-day horizon",
        ),
    )
    assert v2.version == 2
    assert v2.is_active is True
    await db_session.refresh(v1)
    assert v1.is_active is False


def test_m21_kupiec_and_christoffersen_known_answer():
    # 100 observations, 95% confidence -> expected p=0.05 (5 exceptions)
    # Construct 10 exceptions with 2 consecutive clusters (indices 10,11 and 50,51,52)
    predicted = [100.0] * 100
    realized = [50.0] * 100
    for idx in [10, 11, 25, 40, 50, 51, 52, 70, 85, 95]:
        realized[idx] = 120.0

    stats = compute_var_backtest_statistics(predicted, realized, confidence_level=0.95)
    assert stats["exception_count"] == 10
    assert stats["max_consecutive_exceptions"] == 3
    assert stats["transitions"] == {"n00": 82, "n01": 7, "n10": 7, "n11": 3}

    # Independent hand-calculated Kupiec LR_pof for N=100, x=10, p=0.05:
    expected_lr_pof = -2.0 * (
        (90 * math.log(0.95) + 10 * math.log(0.05))
        - (90 * math.log(0.90) + 10 * math.log(0.10))
    )
    assert abs(stats["kupiec_lr_pof"] - expected_lr_pof) < 1e-9
    assert abs(stats["conditional_coverage_lr_cc"] - (stats["kupiec_lr_pof"] + stats["christoffersen_lr_ind"])) < 1e-9


def test_m14_greeks_finite_difference_and_put_call_parity():
    s, k, t, r, q, vol = 100.0, 105.0, 0.5, 0.05, 0.01, 0.25
    call = compute_bsm_greeks(s, k, t, r, vol, "CALL", dividend_yield=q)
    put = compute_bsm_greeks(s, k, t, r, vol, "PUT", dividend_yield=q)

    # Put-Call Parity: C - P = S * exp(-qT) - K * exp(-rT)
    lhs = call["unit_price"] - put["unit_price"]
    rhs = s * math.exp(-q * t) - k * math.exp(-r * t)
    assert abs(lhs - rhs) < 1e-8

    # Independent central finite-difference verification of Delta and Gamma
    eps_s = 1e-4
    c_up = compute_bsm_greeks(s + eps_s, k, t, r, vol, "CALL", dividend_yield=q)["unit_price"]
    c_dn = compute_bsm_greeks(s - eps_s, k, t, r, vol, "CALL", dividend_yield=q)["unit_price"]
    fd_delta = (c_up - c_dn) / (2 * eps_s)
    fd_gamma = (c_up - 2 * call["unit_price"] + c_dn) / (eps_s ** 2)
    assert abs(call["delta"] - fd_delta) < 1e-5
    assert abs(call["gamma"] - fd_gamma) < 1e-4

    # Independent finite-difference verification of Vega (per 1% vol)
    eps_v = 1e-4
    v_up = compute_bsm_greeks(s, k, t, r, vol + eps_v, "CALL", dividend_yield=q)["unit_price"]
    v_dn = compute_bsm_greeks(s, k, t, r, vol - eps_v, "CALL", dividend_yield=q)["unit_price"]
    fd_vega_1pct = ((v_up - v_dn) / (2 * eps_v)) * 0.01
    assert abs(call["vega"] - fd_vega_1pct) < 1e-5

    # Nonlinear repricing under large +20% spot shock
    nl = evaluate_nonlinear_repricing(s, k, t, r, vol, "CALL", spot_shock_pct=0.20, dividend_yield=q)
    assert nl["linear_approximation_unreliable"] is True
    assert nl["recommended_method"] == "FULL_REPRICING"


@pytest.mark.asyncio
async def test_m16_netting_collateral_ecl_and_integrated_risk(db_session: AsyncSession):
    cp = await CreditCounterpartyService.create_counterparty(
        db_session,
        CounterpartyCreate(
            legal_name="Prime Broker Alpha",
            counterparty_type=CounterpartyType.PRIME_BROKER,
            exposure_limit=Decimal("50000"),
        ),
    )
    ns_unenforceable = await CreditCounterpartyService.create_netting_set(
        db_session,
        NettingSetCreate(
            counterparty_id=cp.counterparty_id,
            agreement_type="DRAFT_ISDA",
            is_legally_enforceable=False,
        ),
    )
    ns_enforceable = await CreditCounterpartyService.create_netting_set(
        db_session,
        NettingSetCreate(
            counterparty_id=cp.counterparty_id,
            agreement_type="ISDA_CSA",
            is_legally_enforceable=True,
            agreement_scope="All OTC equity derivatives under NY law",
        ),
    )
    await CreditCounterpartyService.record_collateral(
        db_session,
        CollateralCreate(
            counterparty_id=cp.counterparty_id,
            gross_value=Decimal("20000"),
            haircut_pct=Decimal("10"),  # effective = 18,000
        ),
    )

    # Without legal enforceability, negative MtM (-60,000) MUST NOT offset positive MtM (+100,000)
    exp_no_net = await CreditCounterpartyService.calculate_counterparty_exposure(
        db_session,
        CounterpartyExposureRequest(
            portfolio_id="PORT_1",
            counterparty_id=cp.counterparty_id,
            netting_set_id=ns_unenforceable.netting_set_id,
            position_mtms=[Decimal("100000"), Decimal("-60000")],
        ),
    )
    assert exp_no_net.netting_applied is False
    assert exp_no_net.netted_exposure == Decimal("100000")
    assert exp_no_net.net_collateralized_exposure == Decimal("82000")
    assert exp_no_net.limit_breached is True

    # With legally enforceable NettingSet, netted = 40,000; minus 18,000 collateral = 22,000
    exp_net = await CreditCounterpartyService.calculate_counterparty_exposure(
        db_session,
        CounterpartyExposureRequest(
            portfolio_id="PORT_1",
            counterparty_id=cp.counterparty_id,
            netting_set_id=ns_enforceable.netting_set_id,
            position_mtms=[Decimal("100000"), Decimal("-60000")],
            pfe_addon_pct=Decimal("5"),
        ),
    )
    assert exp_net.netting_applied is True
    assert exp_net.netted_exposure == Decimal("40000")
    assert exp_net.net_collateralized_exposure == Decimal("22000")

    # Simplified ECL = 0.02 * 0.45 * 100000 = 900.0000 (when discount_rate=0)
    ecl = await CreditCounterpartyService.calculate_credit_ecl(
        db_session,
        CreditEclRequest(
            portfolio_id="PORT_1",
            pd=Decimal("0.02"),
            lgd=Decimal("0.45"),
            ead=Decimal("100000"),
        ),
    )
    assert ecl.expected_credit_loss == Decimal("900.0000")

    # Record Greeks, Margin, Backtest, Methodology & Validation, then query Integrated Risk
    await DerivativesRiskService.calculate_and_store_greeks(
        db_session,
        GreeksCalculationRequest(
            portfolio_id="PORT_1",
            instrument_id="OPT_1",
            spot=100.0,
            strike=100.0,
            time_to_expiry_years=0.25,
            risk_free_rate=0.05,
            implied_vol=0.20,
            option_type="CALL",
            quantity=10.0,
            contract_multiplier=100.0,
        ),
    )
    await DerivativesRiskService.record_margin(
        db_session,
        MarginRequirementCreate(
            portfolio_id="PORT_1",
            margin_source=MarginSource.BROKER_REPORTED,
            provider_or_exchange="NSE_CLEARING",
            initial_margin=Decimal("50000"),
            maintenance_margin=Decimal("40000"),
            posted_collateral=Decimal("75000"),
        ),
    )
    stress_m = DerivativesRiskService.simulate_margin_stress(
        MarginStressRequest(
            portfolio_id="PORT_1",
            base_initial_margin=Decimal("50000"),
            posted_collateral=Decimal("75000"),
            spot_shock_pct=0.20,
            vol_shock_pct=0.50,
        )
    )
    assert stress_m["is_simulated_estimate"] is True
    assert stress_m["is_actual_margin_call"] is False

    await RiskValidationService.publish_methodology(
        db_session,
        MethodologyDocCreate(
            methodology_code="HIST_VAR",
            methodology_name="Historical Simulation VaR",
            purpose="Measure portfolio tail loss",
            risk_measured="Market Risk",
            mathematical_definition="VaR_alpha = Q_alpha(L)",
            formula="Q_alpha(-P&L)",
            estimation_process="Empirical quantile of historical loss distribution",
            confidence_level_treatment="95%, 99%",
            holding_period_treatment="1d, 10d",
            lookback_configuration="252 trading days",
            distribution_assumptions="Non-parametric empirical",
            missing_data_treatment="Fail closed if below minimum observations",
            parameter_estimation="Historical return series",
            portfolio_valuation_requirements="Full or return-based",
            numerical_implementation="NumPy linear quantile",
            validation_methodology="Kupiec POF + Christoffersen",
            backtesting_requirements="Daily 250-day window",
        ),
    )
    await RiskValidationService.run_var_backtest(
        db_session,
        VarBacktestRequest(
            portfolio_id="PORT_1",
            methodology_code="HIST_VAR",
            confidence_level=Decimal("0.95"),
            predicted_var=[100.0] * 20,
            realized_losses=[50.0] * 19 + [120.0],
        ),
    )
    await RiskValidationService.record_validation(
        db_session,
        ModelValidationCreate(
            methodology_code="PARAMETRIC_VAR",
            model_version="1.0",
            passed=True,
            discrepancy_detected=True,
        ),
    )

    integrated = await IntegratedRiskService.get_integrated_risk(db_session, "PORT_1")
    assert integrated.derivatives_and_margin["actual_external_margin"]["source"] == "BROKER_REPORTED"
    assert len(integrated.discrepancies) == 1
