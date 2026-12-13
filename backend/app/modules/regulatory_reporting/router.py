"""FastAPI Router for M23 Regulatory Reporting & Recordkeeping."""
from typing import List
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.database import get_db
from backend.app.modules.regulatory_reporting.schemas import (
    ObligationCreate,
    ObligationResponse,
    ReportApproveRequest,
    ReportGenerateRequest,
    ReportResponse,
    ReportSubmitRequest,
    TemplateCreate,
    TemplateResponse,
)
from backend.app.modules.regulatory_reporting.service import RegulatoryReportingService

router = APIRouter(prefix="/api/v1/regulatory", tags=["M23 Regulatory Reporting & Recordkeeping"])


@router.post("/obligations", response_model=ObligationResponse)
async def create_obligation(
    payload: ObligationCreate, db: AsyncSession = Depends(get_db)
):
    return await RegulatoryReportingService.create_obligation(db, payload)


@router.get("/obligations", response_model=List[ObligationResponse])
async def list_obligations(db: AsyncSession = Depends(get_db)):
    return await RegulatoryReportingService.list_obligations(db)


@router.post("/templates", response_model=TemplateResponse)
async def create_template(
    payload: TemplateCreate, db: AsyncSession = Depends(get_db)
):
    return await RegulatoryReportingService.create_template(db, payload)


@router.post("/reports/generate", response_model=ReportResponse)
async def generate_report(
    payload: ReportGenerateRequest, db: AsyncSession = Depends(get_db)
):
    return await RegulatoryReportingService.generate_report(db, payload)


@router.get("/reports", response_model=List[ReportResponse])
async def list_reports(db: AsyncSession = Depends(get_db)):
    return await RegulatoryReportingService.list_reports(db)


@router.post("/reports/{report_id}/approve", response_model=ReportResponse)
async def approve_report(
    report_id: str, payload: ReportApproveRequest, db: AsyncSession = Depends(get_db)
):
    try:
        return await RegulatoryReportingService.approve_report(db, report_id, payload.approver_id)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/reports/{report_id}/submit", response_model=ReportResponse)
async def submit_report(
    report_id: str, payload: ReportSubmitRequest, db: AsyncSession = Depends(get_db)
):
    try:
        return await RegulatoryReportingService.record_submission(db, report_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
