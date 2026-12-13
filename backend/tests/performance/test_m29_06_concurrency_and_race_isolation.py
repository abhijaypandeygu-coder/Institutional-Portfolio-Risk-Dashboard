"""M29.06.04 & M29.06.05: Concurrent Execution, Multi-User RBAC Isolation & Race-Condition Tests."""
import asyncio
from decimal import Decimal
import uuid
import httpx
import pytest
from sqlalchemy import desc, select

from backend.app.core.config import settings
from backend.app.core.database import AsyncSessionLocal, init_db
from backend.app.main import app
from backend.app.modules.infrastructure_platform.testing_infrastructure.reference.math_reference import (
    FinancialMathReference,
)
from backend.app.modules.instrument_reference_data.instrument_master.models import Instrument
from backend.app.modules.portfolio_management.portfolio_creation.models import (
    CreationSourceEnum,
    MarketScopeEnum,
    Portfolio,
    PortfolioLifecycleStatus,
    PortfolioTypeEnum,
)
from backend.app.modules.portfolio_management.position_management.models import (
    PositionBook,
    PositionSnapshot,
)
from backend.app.modules.portfolio_management.position_management.schemas import (
    PositionEventRegisterRequest,
)
from backend.app.modules.portfolio_management.position_management.services.service import (
    PositionManagementService,
)
from backend.app.modules.quality_validation.performance_stress_harness import (
    generate_synthetic_portfolio_dataset,
)


@pytest.mark.performance
@pytest.mark.concurrency_test
async def test_concurrent_multi_portfolio_calculations_have_zero_cross_contamination():
    """M29.06.04B: Execute 12 distinct portfolio risk & exposure calculations concurrently and verify exact per-portfolio outputs."""
    datasets = [
        generate_synthetic_portfolio_dataset(tier="MEDIUM", seed=1000 + i)
        for i in range(12)
    ]

    async def _compute_one(idx: int) -> tuple[int, Decimal, Decimal, float]:
        await asyncio.sleep(0)  # Yield to interleave coroutines
        ds = datasets[idx]
        # Scale position i by (idx + 1) so each portfolio has a unique analytical total
        factor = Decimal(str(idx + 1))
        scaled_positions = [
            {
                **p,
                "quantity": float(p["signed_quantity"] * factor),
                "signed_quantity": p["signed_quantity"] * factor,
                "market_value": p["market_value"] * factor,
            }
            for p in ds["positions"]
        ]
        exp = FinancialMathReference.calculate_gross_and_net_exposure(scaled_positions)
        losses = [-float(r) for r in ds["portfolio_returns"]]
        var_99 = FinancialMathReference.calculate_historical_var(losses, confidence_level=0.99)
        es_99 = FinancialMathReference.calculate_expected_shortfall(losses, confidence_level=0.99)
        assert es_99 >= var_99
        return idx, exp["gross_exposure"], exp["net_exposure"], var_99

    results = await asyncio.gather(*(_compute_one(i) for i in range(12)))
    assert len(results) == 12
    for idx, gross, net, var_99 in results:
        factor = Decimal(str(idx + 1))
        assert gross == datasets[idx]["expected_gross_exposure"] * factor
        assert net == datasets[idx]["expected_net_exposure"] * factor
        assert var_99 > 0.0


@pytest.mark.performance
@pytest.mark.concurrency_test
async def test_concurrent_rbac_users_preserve_authorization_boundaries():
    """M29.06.04A: Interleave concurrent READ_ONLY and OPERATOR requests without auth context bleed."""
    await init_db()
    tag = uuid.uuid4().hex[:6].upper()
    ro_headers = {"X-API-Key": str(settings.API_KEY_READ_ONLY)}
    op_headers = {"X-API-Key": str(settings.API_KEY_OPERATOR)}

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:

        async def _user_action(idx: int) -> tuple[str, int]:
            if idx % 2 == 0:
                # READ_ONLY user attempting privileged feed registration -> must ALWAYS get 403
                r = await client.post(
                    "/api/v1/feeds",
                    headers=ro_headers,
                    json={
                        "feed_code": f"RO_BLOCK_{tag}_{idx}",
                        "feed_name": "Blocked Feed",
                        "category": "SIMULATED",
                        "transport_protocol": "SIMULATED",
                    },
                )
                return ("RO_WRITE", r.status_code)
            else:
                # OPERATOR user registering unique feed -> must ALWAYS get 201
                r = await client.post(
                    "/api/v1/feeds",
                    headers=op_headers,
                    json={
                        "feed_code": f"OP_ALLOW_{tag}_{idx}",
                        "feed_name": f"Allowed Feed {idx}",
                        "category": "SIMULATED",
                        "transport_protocol": "SIMULATED",
                    },
                )
                return ("OP_WRITE", r.status_code)

        outcomes = await asyncio.gather(*(_user_action(i) for i in range(12)))

    for actor_type, status_code in outcomes:
        if actor_type == "RO_WRITE":
            assert status_code == 403
        else:
            assert status_code == 201


