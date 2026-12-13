"""Independent Known-Answer & Integration Tests for M10/M13 Factor, Benchmark & Attribution."""
import math
from datetime import date
from decimal import Decimal
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.app.core.database import Base
import backend.app.modules.instrument_reference_data.benchmarks.models  # noqa: F401
import backend.app.modules.instrument_reference_data.asset_class_specs.models  # noqa: F401
import backend.app.modules.portfolio_analytics.attribution.models  # noqa: F401

from backend.app.modules.instrument_reference_data.asset_class_specs.schemas import (
    FundHoldingCreate,
)
from backend.app.modules.instrument_reference_data.asset_class_specs.service import (
    AssetClassSpecService,
)
from backend.app.modules.instrument_reference_data.benchmarks.service import BenchmarkService
from backend.app.modules.portfolio_analytics.active_risk.active_math import (
    compute_active_and_relative_exposures,
    compute_ex_ante_tracking_error,
    compute_ex_post_tracking_error,
)
from backend.app.modules.portfolio_analytics.attribution.brinson_math import (
    compute_carino_linked_attribution,
    compute_single_period_brinson,
)
from backend.app.modules.portfolio_analytics.attribution.schemas import (
    BrinsonSegmentInput,
    MultiPeriodAttributionRequest,
    MultiPeriodPeriodInput,
    SinglePeriodAttributionRequest,
)
from backend.app.modules.portfolio_analytics.attribution.service import AttributionService
from backend.app.modules.portfolio_analytics.benchmark_engine.schemas import (
    BenchmarkRebalanceRequest,
    CandidateConstituentInput,
    CustomBenchmarkCreateRequest,
)
from backend.app.modules.portfolio_analytics.benchmark_engine.service import (
    BenchmarkEngineService,
)
from backend.app.modules.portfolio_analytics.lookthrough.schemas import (
    LookThroughCalculateRequest,
    PortfolioHoldingWeightInput,
)
from backend.app.modules.portfolio_analytics.lookthrough.service import LookThroughService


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
async def test_custom_benchmark_construction_and_rebalancing(db_session: AsyncSession):
    # 3 stocks with market caps 800, 150, 50 -> uncapped 80%, 15%, 5%. With 60% cap -> 60%, 30%, 10%!
    created = await BenchmarkEngineService.construct_custom_benchmark(
        db_session,
        CustomBenchmarkCreateRequest(
            index_code="CUSTOM_CAP_60",
            index_name="Custom Capped Index",
            weighting_methodology="MARKET_CAP",
            max_constituent_weight_pct=Decimal("60"),
            effective_from=date(2026, 1, 1),
            constituents=[
                CandidateConstituentInput(instrument_id="A", market_cap=Decimal("800")),
                CandidateConstituentInput(instrument_id="B", market_cap=Decimal("150")),
                CandidateConstituentInput(instrument_id="C", market_cap=Decimal("50")),
            ],
        ),
    )
    assert created.weights["A"] == Decimal("60.000000")
    assert created.weights["B"] == Decimal("30.000000")
    assert created.weights["C"] == Decimal("10.000000")
    assert created.total_weight_pct == Decimal("100.000000")

    # Rebalance on 2026-04-01: drop C, add D -> EQUAL weights (A=33.333333, B=33.333333, D=33.333333)
    # Wait: use CUSTOM weights 50, 25, 25 for exact hand-checkable turnover!
    # Old: A=60, B=30, C=10. New (if equal): 33.3333... Let's test EQUAL rebalance & verify historical PIT.
    rebal = await BenchmarkEngineService.rebalance_benchmark(
        db_session,
        created.benchmark_id,
        BenchmarkRebalanceRequest(
            effective_date=date(2026, 4, 1),
            constituents=[
                CandidateConstituentInput(instrument_id="A", market_cap=Decimal("500")),
                CandidateConstituentInput(instrument_id="B", market_cap=Decimal("300")),
                CandidateConstituentInput(instrument_id="D", market_cap=Decimal("200")),
            ],
        ),
    )
    # New weights: A=50%, B=30%, D=20%. Turnover = 0.5 * (|50-60| + |30-30| + |0-10| + |20-0|) = 20%
    assert rebal.turnover_pct == Decimal("20.0000")
    assert rebal.additions_count == 1
    assert rebal.deletions_count == 1

    # Verify PIT before rebalance still shows C (60/30/10)
    pit_q1 = await BenchmarkService.get_constituents_pit(
        db_session, created.benchmark_id, date(2026, 2, 15)
    )
    assert {c.instrument_id for c in pit_q1} == {"A", "B", "C"}

    # Verify PIT after rebalance shows D (50/30/20)
    pit_q2 = await BenchmarkService.get_constituents_pit(
        db_session, created.benchmark_id, date(2026, 4, 15)
    )
    assert {c.instrument_id for c in pit_q2} == {"A", "B", "D"}


