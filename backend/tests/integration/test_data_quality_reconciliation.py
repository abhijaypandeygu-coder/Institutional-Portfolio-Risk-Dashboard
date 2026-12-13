"""Comprehensive Tests for M03 Data Quality, Sequence, Source Authority, Reconciliation & Overrides."""
from datetime import date
from decimal import Decimal
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.app.core.database import Base
import backend.app.modules.market_data_quality.rule_registry.models  # noqa: F401
import backend.app.modules.market_data_quality.source_authority.models  # noqa: F401
import backend.app.modules.market_data_quality.reconciliation.models  # noqa: F401
import backend.app.modules.market_data_quality.overrides.models  # noqa: F401

from backend.app.modules.market_data_quality.overrides.models import OverrideStatus
from backend.app.modules.market_data_quality.overrides.schemas import (
    DataOverrideCreate,
    OverrideActionRequest,
)
from backend.app.modules.market_data_quality.overrides.service import DataOverrideService
from backend.app.modules.market_data_quality.reconciliation.schemas import (
    CashReconcileRequest,
    CorporateActionSourceTerm,
    CorporateActionValidateRequest,
    NavComponentBridge,
    NavReconcileRequest,
    PositionItem,
    PositionReconcileRequest,
    TradeItem,
    TradeReconcileRequest,
)
from backend.app.modules.market_data_quality.reconciliation.service import (
    ReconciliationService,
)
from backend.app.modules.market_data_quality.rule_registry.models import (
    EligibilityStatus,
    RuleSeverity,
)
from backend.app.modules.market_data_quality.rule_registry.schemas import (
    DataQualityRuleCreate,
    EligibilityEvaluateRequest,
)
from backend.app.modules.market_data_quality.rule_registry.service import RuleRegistryService
from backend.app.modules.market_data_quality.sequence_completeness.validator import (
    assess_dataset_completeness,
    validate_sequence_stream,
)
from backend.app.modules.market_data_quality.source_authority.schemas import (
    CandidateObservation,
    ResolveSourceRequest,
    SourceAuthorityCreate,
)
from backend.app.modules.market_data_quality.source_authority.service import (
    SourceAuthorityService,
)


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
async def test_rule_registry_and_hard_fail_eligibility(db_session: AsyncSession):
    v1 = await RuleRegistryService.upsert_rule(
        db_session,
        DataQualityRuleCreate(
            rule_code="PRICE_POS",
            rule_name="Positive Equity Price",
            rule_category="RANGE_VALIDATION",
            dataset_name="EQUITY_PRICES",
            severity=RuleSeverity.CRITICAL,
            description="Price must be > 0",
            threshold_value=Decimal("0"),
            effective_date=date(2026, 1, 1),
        ),
    )
    v2 = await RuleRegistryService.upsert_rule(
        db_session,
        DataQualityRuleCreate(
            rule_code="PRICE_POS",
            rule_name="Positive Equity Price v2",
            rule_category="RANGE_VALIDATION",
            dataset_name="EQUITY_PRICES",
            severity=RuleSeverity.CRITICAL,
            description="Price must be > 0 (updated)",
            threshold_value=Decimal("0.01"),
            effective_date=date(2026, 6, 1),
        ),
    )
    assert v1.version_number == 1 and v2.version_number == 2

    # High aggregate score (98) MUST NOT hide critical_hard_fail
    elig = await RuleRegistryService.evaluate_eligibility(
        db_session,
        EligibilityEvaluateRequest(
            dataset_name="EQUITY_PRICES",
            target_scope="PORT_1",
            use_case="EOD_VALUATION",
            aggregate_score=Decimal("98.0"),
            critical_hard_fail=True,
        ),
    )
    assert elig.eligibility_status == EligibilityStatus.BLOCKED.value


