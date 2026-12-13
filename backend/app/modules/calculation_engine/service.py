"""Service layer for M20 Calculation Engine, DAG, Snapshots & Recalculation."""
import asyncio
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import weakref
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

_IDEMPOTENCY_LOCKS: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Lock]" = (
    weakref.WeakKeyDictionary()
)


def _get_idempotency_lock() -> asyncio.Lock:
    loop = asyncio.get_running_loop()
    lock = _IDEMPOTENCY_LOCKS.get(loop)
    if lock is None:
        lock = asyncio.Lock()
        _IDEMPOTENCY_LOCKS[loop] = lock
    return lock

from backend.app.modules.calculation_engine.dag_engine import (
    find_downstream_impacted,
    topological_sort_dag,
)
from backend.app.modules.calculation_engine.determinism import (
    compute_canonical_hash,
    get_environment_manifest,
)
from backend.app.modules.calculation_engine.lifecycle import validate_transition
from backend.app.modules.calculation_engine.models import (
    CalculationDefinition,
    CalculationDependencyEdge,
    CalculationRun,
    CalculationSnapshot,
    CalculationStatus,
    ExecutionMode,
)
from backend.app.modules.calculation_engine.schemas import (
    CalculationDefinitionCreate,
    CalculationRunCompleteRequest,
    CalculationRunSubmitRequest,
    IncrementalInvalidateRequest,
    IntradayEventRequest,
)