@pytest.mark.asyncio
async def test_recursive_lookthrough_and_cycle_detection(db_session: AsyncSession):
    # Portfolio: 50% FUND_A, 50% STOCK_DIRECT
    # FUND_A: 60% FUND_B, 30% STOCK_1 (10% missing -> incomplete!)
    # FUND_B: 50% STOCK_1, 50% STOCK_2
    await AssetClassSpecService.add_fund_holding(
        db_session,
        FundHoldingCreate(
            fund_instrument_id="FUND_A",
            constituent_instrument_id="FUND_B",
            weight_pct=Decimal("60"),
            valid_from=date(2026, 1, 1),
        ),
    )
    await AssetClassSpecService.add_fund_holding(
        db_session,
        FundHoldingCreate(
            fund_instrument_id="FUND_A",
            constituent_instrument_id="STOCK_1",
            weight_pct=Decimal("30"),
            valid_from=date(2026, 1, 1),
        ),
    )
    await AssetClassSpecService.add_fund_holding(
        db_session,
        FundHoldingCreate(
            fund_instrument_id="FUND_B",
            constituent_instrument_id="STOCK_1",
            weight_pct=Decimal("50"),
            valid_from=date(2026, 1, 1),
        ),
    )
    await AssetClassSpecService.add_fund_holding(
        db_session,
        FundHoldingCreate(
            fund_instrument_id="FUND_B",
            constituent_instrument_id="STOCK_2",
            weight_pct=Decimal("50"),
            valid_from=date(2026, 1, 1),
        ),
    )

    res = await LookThroughService.calculate_lookthrough(
        db_session,
        LookThroughCalculateRequest(
            portfolio_id="PORT_LT",
            as_of_date=date(2026, 6, 1),
            holdings=[
                PortfolioHoldingWeightInput(instrument_id="FUND_A", weight_pct=Decimal("50"), is_pooled_vehicle=True),
                PortfolioHoldingWeightInput(instrument_id="STOCK_DIRECT", weight_pct=Decimal("50")),
            ],
        ),
    )
    # STOCK_1 = 50%*30% + 50%*60%*50% = 15% + 15% = 30%
    # STOCK_2 = 50%*60%*50% = 15%
    # STOCK_DIRECT = 50%
    # Residual unclassified from FUND_A missing 10% = 50% * 10% = 5%
    assert res.expanded_exposures["STOCK_1"] == Decimal("30.000000")
    assert res.expanded_exposures["STOCK_2"] == Decimal("15.000000")
    assert res.expanded_exposures["STOCK_DIRECT"] == Decimal("50")
    assert res.residual_unclassified_weight_pct == Decimal("5.000000")
    assert res.lookthrough_coverage_pct == Decimal("95.00")
    assert "FUND_A" in res.incomplete_funds

    # Circular relationship test: FUND_X <-> FUND_Y
    await AssetClassSpecService.add_fund_holding(
        db_session,
        FundHoldingCreate(
            fund_instrument_id="FUND_X",
            constituent_instrument_id="FUND_Y",
            weight_pct=Decimal("100"),
            valid_from=date(2026, 1, 1),
        ),
    )
    await AssetClassSpecService.add_fund_holding(
        db_session,
        FundHoldingCreate(
            fund_instrument_id="FUND_Y",
            constituent_instrument_id="FUND_X",
            weight_pct=Decimal("100"),
            valid_from=date(2026, 1, 1),
        ),
    )
    cyc = await LookThroughService.calculate_lookthrough(
        db_session,
        LookThroughCalculateRequest(
            portfolio_id="PORT_CYC",
            as_of_date=date(2026, 6, 1),
            holdings=[
                PortfolioHoldingWeightInput(instrument_id="FUND_X", weight_pct=Decimal("100"), is_pooled_vehicle=True),
            ],
        ),
    )
    assert len(cyc.circular_relationships_detected) == 1


