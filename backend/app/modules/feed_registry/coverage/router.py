"""FastAPI Router for the Unified Data Coverage Registry."""
from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.feed_registry.coverage.models import CoverageStatus, LicenseStatus
from backend.app.modules.feed_registry.coverage.schemas import (
    CoverageEntryCreate,
    CoverageEntryResponse,
    CoverageFieldRuleCreate,
    CoverageFieldRuleResponse,
    CoverageMatrixSummary,
    FieldAuthorityResolution,
)
from backend.app.modules.feed_registry.coverage.service import DataCoverageService

router = APIRouter(prefix="/api/v1/data-coverage", tags=["M01-M03 Unified Data Coverage"])


@router.post("/entries", response_model=CoverageEntryResponse)
async def register_coverage_entry(
    payload: CoverageEntryCreate,
    db: AsyncSession = Depends(get_db),
):
    """Register a multi-asset data coverage entry."""
    return await DataCoverageService.register_coverage(db, payload)


@router.post("/seed-defaults", response_model=List[CoverageEntryResponse])
async def seed_default_coverage_entries(db: AsyncSession = Depends(get_db)):
    """Idempotently populate baseline M01-M08 coverage matrix entries if empty."""
    return await DataCoverageService.seed_default_entries(db)


@router.get("/matrix", response_model=List[CoverageEntryResponse])
async def query_coverage_matrix(
    asset_class: Optional[str] = Query(default=None),
    geography: Optional[str] = Query(default=None),
    instrument_id: Optional[str] = Query(default=None),
    dataset_name: Optional[str] = Query(default=None),
    provider_code: Optional[str] = Query(default=None),
    coverage_status: Optional[CoverageStatus] = Query(default=None),
    license_status: Optional[LicenseStatus] = Query(default=None),
    as_of: Optional[datetime] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    """Query the multi-dimensional data coverage matrix."""
    return await DataCoverageService.query_coverage_matrix(
        db,
        asset_class=asset_class,
        geography=geography,
        instrument_id=instrument_id,
        dataset_name=dataset_name,
        provider_code=provider_code,
        coverage_status=coverage_status,
        license_status=license_status,
        as_of=as_of,
    )


@router.get("/summary", response_model=CoverageMatrixSummary)
async def get_coverage_summary(db: AsyncSession = Depends(get_db)):
    """Get summary counts across all coverage statuses, asset classes, and geographies."""
    return await DataCoverageService.get_summary(db)


@router.post("/field-rules", response_model=CoverageFieldRuleResponse)
async def upsert_field_rule(
    payload: CoverageFieldRuleCreate,
    db: AsyncSession = Depends(get_db),
):
    """Define or update the authoritative provider rule for a specific field."""
    return await DataCoverageService.upsert_field_rule(db, payload)


@router.get("/resolve-field", response_model=FieldAuthorityResolution)
async def resolve_field_authority(
    asset_class: str = Query(...),
    geography: str = Query(...),
    dataset_name: str = Query(...),
    field_name: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """Resolve the authoritative provider and coverage status for a specific field."""
    return await DataCoverageService.resolve_field_authority(
        db,
        asset_class=asset_class,
        geography=geography,
        dataset_name=dataset_name,
        field_name=field_name,
    )