def test_sequence_integrity_and_completeness():
    seq_ok = validate_sequence_stream([1, 2, 3, 4], scope_type="CHANNEL")
    assert seq_ok["is_continuous"] is True
    assert seq_ok["book_state_reliable"] is True

    seq_gap = validate_sequence_stream([1, 2, 5, 5], scope_type="CHANNEL")
    assert seq_gap["is_continuous"] is False
    assert seq_gap["book_state_reliable"] is False
    assert seq_gap["gaps"] == [{"expected": 3, "received": 5, "missing_count": 2}]
    assert seq_gap["duplicates"] == [5]

    comp = assess_dataset_completeness(
        expected_records=100,
        received_records=100,
        valid_records=100,
        rejected_records=0,
        quarantined_records=0,
        economically_valid_records=88,
    )
    assert comp["record_coverage_pct"] == 100.0
    assert comp["economic_correctness_pct"] == 88.0
    assert comp["completeness_vs_economic_gap_pct"] == 12.0


@pytest.mark.asyncio
async def test_source_authority_and_conflict_detection(db_session: AsyncSession):
    await SourceAuthorityService.register_authority(
        db_session,
        SourceAuthorityCreate(
            dataset_name="EQUITY_PRICES",
            field_name="close",
            primary_provider="UPSTOX",
            fallback_providers=["ALPHA_VANTAGE", "HIST_REF"],
            allow_historical_fallback=False,
            conflict_tolerance_pct=Decimal("0.5"),
            effective_date=date(2026, 1, 1),
        ),
    )

    # Primary stale, secondary valid -> selects secondary; also logs conflict (>0.5%)
    res = await SourceAuthorityService.resolve_observation(
        db_session,
        ResolveSourceRequest(
            dataset_name="EQUITY_PRICES",
            field_name="close",
            instrument_id="RELIANCE",
            require_realtime=True,
            observations=[
                CandidateObservation(provider="UPSTOX", value=Decimal("2500"), currency="INR", is_stale=True),
                CandidateObservation(provider="ALPHA_VANTAGE", value=Decimal("2520"), currency="INR"),
                CandidateObservation(provider="HIST_REF", value=Decimal("2400"), currency="INR", is_historical_reference=True),
            ],
        ),
    )
    assert res["status"] == "SELECTED"
    assert res["selected_provider"] == "ALPHA_VANTAGE"
    assert res["conflict_detected"] is True

    # Only historical reference left when require_realtime=True -> UNAVAILABLE
    res_unavail = await SourceAuthorityService.resolve_observation(
        db_session,
        ResolveSourceRequest(
            dataset_name="EQUITY_PRICES",
            field_name="close",
            require_realtime=True,
            observations=[
                CandidateObservation(provider="HIST_REF", value=Decimal("2400"), currency="INR", is_historical_reference=True),
            ],
        ),
    )
    assert res_unavail["status"] == "UNAVAILABLE"