def _utc(dt: Optional[datetime]) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class CalculationEngineService:
    """Orchestrates calculation definitions, jobs, DAGs, intraday gating, and immutable snapshots."""

    @staticmethod
    async def register_definition(
        db: AsyncSession, payload: CalculationDefinitionCreate
    ) -> CalculationDefinition:
        defn = CalculationDefinition(
            calculation_type=payload.calculation_type.upper(),
            owner_module=payload.owner_module.upper(),
            description=payload.description,
            required_inputs=payload.required_inputs,
            upstream_dependencies=[u.upper() for u in payload.upstream_dependencies],
            default_timeout_seconds=payload.default_timeout_seconds,
            supports_incremental=payload.supports_incremental,
        )
        db.add(defn)
        await db.flush()
        await db.refresh(defn)
        return defn

    @staticmethod
    async def list_definitions(db: AsyncSession) -> List[CalculationDefinition]:
        res = await db.execute(
            select(CalculationDefinition).order_by(CalculationDefinition.calculation_type)
        )
        return list(res.scalars().all())

    @staticmethod
    async def submit_run(
        db: AsyncSession, req: CalculationRunSubmitRequest
    ) -> CalculationRun:
        if req.idempotency_key:
            async with _get_idempotency_lock():
                return await CalculationEngineService._submit_run_inner(db, req, commit_for_idempotency=True)
        return await CalculationEngineService._submit_run_inner(db, req, commit_for_idempotency=False)

    @staticmethod
    async def _submit_run_inner(
        db: AsyncSession,
        req: CalculationRunSubmitRequest,
        *,
        commit_for_idempotency: bool = False,
    ) -> CalculationRun:
        if req.idempotency_key:
            existing = (
                await db.execute(
                    select(CalculationRun).where(
                        CalculationRun.idempotency_key == req.idempotency_key
                    )
                )
            ).scalar_one_or_none()
            if existing is not None:
                return existing

        initial_status = (
            CalculationStatus.WAITING_FOR_DEPENDENCIES
            if req.upstream_run_ids
            else CalculationStatus.QUEUED
        )
        run = CalculationRun(
            idempotency_key=req.idempotency_key,
            calculation_type=req.calculation_type.upper(),
            execution_mode=req.execution_mode.value,
            priority=req.priority,
            portfolio_id=req.portfolio_id,
            instrument_id=req.instrument_id,
            valuation_date=req.valuation_date,
            model_id=req.model_id,
            model_version=req.model_version,
            methodology_version=req.methodology_version,
            random_seed=req.random_seed,
            status=initial_status.value,
            requested_by=req.requested_by,
            input_references=req.input_references,
            parameters=req.parameters,
        )
        try:
            db.add(run)
            await db.flush()

            for up_id in req.upstream_run_ids:
                db.add(
                    CalculationDependencyEdge(
                        upstream_run_id=up_id,
                        downstream_run_id=run.run_id,
                    )
                )
            await db.flush()

            # Validate entire DAG has no cycles
            all_runs = [
                r.run_id
                for r in (await db.execute(select(CalculationRun))).scalars().all()
            ]
            all_edges = [
                (e.upstream_run_id, e.downstream_run_id)
                for e in (await db.execute(select(CalculationDependencyEdge))).scalars().all()
            ]
            topological_sort_dag(all_runs, all_edges)

            if commit_for_idempotency:
                await db.commit()
            await db.refresh(run)
            return run
        except IntegrityError:
            await db.rollback()
            if req.idempotency_key:
                winner = (
                    await db.execute(
                        select(CalculationRun).where(
                            CalculationRun.idempotency_key == req.idempotency_key
                        )
                    )
                ).scalar_one_or_none()
                if winner is not None:
                    return winner
            raise

    @staticmethod
    async def start_run(db: AsyncSession, run_id: str) -> CalculationRun:
        run = (
            await db.execute(select(CalculationRun).where(CalculationRun.run_id == run_id))
        ).scalar_one()

        # Verify all upstream dependencies are completed
        edges = list(
            (
                await db.execute(
                    select(CalculationDependencyEdge).where(
                        CalculationDependencyEdge.downstream_run_id == run_id
                    )
                )
            )
            .scalars()
            .all()
        )
        if edges:
            up_ids = [e.upstream_run_id for e in edges]
            ups = list(
                (
                    await db.execute(
                        select(CalculationRun).where(CalculationRun.run_id.in_(up_ids))
                    )
                )
                .scalars()
                .all()
            )
            for u in ups:
                if u.status not in (
                    CalculationStatus.COMPLETED.value,
                    CalculationStatus.COMPLETED_WITH_WARNINGS.value,
                ):
                    raise ValueError(
                        f"Blocked by upstream dependency {u.run_id} in status {u.status}."
                    )

        validate_transition(CalculationStatus(run.status), CalculationStatus.RUNNING)
        run.status = CalculationStatus.RUNNING.value
        run.started_at = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(run)
        return run

    @staticmethod
    async def complete_run(
        db: AsyncSession, run_id: str, payload: CalculationRunCompleteRequest
    ) -> CalculationSnapshot:
        run = (
            await db.execute(select(CalculationRun).where(CalculationRun.run_id == run_id))
        ).scalar_one()
        target = (
            CalculationStatus.COMPLETED_WITH_WARNINGS
            if payload.warnings
            else CalculationStatus.COMPLETED
        )
        validate_transition(CalculationStatus(run.status), target)

        now = datetime.now(timezone.utc)
        run.status = target.value
        run.completed_at = now
        run.output_references = payload.output_references
        run.warnings = payload.warnings
        if payload.duration_ms is not None:
            run.duration_ms = payload.duration_ms
        elif run.started_at is not None:
            run.duration_ms = int((now - _utc(run.started_at)).total_seconds() * 1000)

        env = get_environment_manifest()
        rng_cfg = (
            {"random_seed": run.random_seed, "bit_generator": "PCG64"}
            if run.random_seed is not None
            else {}
        )
        out_hash = compute_canonical_hash(
            {
                "inputs": run.input_references,
                "parameters": run.parameters,
                "model_version": run.model_version,
                "outputs": payload.outputs_summary,
            }
        )
        snap = CalculationSnapshot(
            run_id=run.run_id,
            calculation_type=run.calculation_type,
            portfolio_id=run.portfolio_id,
            valuation_date=run.valuation_date,
            model_id=run.model_id,
            model_version=run.model_version,
            input_snapshot=run.input_references,
            parameter_config=run.parameters,
            rng_config=rng_cfg,
            environment_manifest=env,
            outputs_summary=payload.outputs_summary,
            output_hash=out_hash,
            is_immutable=True,
        )
        db.add(snap)
        await db.flush()
        await db.refresh(snap)
        return snap

    @staticmethod
    async def fail_run(db: AsyncSession, run_id: str, error_message: str) -> CalculationRun:
        run = (
            await db.execute(select(CalculationRun).where(CalculationRun.run_id == run_id))
        ).scalar_one()
        validate_transition(CalculationStatus(run.status), CalculationStatus.FAILED)
        run.status = CalculationStatus.FAILED.value
        run.error_message = error_message
        run.completed_at = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(run)
        return run

    @staticmethod
    async def retry_run(db: AsyncSession, run_id: str) -> CalculationRun:
        run = (
            await db.execute(select(CalculationRun).where(CalculationRun.run_id == run_id))
        ).scalar_one()
        if run.attempt_number >= run.max_retries + 1:
            raise ValueError("Max retry attempts exceeded.")
        validate_transition(CalculationStatus(run.status), CalculationStatus.QUEUED)
        run.status = CalculationStatus.QUEUED.value
        run.attempt_number += 1
        run.error_message = None
        await db.flush()
        await db.refresh(run)
        return run

    @staticmethod
    async def cancel_run(db: AsyncSession, run_id: str) -> CalculationRun:
        run = (
            await db.execute(select(CalculationRun).where(CalculationRun.run_id == run_id))
        ).scalar_one()
        validate_transition(CalculationStatus(run.status), CalculationStatus.CANCELLED)
        run.status = CalculationStatus.CANCELLED.value
        run.completed_at = datetime.now(timezone.utc)
        await db.flush()
        await db.refresh(run)
        return run

    @staticmethod
    async def evaluate_intraday_event(
        db: AsyncSession, req: IntradayEventRequest
    ) -> Dict[str, Any]:
        """
        Gate intraday recalculation: checks instrument membership, input completeness,
        and data freshness before queuing a calculation run.
        """
        if req.instrument_id not in req.portfolio_instruments:
            return {
                "accepted": False,
                "reason": "Instrument does not belong to target portfolio; event coalesced/ignored.",
            }
        if not req.inputs_complete:
            return {
                "accepted": False,
                "reason": "Required upstream inputs are incomplete; calculation blocked.",
            }
        ref = _utc(req.reference_time)
        age = (ref - _utc(req.event_timestamp)).total_seconds()
        if age > req.max_staleness_seconds:
            return {
                "accepted": False,
                "reason": f"Market event is stale ({int(age)}s > {req.max_staleness_seconds}s limit).",
            }

        run = await CalculationEngineService.submit_run(
            db,
            CalculationRunSubmitRequest(
                calculation_type=req.calculation_type,
                execution_mode=ExecutionMode.INTRADAY,
                priority=1,
                portfolio_id=req.portfolio_id,
                instrument_id=req.instrument_id,
                input_references={"event_timestamp": req.event_timestamp.isoformat()},
            ),
        )
        return {"accepted": True, "run_id": run.run_id, "latency_check_age_seconds": age}

    @staticmethod
    async def invalidate_downstream(
        db: AsyncSession, req: IncrementalInvalidateRequest
    ) -> Dict[str, Any]:
        """M20.07 Selective downstream invalidation without touching unrelated runs."""
        edges = [
            (e.upstream_run_id, e.downstream_run_id)
            for e in (await db.execute(select(CalculationDependencyEdge))).scalars().all()
        ]
        impacted_ids = find_downstream_impacted(req.changed_run_ids, edges)
        runs = list(
            (
                await db.execute(
                    select(CalculationRun).where(CalculationRun.run_id.in_(list(impacted_ids)))
                )
            )
            .scalars()
            .all()
        )
        invalidated: List[str] = []
        for r in runs:
            if r.status in (
                CalculationStatus.COMPLETED.value,
                CalculationStatus.COMPLETED_WITH_WARNINGS.value,
            ):
                r.status = CalculationStatus.STALE.value
                r.invalidation_reason = req.reason
                invalidated.append(r.run_id)
        await db.flush()
        return {"invalidated_run_ids": sorted(invalidated), "count": len(invalidated)}

    @staticmethod
    async def compare_snapshots(
        db: AsyncSession, snapshot_id_a: str, snapshot_id_b: str
    ) -> Dict[str, Any]:
        a = (
            await db.execute(
                select(CalculationSnapshot).where(CalculationSnapshot.snapshot_id == snapshot_id_a)
            )
        ).scalar_one()
        b = (
            await db.execute(
                select(CalculationSnapshot).where(CalculationSnapshot.snapshot_id == snapshot_id_b)
            )
        ).scalar_one()
        return {
            "snapshot_a": a.snapshot_id,
            "snapshot_b": b.snapshot_id,
            "inputs_changed": a.input_snapshot != b.input_snapshot,
            "parameters_changed": a.parameter_config != b.parameter_config,
            "model_version_changed": a.model_version != b.model_version,
            "rng_changed": a.rng_config != b.rng_config,
            "environment_changed": a.environment_manifest != b.environment_manifest,
            "outputs_identical": a.output_hash == b.output_hash,
            "hash_a": a.output_hash,
            "hash_b": b.output_hash,
        }

    @staticmethod
    async def list_runs(db: AsyncSession) -> List[CalculationRun]:
        res = await db.execute(
            select(CalculationRun).order_by(CalculationRun.created_at.desc()).limit(100)
        )
        return list(res.scalars().all())
