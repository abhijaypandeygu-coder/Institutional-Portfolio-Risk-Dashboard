"""M30 Scale, Capacity Targets, Freshness & Benchmark Router."""
from __future__ import annotations

from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.operational_resilience.scale_and_latency import (
    BenchmarkExecutionRecord,
    CapacityTargetRecord,
    CapacityWorkloadProfile,
    DataFreshnessPolicy,
)

router = APIRouter(tags=["M30 Scale, Capacity & Latency Management"])


@router.get("/api/v1/capacity/overview")
async def get_capacity_overview(db: AsyncSession = Depends(get_db)) -> Dict[str, Any]:
    profiles = (await db.execute(select(func.count(CapacityWorkloadProfile.id)))).scalar_one()
    targets = (await db.execute(select(func.count(CapacityTargetRecord.id)))).scalar_one()
    breached_targets = (
        await db.execute(
            select(func.count(CapacityTargetRecord.id)).where(
                CapacityTargetRecord.status.in_(["WARNING", "CRITICAL"])
            )
        )
    ).scalar_one()
    freshness_policies = (await db.execute(select(func.count(DataFreshnessPolicy.id)))).scalar_one()
    benchmarks = (await db.execute(select(func.count(BenchmarkExecutionRecord.id)))).scalar_one()
    regressions = (
        await db.execute(
            select(func.count(BenchmarkExecutionRecord.id)).where(
                BenchmarkExecutionRecord.regression_detected == True  # noqa: E712
            )
        )
    ).scalar_one()

    return {
        "workload_profiles": profiles,
        "capacity_targets": targets,
        "targets_warning_or_critical": breached_targets,
        "freshness_policies": freshness_policies,
        "benchmarks_executed": benchmarks,
        "performance_regressions": regressions,
    }


@router.get("/api/v1/capacity/targets")
async def list_capacity_targets(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(CapacityTargetRecord))).scalars().all()
    return [
        {
            "target_id": r.target_id,
            "target_name": r.target_name,
            "dimension": r.dimension,
            "configured_target": r.configured_target,
            "tested_capacity": r.tested_capacity,
            "current_utilization": r.current_utilization,
            "unit": r.unit,
            "status": r.status,
        }
        for r in rows
    ]


@router.get("/api/v1/freshness/policies")
async def list_freshness_policies(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(DataFreshnessPolicy))).scalars().all()
    return [
        {
            "policy_id": r.policy_id,
            "data_category": r.data_category,
            "expected_refresh_seconds": r.expected_refresh_seconds,
            "max_acceptable_age_seconds": r.max_acceptable_age_seconds,
            "block_calculation_on_stale": r.block_calculation_on_stale,
        }
        for r in rows
    ]


@router.get("/api/v1/performance/benchmarks")
async def list_benchmark_executions(db: AsyncSession = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = (await db.execute(select(BenchmarkExecutionRecord))).scalars().all()
    return [
        {
            "benchmark_id": r.benchmark_id,
            "workflow_name": r.workflow_name,
            "workload_profile": r.workload_profile,
            "iterations": r.iterations,
            "ops_per_sec": r.ops_per_sec,
            "p50_ms": r.p50_ms,
            "p95_ms": r.p95_ms,
            "p99_ms": r.p99_ms,
            "regression_detected": r.regression_detected,
        }
        for r in rows
    ]