def test_active_exposure_and_tracking_error_known_answer():
    act = compute_active_and_relative_exposures(
        portfolio_weights={"TECH": 0.60, "FIN": 0.40},
        benchmark_weights={"TECH": 0.50, "FIN": 0.50},
    )
    assert abs(act["active_share"] - 0.10) < 1e-12
    tech_item = next(i for i in act["items"] if i["key"] == "TECH")
    assert abs(tech_item["active_weight"] - 0.10) < 1e-12
    assert abs(tech_item["relative_ratio"] - 1.20) < 1e-12

    # Ex-post TE: active returns [+0.01, -0.01, +0.01, -0.01]
    # Sample std (ddof=1) of [0.01, -0.01, 0.01, -0.01] = sqrt(4 * 0.0001 / 3)
    te_post = compute_ex_post_tracking_error(
        portfolio_returns=[0.02, 0.00, 0.03, 0.01],
        benchmark_returns=[0.01, 0.01, 0.02, 0.02],
        periods_per_year=252,
        ddof=1,
    )
    expected_std = math.sqrt(4 * 0.0001 / 3)
    assert abs(te_post["period_tracking_error"] - expected_std) < 1e-12
    assert abs(te_post["annualized_tracking_error"] - expected_std * math.sqrt(252)) < 1e-12

    # Ex-ante TE: wa = [0.10, -0.10], Sigma = [[0.04, 0.0], [0.0, 0.09]]
    # TE^2 = 0.01*0.04 + 0.01*0.09 = 0.0013 -> TE = sqrt(0.0013)
    te_ante = compute_ex_ante_tracking_error(
        active_weights=[0.10, -0.10],
        covariance_matrix=[[0.04, 0.0], [0.0, 0.09]],
        asset_ids=["TECH", "FIN"],
    )
    assert abs(te_ante["ex_ante_active_variance"] - 0.0013) < 1e-12
    assert abs(te_ante["ex_ante_tracking_error"] - math.sqrt(0.0013)) < 1e-12
    sum_vc = sum(d["variance_contribution"] for d in te_ante["decomposition"])
    assert abs(sum_vc - te_ante["ex_ante_active_variance"]) < 1e-12


@pytest.mark.asyncio
async def test_brinson_bhb_bf_and_carino_linking_known_answer(db_session: AsyncSession):
    # 2 sectors:
    # Tech: wp=0.60, wb=0.50, rp=0.10, rb=0.06
    # Fin:  wp=0.40, wb=0.50, rp=0.02, rb=0.04
    # Total Rp = 0.06 + 0.008 = 0.068; Total Rb = 0.03 + 0.02 = 0.050 -> Active = +0.018
    segs = [
        {"segment_id": "TECH", "wp": 0.60, "wb": 0.50, "rp": 0.10, "rb": 0.06},
        {"segment_id": "FIN", "wp": 0.40, "wb": 0.50, "rp": 0.02, "rb": 0.04},
    ]

    bhb = compute_single_period_brinson(segs, methodology="BRINSON_HOOD_BEEBOWER")
    # BHB Alloc: (0.10)*0.06 + (-0.10)*0.04 = 0.006 - 0.004 = +0.002
    # Sel: 0.50*(0.04) + 0.50*(-0.02) = 0.020 - 0.010 = +0.010
    # Inter: (0.10)*(0.04) + (-0.10)*(-0.02) = 0.004 + 0.002 = +0.006
    assert abs(bhb["allocation_effect"] - 0.002) < 1e-12
    assert abs(bhb["selection_effect"] - 0.010) < 1e-12
    assert abs(bhb["interaction_effect"] - 0.006) < 1e-12
    assert abs(bhb["attribution_residual"]) < 1e-12

    bf = compute_single_period_brinson(segs, methodology="BRINSON_FACHLER")
    # BF Alloc: (0.10)*(0.06 - 0.05) + (-0.10)*(0.04 - 0.05) = 0.001 + 0.001 = +0.002
    assert abs(bf["allocation_effect"] - 0.002) < 1e-12
    assert abs(bf["attribution_residual"]) < 1e-12

    # Residual exposed when reported active return differs
    with_res = compute_single_period_brinson(
        segs,
        methodology="BRINSON_FACHLER",
        reported_portfolio_return=0.070,
        reported_benchmark_return=0.050,
    )
    assert abs(with_res["attribution_residual"] - 0.002) < 1e-12

    # Multi-period Carino linking across 2 periods
    periods = [
        {"period_label": "M1", "segments": segs},
        {
            "period_label": "M2",
            "segments": [
                {"segment_id": "TECH", "wp": 0.55, "wb": 0.50, "rp": -0.02, "rb": -0.04},
                {"segment_id": "FIN", "wp": 0.45, "wb": 0.50, "rp": 0.03, "rb": 0.02},
            ],
        },
    ]
    carino = compute_carino_linked_attribution(periods, methodology="BRINSON_FACHLER")
    assert abs(carino["reconciliation_residual"]) < 1e-12

    # Persist via service
    saved = await AttributionService.run_multi_period_carino(
        db_session,
        MultiPeriodAttributionRequest(
            portfolio_id="PORT_ATTR",
            benchmark_id="BMK_1",
            periods=[
                MultiPeriodPeriodInput(
                    period_label="M1",
                    segments=[BrinsonSegmentInput(**s) for s in segs],
                ),
                MultiPeriodPeriodInput(
                    period_label="M2",
                    segments=[BrinsonSegmentInput(**s) for s in periods[1]["segments"]],
                ),
            ],
        ),
    )
    assert saved.linking_methodology == "CARINO"
    assert abs(saved.attribution_residual) < Decimal("0.0000001")