@pytest.mark.asyncio
async def test_reconciliation_position_cash_trade_nav_ca(db_session: AsyncSession):
    pos_rec = await ReconciliationService.reconcile_positions(
        db_session,
        PositionReconcileRequest(
            portfolio_id="PORT_1",
            external_source="PRIME_BROKER",
            effective_date=date(2026, 6, 1),
            internal_positions=[
                PositionItem(instrument_id="AAPL", currency="USD", quantity=Decimal("100")),
                PositionItem(instrument_id="MSFT", currency="USD", quantity=Decimal("50")),
            ],
            external_positions=[
                PositionItem(instrument_id="AAPL", currency="USD", quantity=Decimal("100")),
                PositionItem(instrument_id="MSFT", currency="USD", quantity=Decimal("-50")),
                PositionItem(instrument_id="GOOG", currency="USD", quantity=Decimal("10")),
            ],
        ),
    )
    assert pos_rec.overall_status == "BREAKS_DETECTED"
    assert pos_rec.matched_count == 1
    assert pos_rec.break_count == 2

    cash_rec = await ReconciliationService.reconcile_cash(
        db_session,
        CashReconcileRequest(
            portfolio_id="PORT_1",
            account_id="ACC_1",
            external_source="CUSTODIAN",
            effective_date=date(2026, 6, 1),
            currency="USD",
            opening_balance=Decimal("1000"),
            inflows=Decimal("500"),
            outflows=Decimal("200"),
            internal_closing_balance=Decimal("1300"),
            external_closing_balance=Decimal("1250"),
        ),
    )
    assert cash_rec.overall_status == "BREAKS_DETECTED"
    assert cash_rec.summary_json["expected_closing_bridge"] == "1300"

    # Unconfirmed order must be rejected by trade reconciliation
    with pytest.raises(ValueError, match="not an executed trade"):
        await ReconciliationService.reconcile_trades(
            db_session,
            TradeReconcileRequest(
                portfolio_id="PORT_1",
                external_source="BROKER",
                effective_date=date(2026, 6, 1),
                internal_trades=[
                    TradeItem(trade_id="ORD_1", instrument_id="AAPL", side="BUY", quantity=Decimal("10"), price=Decimal("180"), currency="USD", is_executed_trade=False)
                ],
                external_trades=[],
            ),
        )

    nav_rec = await ReconciliationService.reconcile_nav(
        db_session,
        NavReconcileRequest(
            portfolio_id="PORT_1",
            external_source="FUND_ADMIN",
            effective_date=date(2026, 6, 1),
            currency="USD",
            internal_nav=Decimal("1000000"),
            external_nav=Decimal("995000"),
            internal_components=NavComponentBridge(
                gross_assets=Decimal("1050000"),
                liabilities=Decimal("40000"),
                cash=Decimal("10000"),
                fees_and_expenses=Decimal("20000"),
            ),
            external_components=NavComponentBridge(
                gross_assets=Decimal("1050000"),
                liabilities=Decimal("40000"),
                cash=Decimal("10000"),
                fees_and_expenses=Decimal("25000"),
            ),
        ),
    )
    assert nav_rec.overall_status == "BREAKS_DETECTED"
    assert nav_rec.breaks_detail[0]["component_diffs"]["fees_diff"] == "-5000"

    ca_rec = await ReconciliationService.validate_corporate_action_sources(
        db_session,
        CorporateActionValidateRequest(
            event_id="CA_SPLIT_1",
            instrument_id="AAPL",
            effective_date=date(2026, 6, 1),
            source_terms=[
                CorporateActionSourceTerm(source_provider="EXCHANGE", event_type="SPLIT", ex_date=date(2026, 6, 1), ratio_or_amount=Decimal("4.0")),
                CorporateActionSourceTerm(source_provider="VENDOR", event_type="SPLIT", ex_date=date(2026, 6, 1), ratio_or_amount=Decimal("2.0")),
            ],
        ),
    )
    assert ca_rec.overall_status == "BREAKS_DETECTED"


@pytest.mark.asyncio
async def test_overrides_separation_of_duties_and_preservation(db_session: AsyncSession):
    ovr = await DataOverrideService.create_override(
        db_session,
        DataOverrideCreate(
            override_type="MANUAL_OVERRIDE",
            dataset_name="EQUITY_PRICES",
            record_identifier="AAPL_2026_06_01",
            field_name="close",
            original_value="180.00",
            proposed_value="182.50",
            currency_or_unit="USD",
            reason="Official exchange closing auction correction",
            requested_by="analyst_alice",
            effective_date=date(2026, 6, 1),
            impacted_datasets=["PORTFOLIO_VALUATION", "NAV"],
        ),
    )
    assert ovr.status == OverrideStatus.SUBMITTED.value
    assert ovr.original_value == "180.00"

    # Separation of duties: requester cannot approve own override
    with pytest.raises(ValueError, match="Separation of duties violation"):
        await DataOverrideService.approve_override(
            db_session, ovr.override_id, OverrideActionRequest(actor="analyst_alice")
        )

    approved = await DataOverrideService.approve_override(
        db_session,
        ovr.override_id,
        OverrideActionRequest(actor="reviewer_bob", recalculation_run_id="RUN_RECALC_1"),
    )
    assert approved.status == OverrideStatus.ACTIVE.value
    assert approved.approved_by == "reviewer_bob"
    assert approved.original_value == "180.00"  # original preserved!
