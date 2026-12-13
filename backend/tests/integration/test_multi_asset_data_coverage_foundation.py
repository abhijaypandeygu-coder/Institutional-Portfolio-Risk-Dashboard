"""Comprehensive tests for the Data Coverage & Multi-Asset Data Foundation (M01-M08)."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.app.core.database import Base
import backend.app.modules.feed_registry.models  # noqa: F401
import backend.app.modules.instrument_reference_data.corporate_actions.models  # noqa: F401
from backend.app.modules.feed_registry.coverage.models import (
    CoverageStatus,
    LicenseStatus,
    UpdateFrequency,
)
from backend.app.modules.feed_registry.coverage.schemas import (
    CoverageEntryCreate,
    CoverageFieldRuleCreate,
)
from backend.app.modules.feed_registry.coverage.service import DataCoverageService
from backend.app.modules.instrument_reference_data.asset_class_specs.models import (
    BondType,
    DerivativeType,
    FundType,
    IssuerType,
)
from backend.app.modules.instrument_reference_data.asset_class_specs.schemas import (
    DerivativeSpecCreate,
    EquitySpecCreate,
    FixedIncomeSpecCreate,
    FundHoldingCreate,
    FundSpecCreate,
    IssuerCreate,
)
from backend.app.modules.instrument_reference_data.asset_class_specs.service import (
    AssetClassSpecService,
)
from backend.app.modules.instrument_reference_data.benchmarks.models import IndexReturnType
from backend.app.modules.instrument_reference_data.benchmarks.schemas import (
    BenchmarkConstituentCreate,
    BenchmarkLevelCreate,
    BenchmarkMasterCreate,
)
from backend.app.modules.instrument_reference_data.benchmarks.service import BenchmarkService
from backend.app.modules.instrument_reference_data.esg.schemas import EsgObservationCreate
from backend.app.modules.instrument_reference_data.esg.service import EsgService
from backend.app.modules.instrument_reference_data.instrument_master.models import Instrument
from backend.app.modules.instrument_reference_data.point_in_time.schemas import (
    FinancialStatementPitCreate,
)
from backend.app.modules.instrument_reference_data.point_in_time.service import (
    PointInTimeService,
)
from backend.app.modules.market_reference_data.models import CurveType, FxRateType
from backend.app.modules.market_reference_data.schemas import (
    CurrencyConversionRequest,
    CurrencyMasterCreate,
    CurvePointInput,
    FxRateObservationCreate,
    ValuationCurveCreate,
)
from backend.app.modules.market_reference_data.service import MarketReferenceDataService
from backend.app.modules.portfolio_management.accounting_coverage.models import (
    AccountingDomain,
    RecordOrigin,
)
from backend.app.modules.portfolio_management.accounting_coverage.schemas import (
    AccountingReconcileRequest,
    AccountingStagingCreate,
)
from backend.app.modules.portfolio_management.accounting_coverage.service import (
    AccountingCoverageService,
)
from backend.app.modules.portfolio_management.private_assets.models import (
    PrivateAssetCategory,
    PrivateCashFlowType,
    ValuationClassification,
)
from backend.app.modules.portfolio_management.private_assets.schemas import (
    PrivateAssetCreate,
    PrivateCashFlowCreate,
    PrivateValuationCreate,
)
from backend.app.modules.portfolio_management.private_assets.service import PrivateAssetService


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
async def test_unified_data_coverage_registry_and_staleness(db_session: AsyncSession):
    now = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
    await DataCoverageService.register_coverage(
        db_session,
        CoverageEntryCreate(
            asset_class="EQUITIES",
            geography="IN",
            market_venue="NSE",
            currency="INR",
            dataset_name="EQUITY_PRICES",
            provider_code="UPSTOX",
            coverage_status=CoverageStatus.SUPPORTED,
            license_status=LicenseStatus.LICENSED,
            update_frequency=UpdateFrequency.INTRADAY,
            staleness_threshold_seconds=3600,
            latest_observation=now - timedelta(hours=3),
            historical_coverage_available=True,
            current_coverage_available=True,
            supported_fields=["close", "volume", "bid", "ask"],
            unsupported_fields=["implied_volatility"],
            is_authoritative_provider=True,
        ),
    )
    await DataCoverageService.register_coverage(
        db_session,
        CoverageEntryCreate(
            asset_class="FIXED_INCOME",
            geography="US",
            dataset_name="BOND_YIELDS",
            provider_code="BLOOMBERG",
            coverage_status=CoverageStatus.RESTRICTED,
            license_status=LicenseStatus.UNLICENSED,
            supported_fields=["yield_to_maturity"],
        ),
    )

    await DataCoverageService.upsert_field_rule(
        db_session,
        CoverageFieldRuleCreate(
            asset_class="FIXED_INCOME",
            geography="US",
            dataset_name="BOND_YIELDS",
            field_name="yield_to_maturity",
            authoritative_provider="BLOOMBERG",
            require_licensed=True,
        ),
    )

    entries = await DataCoverageService.query_coverage_matrix(
        db_session, asset_class="EQUITIES", geography="IN", as_of=now
    )
    assert len(entries) == 1
    assert entries[0].coverage_status == CoverageStatus.STALE.value

    res_restricted = await DataCoverageService.resolve_field_authority(
        db_session, "FIXED_INCOME", "US", "BOND_YIELDS", "yield_to_maturity"
    )
    assert res_restricted.coverage_status == CoverageStatus.RESTRICTED

    res_unsupported = await DataCoverageService.resolve_field_authority(
        db_session, "EQUITIES", "IN", "EQUITY_PRICES", "implied_volatility"
    )
    assert res_unsupported.coverage_status == CoverageStatus.NOT_SUPPORTED


@pytest.mark.asyncio
async def test_multi_asset_security_master_specs(db_session: AsyncSession):
    issuer = await AssetClassSpecService.create_issuer(
        db_session,
        IssuerCreate(
            legal_name="Reliance Industries Limited",
            lei="335800N633Q672756455",
            issuer_type=IssuerType.CORPORATE,
            domicile_country="IND",
        ),
    )
    assert issuer.issuer_id.startswith("ISS_")

    inst_eq = Instrument(
        instrument_id="INST_RELIANCE",
        canonical_name="Reliance Industries Ltd",
        short_name="RELIANCE",
        asset_class="EQUITY",
    )
    inst_fi = Instrument(
        instrument_id="INST_UST10Y",
        canonical_name="US Treasury 10Y Note",
        short_name="UST10Y",
        asset_class="FIXED_INCOME",
    )
    inst_drv = Instrument(
        instrument_id="INST_NIFTY_OPT",
        canonical_name="NIFTY 25000 CE",
        short_name="NIFTY_CE",
        asset_class="DERIVATIVE",
    )
    inst_etf = Instrument(
        instrument_id="INST_NIFTYBEES",
        canonical_name="Nippon India ETF Nifty BeES",
        short_name="NIFTYBEES",
        asset_class="ETF",
    )
    db_session.add_all([inst_eq, inst_fi, inst_drv, inst_etf])
    await db_session.flush()

    eq_spec = await AssetClassSpecService.upsert_equity_spec(
        db_session,
        EquitySpecCreate(instrument_id="INST_RELIANCE", issuer_id=issuer.issuer_id),
    )
    assert eq_spec.equity_subtype == "COMMON_STOCK"

    fi_spec = await AssetClassSpecService.upsert_fixed_income_spec(
        db_session,
        FixedIncomeSpecCreate(
            instrument_id="INST_UST10Y",
            bond_type=BondType.TREASURY_NOTE,
            coupon_rate=Decimal("0.042500"),
            maturity_date=date(2035, 5, 15),
            par_currency="USD",
        ),
    )
    assert fi_spec.bond_type == "TREASURY_NOTE"

    drv_spec = await AssetClassSpecService.upsert_derivative_spec(
        db_session,
        DerivativeSpecCreate(
            instrument_id="INST_NIFTY_OPT",
            derivative_type=DerivativeType.OPTION,
            strike_price=Decimal("25000"),
            option_type="CALL",
            expiry_date=date(2026, 6, 25),
        ),
    )
    assert drv_spec.derivative_type == "OPTION"

    fund_spec = await AssetClassSpecService.upsert_fund_spec(
        db_session,
        FundSpecCreate(
            instrument_id="INST_NIFTYBEES",
            fund_type=FundType.ETF,
            expense_ratio_bps=Decimal("5.0"),
        ),
    )
    assert fund_spec.fund_type == "ETF"

    await AssetClassSpecService.add_fund_holding(
        db_session,
        FundHoldingCreate(
            fund_instrument_id="INST_NIFTYBEES",
            constituent_instrument_id="INST_RELIANCE",
            weight_pct=Decimal("9.85"),
            valid_from=date(2026, 1, 1),
        ),
    )
    holdings = await AssetClassSpecService.get_fund_holdings_as_of(
        db_session, "INST_NIFTYBEES", date(2026, 6, 1)
    )
    assert len(holdings) == 1
    assert holdings[0].weight_pct == Decimal("9.85")


@pytest.mark.asyncio
async def test_benchmarks_and_bitemporal_pit(db_session: AsyncSession):
    bmk = await BenchmarkService.create_benchmark(
        db_session,
        BenchmarkMasterCreate(
            index_code="NIFTY50",
            index_name="Nifty 50 Total Return",
            index_provider="NSE_INDICES",
            geography="IN",
            currency="INR",
            effective_from=date(1999, 6, 30),
        ),
    )
    await BenchmarkService.record_level(
        db_session,
        BenchmarkLevelCreate(
            benchmark_id=bmk.benchmark_id,
            return_type=IndexReturnType.TOTAL_RETURN,
            observation_date=date(2026, 1, 1),
            level_value=Decimal("35000.25"),
        ),
    )
    await BenchmarkService.add_constituent(
        db_session,
        BenchmarkConstituentCreate(
            benchmark_id=bmk.benchmark_id,
            instrument_id="INST_DELISTED_2025",
            weight_pct=Decimal("40.0"),
            valid_from=date(2024, 1, 1),
            valid_to=date(2025, 12, 31),
            is_delisted_at_exit=True,
        ),
    )
    await BenchmarkService.add_constituent(
        db_session,
        BenchmarkConstituentCreate(
            benchmark_id=bmk.benchmark_id,
            instrument_id="INST_ACTIVE",
            weight_pct=Decimal("60.0"),
            valid_from=date(2024, 1, 1),
        ),
    )

    pit_2025 = await BenchmarkService.get_constituents_pit(
        db_session, bmk.benchmark_id, date(2025, 6, 1)
    )
    assert {c.instrument_id for c in pit_2025} == {"INST_DELISTED_2025", "INST_ACTIVE"}

    validation = await BenchmarkService.validate_constituents(
        db_session, bmk.benchmark_id, date(2025, 6, 1)
    )
    assert validation.is_weight_valid is True
    assert validation.total_weight_pct == Decimal("100.0")

    # Bitemporal Financial Statement Restatement (no look-ahead bias)
    t1 = datetime(2026, 2, 1, 10, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 4, 1, 10, 0, tzinfo=timezone.utc)
    await PointInTimeService.record_financial_statement(
        db_session,
        FinancialStatementPitCreate(
            instrument_id="INST_ACTIVE",
            fiscal_period="2025-FY",
            metrics_json={"revenue": 1000},
            valid_from=date(2025, 12, 31),
            source_publication_time=t1,
            knowledge_from=t1,
        ),
    )
    await PointInTimeService.record_financial_statement(
        db_session,
        FinancialStatementPitCreate(
            instrument_id="INST_ACTIVE",
            fiscal_period="2025-FY",
            metrics_json={"revenue": 920},
            is_restatement=True,
            valid_from=date(2025, 12, 31),
            source_publication_time=t2,
            knowledge_from=t2,
        ),
    )

    known_in_march = await PointInTimeService.get_financial_statements_pit(
        db_session, "INST_ACTIVE", date(2025, 12, 31), datetime(2026, 3, 1, tzinfo=timezone.utc)
    )
    assert len(known_in_march) == 1
    assert known_in_march[0].metrics_json["revenue"] == 1000

    known_in_may = await PointInTimeService.get_financial_statements_pit(
        db_session, "INST_ACTIVE", date(2025, 12, 31), datetime(2026, 5, 1, tzinfo=timezone.utc)
    )
    assert len(known_in_may) == 1
    assert known_in_may[0].metrics_json["revenue"] == 920


@pytest.mark.asyncio
async def test_m06_fx_conversion_and_curve_diagnostics(db_session: AsyncSession):
    await MarketReferenceDataService.upsert_currency(
        db_session, CurrencyMasterCreate(currency_code="USD", currency_name="US Dollar", symbol="$")
    )
    await MarketReferenceDataService.upsert_currency(
        db_session, CurrencyMasterCreate(currency_code="INR", currency_name="Indian Rupee", symbol="₹")
    )
    obs_ts = datetime(2026, 6, 1, 10, 0, tzinfo=timezone.utc)
    await MarketReferenceDataService.record_fx_rate(
        db_session,
        FxRateObservationCreate(
            pair_code="USD/INR",
            base_currency="USD",
            quote_currency="INR",
            rate_type=FxRateType.SPOT,
            mid_rate=Decimal("85.0000"),
            observation_timestamp=obs_ts,
        ),
    )

    conv_inv = await MarketReferenceDataService.convert_currency(
        db_session,
        CurrencyConversionRequest(
            amount=Decimal("8500"),
            from_currency="INR",
            to_currency="USD",
            as_of=obs_ts + timedelta(hours=1),
        ),
    )
    assert conv_inv.status == "CONVERTED"
    assert conv_inv.used_inverse_pair is True
    assert conv_inv.converted_amount == Decimal("100.0000")

    conv_stale = await MarketReferenceDataService.convert_currency(
        db_session,
        CurrencyConversionRequest(
            amount=Decimal("100"),
            from_currency="USD",
            to_currency="INR",
            as_of=obs_ts + timedelta(days=5),
            max_staleness_seconds=3600,
        ),
    )
    assert conv_stale.status == "STALE_FX_RATE"

    curve = await MarketReferenceDataService.create_curve(
        db_session,
        ValuationCurveCreate(
            curve_code="USD_SOFR_ZERO",
            curve_type=CurveType.ZERO_COUPON,
            currency="USD",
            source_provider="FED",
            expected_tenors=["1M", "3M", "1Y", "10Y"],
        ),
    )
    await MarketReferenceDataService.record_curve_points(
        db_session,
        curve.curve_id,
        date(2026, 6, 1),
        [
            CurvePointInput(tenor_label="1M", tenor_days=30, value=Decimal("0.045")),
            CurvePointInput(tenor_label="10Y", tenor_days=3650, value=Decimal("0.041")),
        ],
    )
    diag = await MarketReferenceDataService.diagnose_curve(
        db_session, curve.curve_id, date(2026, 6, 1), reference_date=date(2026, 6, 2)
    )
    assert diag.quality_status == "INCOMPLETE_TENORS"
    assert set(diag.missing_tenors) == {"3M", "1Y"}


@pytest.mark.asyncio
async def test_esg_private_assets_and_accounting_coverage(db_session: AsyncSession):
    await EsgService.record_observation(
        db_session,
        EsgObservationCreate(
            instrument_id="INST_1",
            provider_code="MSCI",
            methodology_name="MSCI_ESG_2025",
            observation_period="2025",
            publication_date=date(2026, 1, 15),
            esg_score=Decimal("82.0"),
        ),
    )
    await EsgService.record_observation(
        db_session,
        EsgObservationCreate(
            instrument_id="INST_1",
            provider_code="SUSTAINALYTICS",
            methodology_name="ESG_RISK_RATING",
            observation_period="2025",
            publication_date=date(2026, 1, 20),
            esg_score=Decimal("45.0"),
        ),
    )
    esg_cmp = await EsgService.get_esg_for_instrument(db_session, "INST_1")
    assert esg_cmp.has_conflicting_scores is True
    assert esg_cmp.is_directly_comparable is False

    priv = await PrivateAssetService.create_asset(
        db_session,
        PrivateAssetCreate(
            asset_name="Alpha Growth PE Fund IV",
            asset_category=PrivateAssetCategory.PRIVATE_EQUITY,
            committed_capital=Decimal("1000000"),
            staleness_threshold_days=90,
        ),
    )
    await PrivateAssetService.record_cashflow(
        db_session,
        PrivateCashFlowCreate(
            asset_id=priv.asset_id,
            event_type=PrivateCashFlowType.CAPITAL_CALL,
            effective_date=date(2026, 1, 10),
            amount=Decimal("400000"),
        ),
    )
    await PrivateAssetService.record_valuation(
        db_session,
        PrivateValuationCreate(
            asset_id=priv.asset_id,
            valuation_date=date(2025, 12, 31),
            reported_nav=Decimal("425000"),
            valuation_classification=ValuationClassification.REPORTED,
            valuation_source="GP_QUARTERLY_STATEMENT",
            valuation_methodology="ASC_820_FAIR_VALUE",
        ),
    )
    priv_sum = await PrivateAssetService.get_asset_summary(
        db_session, priv.asset_id, as_of_date=date(2026, 6, 1)
    )
    assert priv_sum.uncalled_commitment == Decimal("600000")
    assert priv_sum.is_stale is True
    assert priv_sum.valuation_status == "STALE"

    # Accounting Coverage: missing values remain None, never 0
    stg = await AccountingCoverageService.ingest_staging_record(
        db_session,
        AccountingStagingCreate(
            portfolio_id="PORT_1",
            domain=AccountingDomain.NAV,
            subtype="DAILY_NAV",
            record_origin=RecordOrigin.EXTERNAL_BROKER_RECORD,
            source_provider="CUSTODIAN_A",
            effective_date=date(2026, 6, 1),
            currency="USD",
            gross_amount=Decimal("5000000"),
            total_liabilities=None,
        ),
    )
    assert stg.total_liabilities is None

    diff = await AccountingCoverageService.reconcile_values(
        db_session,
        AccountingReconcileRequest(
            portfolio_id="PORT_1",
            domain=AccountingDomain.NAV,
            effective_date=date(2026, 6, 1),
            currency="USD",
            external_value=Decimal("5000000"),
            internal_ledger_value=Decimal("4999500"),
        ),
    )
    assert diff.status == "DISCREPANCY"
    assert diff.difference_amount == Decimal("500")