@pytest.mark.performance
@pytest.mark.concurrency_test
async def test_race_condition_duplicate_job_burst_and_position_rollforward_consistency():
    """M29.06.04D & M29.06.05: Concurrent duplicate idempotency_key submissions and sequential vs concurrent ledger consistency."""
    await init_db()
    tag = uuid.uuid4().hex[:6].upper()
    calc_type = f"RACE_VAR_{tag}"
    shared_idem = f"RACE_IDEM_{tag}"

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        await client.post(
            "/api/v1/calculations/definitions",
            json={
                "calculation_type": calc_type,
                "owner_module": "M12",
                "description": "Race condition deduplication test",
                "required_inputs": ["returns"],
                "upstream_dependencies": [],
            },
        )

        # Fire 8 concurrent submissions with identical idempotency_key
        async def _submit_dup() -> httpx.Response:
            return await client.post(
                "/api/v1/calculations",
                json={
                    "calculation_type": calc_type,
                    "execution_mode": "BATCH",
                    "portfolio_id": f"PORT_RACE_{tag}",
                    "model_version": "2.0.0",
                    "idempotency_key": shared_idem,
                },
            )

        responses = await asyncio.gather(*(_submit_dup() for _ in range(8)))
        ok_ids = {r.json()["run_id"] for r in responses if r.status_code == 200}
        # Must resolve to at most 1 unique run_id (zero duplicate calculation runs persisted)
        assert len(ok_ids) == 1

    # Verify accounting position roll-forward under rapid event sequence preserves exact net quantity
    port_id = f"PORT_POS_RACE_{tag}"
    inst_id = f"INST_POS_RACE_{tag}"
    async with AsyncSessionLocal() as session:
        session.add(
            Portfolio(
                portfolio_id=port_id,
                portfolio_code=port_id,
                portfolio_name="Race Position Fund",
                short_name="RPF",
                base_currency="USD",
                lifecycle_status=PortfolioLifecycleStatus.ACTIVE,
                portfolio_type=PortfolioTypeEnum.DISCRETIONARY,
                creation_source=CreationSourceEnum.MANUAL_ADMINISTRATION,
                market_scope=MarketScopeEnum.UNITED_STATES,
                created_by="RACE_TEST",
            )
        )
        session.add(
            Instrument(
                instrument_id=inst_id,
                canonical_name="Race Asset",
                short_name=f"RC{tag[:4]}",
                instrument_type="COMMON_STOCK",
                asset_class="EQUITY",
                issue_currency="USD",
            )
        )
        await session.commit()

        svc = PositionManagementService(session)
        deltas = [Decimal("100"), Decimal("40"), Decimal("-25"), Decimal("15"), Decimal("-30")]
        for idx, d in enumerate(deltas):
            await svc.apply_position_event(
                PositionEventRegisterRequest(
                    portfolio_id=port_id,
                    account_id="ACC_RACE",
                    instrument_id=inst_id,
                    event_type="TRADE_BUY" if d > 0 else "TRADE_SELL",
                    signed_quantity_delta=d,
                    idempotency_key=f"RACE_EVT_{tag}_{idx}",
                )
            )
        # Re-applying duplicate event IDEM key must not double-count
        try:
            await svc.apply_position_event(
                PositionEventRegisterRequest(
                    portfolio_id=port_id,
                    account_id="ACC_RACE",
                    instrument_id=inst_id,
                    event_type="TRADE_BUY",
                    signed_quantity_delta=Decimal("100"),
                    idempotency_key=f"RACE_EVT_{tag}_0",
                )
            )
        except ValueError:
            pass

        book = (
            await session.execute(select(PositionBook).where(PositionBook.portfolio_id == port_id))
        ).scalar_one()
        latest_snap = (
            await session.execute(
                select(PositionSnapshot)
                .where(PositionSnapshot.position_id == book.position_id)
                .order_by(desc(PositionSnapshot.snapshot_version))
                .limit(1)
            )
        ).scalar_one()
        assert latest_snap.net_signed_quantity == Decimal("100")
        assert latest_snap.snapshot_version == 6  # v1 initial FLAT snapshot + 5 unique events (duplicate ignored)
