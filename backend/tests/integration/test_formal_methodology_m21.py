import pytest
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from backend.app.core.database import Base
from backend.app.modules.risk_governance.methodologies.service import (
    FormalMethodologyService,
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


@pytest.mark.asyncio
async def test_methodology_completeness_sod_immutability_and_eligibility(db_session):
    # 1. Incomplete specification cannot be submitted for independent review
    await FormalMethodologyService.register_methodology_and_draft(
        db_session,
        methodology_id="METH_INCOMPLETE",
        metric_id="incomplete_metric",
        metric_name="Incomplete Metric",
        category="MARKET_RISK",
        owning_module="M12",
        owner="quant-alice",
        intended_use="Risk measurement",
        prohibited_use="Accounting",
        version_number="1.0.0",
        business_definition="Draft metric",
        formula_latex="",
        variable_definitions={},
        input_specification={},
        output_specification={},
        unit_conventions={},
        sign_convention="LOSS_POSITIVE",
        assumptions=[],
        limitations=[],
        implementation_ref="",
        test_suite_ref="",
        author="quant-alice",
    )
    with pytest.raises(ValueError, match="incomplete"):
        await FormalMethodologyService.submit_for_review(db_session, "METH_INCOMPLETE", "1.0.0")

    # 2. Complete specification for Historical VaR
    spec = await FormalMethodologyService.register_methodology_and_draft(
        db_session,
        methodology_id="METH_HIST_VAR_V2",
        metric_id="var_99_1d",
        metric_name="Historical Simulation VaR (99%, 1D)",
        category="MARKET_RISK",
        owning_module="M12",
        owner="quant-alice",
        intended_use="Daily portfolio market risk monitoring",
        prohibited_use="Maximum possible loss guarantee",
        version_number="2.0.0",
        business_definition="99% 1-day portfolio loss quantile over 252 trading days.",
        formula_latex=r"\text{VaR}_{\alpha}(L) = Q_{\alpha}(L)",
        variable_definitions={"L": "1-day portfolio loss", "alpha": "Confidence level (0.99)"},
        input_specification={"returns": "252 daily log/simple returns"},
        output_specification={"unit": "CURRENCY", "sign": "LOSS_POSITIVE"},
        unit_conventions={"alpha": "DECIMAL", "horizon": "TRADING_DAYS"},
        sign_convention="LOSS_POSITIVE",
        assumptions=["Historical shocks reflect near-term joint return distribution"],
        limitations=["Non-subadditive across portfolios; slow to react to regime shifts"],
        implementation_ref="backend/app/modules/market_risk/value_at_risk/",
        test_suite_ref="backend/tests/integration/test_quantitative_risk_framework.py",
        author="quant-alice",
        downstream_dependencies=["es_99_1d", "risk_limit_utilization"],
    )
    assert len(spec.document_checksum) == 64

    submitted = await FormalMethodologyService.submit_for_review(
        db_session, "METH_HIST_VAR_V2", "2.0.0"
    )
    assert submitted.status == "UNDER_INDEPENDENT_REVIEW"

    # 3. Separation of duties: author cannot perform independent review
    with pytest.raises(ValueError, match="Separation of duties"):
        await FormalMethodologyService.record_independent_review(
            db_session,
            methodology_id="METH_HIST_VAR_V2",
            version_number="2.0.0",
            reviewer_id="quant-alice",
            reference_method="Independent NumPy percentile check",
            outcome="PASS",
        )

    # Cannot approve before independent review
    with pytest.raises(ValueError, match="independent implementation review"):
        await FormalMethodologyService.approve_methodology_version(
            db_session,
            methodology_id="METH_HIST_VAR_V2",
            version_number="2.0.0",
            approver_id="cro-carol",
        )

    await FormalMethodologyService.record_independent_review(
        db_session,
        methodology_id="METH_HIST_VAR_V2",
        version_number="2.0.0",
        reviewer_id="validator-bob",
        reference_method="Independent NumPy percentile check",
        outcome="PASS",
    )

    # Approver cannot be author or reviewer
    with pytest.raises(ValueError, match="Separation of duties"):
        await FormalMethodologyService.approve_methodology_version(
            db_session,
            methodology_id="METH_HIST_VAR_V2",
            version_number="2.0.0",
            approver_id="validator-bob",
        )

    approved = await FormalMethodologyService.approve_methodology_version(
        db_session,
        methodology_id="METH_HIST_VAR_V2",
        version_number="2.0.0",
        approver_id="cro-carol",
    )
    assert approved.status == "APPROVED"

    # 4. Approved version is immutable
    with pytest.raises(ValueError, match="Immutable"):
        await FormalMethodologyService.update_draft_formula(
            db_session, "METH_HIST_VAR_V2", "2.0.0", "L * 2"
        )

    # 5. Calculation eligibility checks
    prod_ok = await FormalMethodologyService.validate_calculation_eligibility(
        db_session, "METH_HIST_VAR_V2", "2.0.0", production_mode=True
    )
    assert prod_ok["eligible"] is True

    # Research-only methodology blocked in production
    await FormalMethodologyService.register_methodology_and_draft(
        db_session,
        methodology_id="METH_EXPERIMENTAL_CVA",
        metric_id="exp_cva",
        metric_name="Experimental CVA",
        category="CREDIT_RISK",
        owning_module="M16",
        owner="quant-alice",
        intended_use="Research",
        prohibited_use="Production reporting",
        version_number="0.1.0",
        business_definition="Experimental CVA",
        formula_latex="CVA = LGD * EE",
        variable_definitions={"LGD": "Loss given default", "EE": "Expected exposure"},
        input_specification={},
        output_specification={},
        unit_conventions={},
        sign_convention="LOSS_POSITIVE",
        assumptions=["Constant LGD"],
        limitations=["Research prototype only"],
        implementation_ref="m16/experimental",
        test_suite_ref="tests/m16",
        author="quant-alice",
        use_classification="RESEARCH_ONLY",
    )
    await FormalMethodologyService.submit_for_review(db_session, "METH_EXPERIMENTAL_CVA", "0.1.0")
    await FormalMethodologyService.record_independent_review(
        db_session, "METH_EXPERIMENTAL_CVA", "0.1.0", "validator-bob", "Independent check", "PASS"
    )
    await FormalMethodologyService.approve_methodology_version(
        db_session, "METH_EXPERIMENTAL_CVA", "0.1.0", "cro-carol"
    )

    blocked_prod = await FormalMethodologyService.validate_calculation_eligibility(
        db_session, "METH_EXPERIMENTAL_CVA", "0.1.0", production_mode=True
    )
    assert blocked_prod["eligible"] is False
    allowed_research = await FormalMethodologyService.validate_calculation_eligibility(
        db_session, "METH_EXPERIMENTAL_CVA", "0.1.0", production_mode=False
    )
    assert allowed_research["eligible"] is True
