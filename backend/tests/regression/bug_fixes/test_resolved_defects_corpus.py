"""Permanent Bug-Fix Regression Corpus (M29.02, M29.03 & M29.08).

Links every confirmed defect in CONFIRMED_DEFECT_REGISTRY to an executable permanent regression test.
"""
from datetime import datetime, timezone
from decimal import Decimal
import uuid
import warnings
import httpx
from pydantic import ValidationError
from pydantic.json_schema import PydanticJsonSchemaWarning
import pytest
from sqlalchemy import text

from backend.app.core.config import Settings
from backend.app.core.database import AsyncSessionLocal, init_db
from backend.app.main import app
from backend.app.modules.dashboard_visualization.liquidity_dashboard.schemas.liquidity_dashboard_schemas import (
    CurrentQuoteItem,
    InstrumentLiquidityScore,
)
from backend.app.modules.dashboard_visualization.liquidity_dashboard.services.liquidity_dashboard_service import (
    LiquidityDashboardService,
)
from backend.app.modules.instrument_reference_data.instrument_master.models import Instrument
from backend.app.modules.market_data_quality.price_validation.integrations.m04_bridge import (
    CorporateActionAdjustment,
    InstrumentMetadata,
    InstrumentReferenceService,
)
from backend.app.modules.market_data_quality.price_validation.models import ValidationStatus
from backend.app.modules.market_data_quality.price_validation.movement.movement_validator import (
    PriceMovementValidator,
)
from backend.app.modules.market_data_quality.price_validation.schemas import (
    PriceObservationInput,
)
from backend.app.modules.portfolio_management.portfolio_creation.models import (
    CreationSourceEnum,
    MarketScopeEnum,
    Portfolio,
    PortfolioLifecycleStatus,
    PortfolioTypeEnum,
)
from backend.app.modules.portfolio_management.position_management.models import (
    PositionBook,
    PositionSide,
    PositionStatus,
)
from backend.app.modules.portfolio_management.position_valuation.models import (
    MarkPriceType,
    PositionValuation,
    ValuationStatus,
)
from backend.app.modules.quality_validation.regression_governance import (
    CONFIRMED_DEFECT_REGISTRY,
)


@pytest.mark.regression
@pytest.mark.bug_fix_regression
async def test_regression_bug_m15_001_open_book_without_snapshot_preserves_long_direction(monkeypatch):
    """BUG-M15-001: Open PositionBook without PositionSnapshot must fall back to PositionValuation quantity (LONG/SELL, not FLAT/NONE)."""
    await init_db()
    tag = uuid.uuid4().hex[:6].upper()
    inst_id = f"INST_REG_{tag}"
    port_id = f"PORT_REG_{tag}"
    now = datetime.now(timezone.utc)

    async with AsyncSessionLocal() as session:
        session.add(
            Instrument(
                instrument_id=inst_id,
                canonical_name=f"Regression Asset {tag}",
                short_name=f"RG{tag[:4]}",
                instrument_type="COMMON_STOCK",
                asset_class="EQUITY",
                issue_currency="USD",
            )
        )
        session.add(
            Portfolio(
                portfolio_id=port_id,
                portfolio_code=port_id,
                portfolio_name="Regression Portfolio",
                short_name="REG",
                base_currency="USD",
                lifecycle_status=PortfolioLifecycleStatus.ACTIVE,
                portfolio_type=PortfolioTypeEnum.DISCRETIONARY,
                creation_source=CreationSourceEnum.MANUAL_ADMINISTRATION,
                market_scope=MarketScopeEnum.UNITED_STATES,
                created_by="REG_SUITE",
            )
        )
        session.add(
            PositionBook(
                position_id=f"POS_REG_{tag}",
                portfolio_id=port_id,
                account_id="ACC_REG",
                instrument_id=inst_id,
                position_side=PositionSide.LONG,
                position_status=PositionStatus.ACTIVE,
                current_snapshot_version=1,
            )
        )
        session.add(
            PositionValuation(
                valuation_id=f"VAL_REG_{tag}",
                calculation_id=f"CALC_REG_{tag}",
                portfolio_id=port_id,
                account_id="ACC_REG",
                instrument_id=inst_id,
                position_side=PositionSide.LONG,
                signed_quantity=Decimal("500.0"),
                mark_price=Decimal("100.00"),
                mark_price_type=MarkPriceType.MID_PRICE,
                price_currency="USD",
                fx_rate_to_base=Decimal("1.0"),
                signed_market_value_native=Decimal("50000.00"),
                signed_market_value_base=Decimal("50000.00"),
                signed_cost_basis_native=Decimal("48000.00"),
                signed_cost_basis_base=Decimal("48000.00"),
                unrealized_pnl_native=Decimal("2000.00"),
                unrealized_pnl_base=Decimal("2000.00"),
                valuation_status=ValuationStatus.VALUED,
                effective_at=now,
                calculated_at=now,
            )
        )
        await session.commit()

        svc = LiquidityDashboardService(session)
        monkeypatch.setattr(
            svc,
            "get_current_quote",
            lambda _id: _async_val(
                CurrentQuoteItem(instrument_id=inst_id, symbol=inst_id, mid_price=Decimal("100.00"), spread_bps=Decimal("2.0"), currency="USD")
            ),
        )
        monkeypatch.setattr(
            svc,
            "get_instrument_liquidity_score",
            lambda _id: _async_val(
                InstrumentLiquidityScore(instrument_id=inst_id, symbol=inst_id, composite_score=Decimal("80"), liquidity_bucket="TIER_1_HIGH", calculated_at=now, adv_shares_20d=Decimal("5000"))
            ),
        )
        prof = await svc.get_instrument_liquidation_profile(inst_id, portfolio_id=port_id)
        assert prof.position_direction == "LONG"
        assert prof.liquidation_direction == "SELL"
        assert prof.current_position_shares == Decimal("500.0")


