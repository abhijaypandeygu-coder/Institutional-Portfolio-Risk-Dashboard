"""FastAPI Router for M03.04 Source-of-Truth & Conflict Resolution."""
from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.market_data_quality.source_authority.schemas import (
    ResolveSourceRequest,
    SourceAuthorityCreate,
    SourceAuthorityResponse,
    SourceConflictResponse,
)
from backend.app.modules.market_data_quality.source_authority.service import (
    SourceAuthorityService,
)

router = APIRouter(prefix="/api/v1/data-quality", tags=["M03.04 Source-of-Truth & Conflicts"])


@router.post("/source-authority", response_model=SourceAuthorityResponse)
async def register_source_authority(
    payload: SourceAuthorityCreate, db: AsyncSession = Depends(get_db)
):
    return await SourceAuthorityService.register_authority(db, payload)


@router.get("/source-authority", response_model=List[SourceAuthorityResponse])
async def list_source_authorities(db: AsyncSession = Depends(get_db)):
    return await SourceAuthorityService.list_authorities(db)


@router.post("/source-authority/resolve")
async def resolve_source_observation(
    payload: ResolveSourceRequest, db: AsyncSession = Depends(get_db)
):
    return await SourceAuthorityService.resolve_observation(db, payload)


@router.get("/source-conflicts", response_model=List[SourceConflictResponse])
async def list_source_conflicts(db: AsyncSession = Depends(get_db)):
    return await SourceAuthorityService.list_conflicts(db)
