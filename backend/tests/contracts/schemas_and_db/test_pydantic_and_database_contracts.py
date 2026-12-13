"""M29.03 & M29.04 Pydantic null/zero/enum contracts and SQLAlchemy/PostgreSQL schema contracts."""
from datetime import datetime, timezone
from decimal import Decimal
from pydantic import ValidationError
import pytest
from sqlalchemy import inspect, text
from sqlalchemy.ext.asyncio import AsyncEngine

from backend.app.core.database import Base, engine, init_db
from backend.app.modules.dashboard_visualization.explainable_ux.contracts import (
    ExplainableMetricEnvelope,
    FreshnessState,
    ValidationBadgeState,
    ValueState,
)
from backend.app.modules.feed_registry.schemas import FeedCreate
from backend.app.modules.quality_validation.contract_testing import (
    audit_authoritative_financial_columns,
)


@pytest.mark.contract
@pytest.mark.schema_contract
def test_null_missing_and_zero_financial_value_semantics_are_distinct():
    """Verify missing/unavailable financial metrics never serialize as 0.0 and enums reject unknown states."""
    ts = datetime(2026, 6, 15, 14, 30, tzinfo=timezone.utc)
    missing_metric = ExplainableMetricEnvelope(
        metric_id="VAR_99_1D",
        metric_name="1-Day 99% Historical VaR",
        owning_module="M12",
        value=None,
        unit="USD",
        currency="USD",
        sign_convention="LOSS_POSITIVE",
        value_state=ValueState.MISSING,
        freshness_state=FreshnessState.MISSING,
        calculation_timestamp=ts,
        model_id="MDL_HIST_VAR",
        model_version="2.0.0",
        methodology="METH_HIST_VAR_V2",
        validation_status=ValidationBadgeState.UNAVAILABLE,
        definition="1-Day 99% historical simulation Value-at-Risk",
    )
    zero_metric = ExplainableMetricEnvelope(
        metric_id="NET_EXPOSURE",
        metric_name="Net Exposure",
        owning_module="M11",
        value=0.0,
        unit="USD",
        currency="USD",
        sign_convention="DIRECTIONAL_SIGNED",
        value_state=ValueState.CALCULATED,
        freshness_state=FreshnessState.FRESH,
        calculation_timestamp=ts,
        model_id="MDL_EXPOSURE",
        model_version="1.0.0",
        methodology="METH_EXP_GROSS_NET_V1",
        validation_status=ValidationBadgeState.VALIDATED,
        definition="Long market value minus absolute short market value",
    )

    missing_json = missing_metric.model_dump(mode="json")
    zero_json = zero_metric.model_dump(mode="json")
    assert missing_json["value"] is None and missing_json["value_state"] == "MISSING"
    assert zero_json["value"] == 0.0 and zero_json["value_state"] == "CALCULATED"
    assert missing_json["calculation_timestamp"].endswith(("Z", "+00:00"))

    with pytest.raises(ValidationError):
        ExplainableMetricEnvelope(
            **{**zero_json, "value_state": "FABRICATED_STATE"}
        )


@pytest.mark.contract
@pytest.mark.schema_contract
def test_nested_pydantic_constraints_and_enum_validation():
    """Verify nested FeedCapabilities range bounds, regex normalization, and enum enforcement."""
    valid = FeedCreate(
        feed_code="  nse_l2_feed  ",
        feed_name="NSE Level 2 Stream",
        category="DIRECT_EXCHANGE",
        asset_class="EQUITIES",
        transport_protocol="WEBSOCKET",
        capabilities={"depth": 20, "tick_by_tick": True},
    )
    assert valid.feed_code == "NSE_L2_FEED"
    assert valid.capabilities.depth == 20

    # Nested depth > 50 must fail
    with pytest.raises(ValidationError):
        FeedCreate(
            feed_code="BAD_DEPTH",
            feed_name="Invalid Depth Feed",
            category="DIRECT_EXCHANGE",
            transport_protocol="WEBSOCKET",
            capabilities={"depth": 100},
        )

    # Unsupported enum value must fail
    with pytest.raises(ValidationError):
        FeedCreate(
            feed_code="BAD_CAT",
            feed_name="Invalid Category",
            category="UNLICENSED_SCRAPER",
            transport_protocol="WEBSOCKET",
        )


@pytest.mark.contract
@pytest.mark.db_contract
async def test_sqlalchemy_financial_precision_and_fk_relationship_contracts():
    """Verify authoritative financial columns never use binary Float and live DB schema aligns with metadata."""
    await init_db()
    float_violations = audit_authoritative_financial_columns(Base.metadata.tables)
    assert float_violations == [], f"Binary Float financial column violations: {float_violations}"

    # Verify Foreign Key contracts across key parent/child tables
    fk_pairs = [
        ("feed_config_versions", "feed_registry.id"),
        ("m05_position_snapshots", "m05_position_books.position_id"),
        ("m14_export_artifacts", "m14_export_jobs.id"),
    ]
    for child_table, expected_target in fk_pairs:
        tbl = Base.metadata.tables[child_table]
        targets = {fk.target_fullname for col in tbl.columns for fk in col.foreign_keys}
        assert expected_target in targets, f"Missing FK {expected_target} on {child_table}"

    # Inspect live database tables & primary keys against SQLAlchemy metadata
    async with engine.connect() as conn:
        live_tables = await conn.run_sync(lambda sc: set(inspect(sc).get_table_names()))
        for required_tbl in ("feed_registry", "m04_instruments", "m05_portfolios", "m05_position_books", "m14_export_jobs"):
            assert required_tbl in live_tables


@pytest.mark.contract
@pytest.mark.db_contract
@pytest.mark.postgres_integration
async def test_postgresql_information_schema_numeric_alignment(
    contract_postgres_engine: AsyncEngine,
):
    """Verify PostgreSQL information_schema maps authoritative SQLAlchemy Numeric columns to numeric."""
    await init_db()
    async with contract_postgres_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        rows = (
            await conn.execute(
                text(
                    "SELECT column_name, data_type FROM information_schema.columns "
                    "WHERE table_name = 'm05_position_snapshots' "
                    "AND column_name IN ('net_signed_quantity', 'settled_quantity')"
                )
            )
        ).fetchall()
        assert len(rows) == 2
        assert all(r.data_type == "numeric" for r in rows)