async def _async_val(v):
    return v


@pytest.mark.regression
@pytest.mark.bug_fix_regression
def test_regression_bug_m28_002_additive_columns_use_dialect_aware_timestamp():
    """BUG-M28-002: _ensure_additive_columns must emit TIMESTAMP for postgresql and DATETIME for sqlite."""
    import inspect as py_inspect
    from backend.app.core.database import _ensure_additive_columns

    src = py_inspect.getsource(_ensure_additive_columns)
    assert '"TIMESTAMP" if sync_conn.dialect.name == "postgresql" else "DATETIME"' in src


@pytest.mark.regression
@pytest.mark.bug_fix_regression
@pytest.mark.security_regression
def test_regression_bug_m26_003_production_rejects_missing_or_placeholder_secrets():
    """BUG-M26-003: Production configuration must reject missing or dev-prefixed secrets."""
    with pytest.raises(ValidationError):
        Settings(_env_file=None, ENVIRONMENT="production")

    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            ENVIRONMENT="production",
            DATABASE_URL="postgresql+asyncpg://u:p@localhost:5432/db",
            SECRET_KEY="dev_secret_key_change_in_production_2026",
            API_KEY_ADMIN="a" * 24,
            API_KEY_OPERATOR="b" * 24,
            API_KEY_READ_ONLY="c" * 24,
        )


@pytest.mark.regression
@pytest.mark.bug_fix_regression
def test_regression_bug_m29_004_dependency_overrides_do_not_leak_across_requests():
    """BUG-M29-004: Active FastAPI app must start each test with clean dependency_overrides."""
    assert app.dependency_overrides == {}


@pytest.mark.regression
@pytest.mark.bug_fix_regression
def test_regression_bug_m03_005_corporate_action_movement_aligns_on_utc_observation_date():
    """BUG-M03-005: Corporate action split price movement check must align on UTC observation timestamp date."""
    utc_ts = datetime(2026, 12, 13, 20, 0, tzinfo=timezone.utc)  # 01:30 next day in IST (+05:30)
    ref_service = InstrumentReferenceService()
    ref_service.register_corporate_action(
        CorporateActionAdjustment(
            instrument_id="RELIANCE",
            effective_date=utc_ts.date(),
            action_type="SPLIT",
            ratio=Decimal("0.5"),
        )
    )
    validator = PriceMovementValidator(ref_service)
    obs = PriceObservationInput(
        instrument_id="RELIANCE",
        feed_id="FEED_NSE",
        exchange="NSE",
        raw_price="1500.00",
        observation_timestamp=utc_ts,
    )
    meta = InstrumentMetadata(
        instrument_id="RELIANCE", symbol="RELIANCE", exchange="NSE", currency="INR"
    )
    ev = validator.validate(
        obs=obs,
        parsed_price=Decimal("1500.00"),
        reference_price=Decimal("3000.00"),
        metadata=meta,
        pct_threshold=Decimal("10.0"),
    )
    assert any(
        e.rule_code == "CORP_ACTION_PRICE_MOVEMENT" and e.status == ValidationStatus.ACCEPTED_WITH_WARNING
        for e in ev
    )


@pytest.mark.regression
@pytest.mark.bug_fix_regression
async def test_regression_bug_m13_006_systematic_risk_coverage_default_date_and_clean_openapi():
    """BUG-M13-006: Omitting ?as_of_date on /api/v1/systematic-risk/portfolios/{id}/coverage must resolve a valid date (not 422 method object) and app.openapi() must emit zero PydanticJsonSchemaWarning."""
    await init_db()
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", PydanticJsonSchemaWarning)
        app.openapi_schema = None
        app.openapi()
        schema_warnings = [w for w in caught if issubclass(w.category, PydanticJsonSchemaWarning)]
    assert schema_warnings == [], f"Unexpected PydanticJsonSchemaWarning: {[str(w.message) for w in schema_warnings]}"

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.get("/api/v1/systematic-risk/portfolios/PORT_REG_COV/coverage")
        assert res.status_code != 422, f"Omitted as_of_date caused 422 validation error: {res.text}"


@pytest.mark.regression
@pytest.mark.bug_fix_regression
async def test_regression_bug_m20_007_concurrent_idempotent_calculation_submissions_deduplicate():
    """BUG-M20-007: Concurrent CalculationEngineService.submit_run burst with shared idempotency_key must deduplicate to 1 run_id without IntegrityError."""
    import asyncio
    await init_db()
    tag = uuid.uuid4().hex[:6].upper()
    calc_type = f"REG_CONC_{tag}"
    idem = f"REG_IDEM_{tag}"

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        await client.post(
            "/api/v1/calculations/definitions",
            json={"calculation_type": calc_type, "owner_module": "M12", "description": "BUG-M20-007 guard"},
        )
        responses = await asyncio.gather(
            *(
                client.post(
                    "/api/v1/calculations",
                    json={"calculation_type": calc_type, "portfolio_id": f"PORT_{tag}", "idempotency_key": idem},
                )
                for _ in range(6)
            )
        )
        assert all(r.status_code == 200 for r in responses)
        assert len({r.json()["run_id"] for r in responses}) == 1


@pytest.mark.regression
def test_all_registered_defects_have_matching_regression_test_functions():
    """Verify every defect in CONFIRMED_DEFECT_REGISTRY maps to an executable test function in this module."""
    g = globals()
    for defect_id, record in CONFIRMED_DEFECT_REGISTRY.items():
        assert record.regression_test_id in g, (
            f"Defect {defect_id} references missing test function {record.regression_test_id}"
        )
