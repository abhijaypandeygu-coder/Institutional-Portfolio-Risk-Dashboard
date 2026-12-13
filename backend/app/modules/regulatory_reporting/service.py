"""Service layer for M23 Regulatory Reporting, Approval & Submission Tracking."""
from datetime import datetime, timezone
from typing import List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.regulatory_reporting.models import (
    RegulatoryObligation,
    RegulatoryReportRun,
    RegulatoryReportStatus,
    RegulatoryTemplate,
)
from backend.app.modules.regulatory_reporting.schemas import (
    ObligationCreate,
    ReportGenerateRequest,
    ReportSubmitRequest,
    TemplateCreate,
)


class RegulatoryReportingService:
    """Manages configurable regulatory obligations, templates, validation, approval, and submission."""

    @staticmethod
    async def create_obligation(
        db: AsyncSession, payload: ObligationCreate
    ) -> RegulatoryObligation:
        obl = RegulatoryObligation(
            obligation_code=payload.obligation_code.upper(),
            framework_name=payload.framework_name,
            jurisdiction=payload.jurisdiction.upper(),
            regulatory_authority=payload.regulatory_authority,
            legal_entity=payload.legal_entity,
            reporting_frequency=payload.reporting_frequency.upper(),
            retention_days=payload.retention_days,
            compliance_owner=payload.compliance_owner,
        )
        db.add(obl)
        await db.flush()
        await db.refresh(obl)
        return obl

    @staticmethod
    async def create_template(
        db: AsyncSession, payload: TemplateCreate
    ) -> RegulatoryTemplate:
        tmpl = RegulatoryTemplate(**payload.model_dump())
        db.add(tmpl)
        await db.flush()
        await db.refresh(tmpl)
        return tmpl

    @staticmethod
    async def generate_report(
        db: AsyncSession, req: ReportGenerateRequest
    ) -> RegulatoryReportRun:
        tmpl = (
            await db.execute(
                select(RegulatoryTemplate).where(RegulatoryTemplate.template_id == req.template_id)
            )
        ).scalar_one()

        errors: List[str] = []
        for rf in tmpl.required_fields:
            if rf not in req.reported_values or req.reported_values[rf] is None:
                errors.append(f"Missing required regulatory field: {rf}")

        passed = len(errors) == 0
        status = (
            RegulatoryReportStatus.GENERATED.value
            if passed
            else RegulatoryReportStatus.VALIDATION_FAILED.value
        )

        rec = RegulatoryReportRun(
            obligation_id=req.obligation_id,
            template_id=req.template_id,
            template_schema_version=tmpl.schema_version,
            portfolio_id=req.portfolio_id,
            reporting_period=req.reporting_period,
            cutoff_date=req.cutoff_date,
            currency=req.currency.upper(),
            reported_values=req.reported_values,
            estimated_fields=req.estimated_fields,
            unavailable_fields=req.unavailable_fields,
            evidence_references=req.evidence_references,
            validation_passed=passed,
            validation_errors=errors,
            status=status,
            prepared_by=req.prepared_by,
            resubmission_of_report_id=req.resubmission_of_report_id,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def approve_report(
        db: AsyncSession, report_id: str, approver_id: str
    ) -> RegulatoryReportRun:
        rec = (
            await db.execute(
                select(RegulatoryReportRun).where(RegulatoryReportRun.report_id == report_id)
            )
        ).scalar_one()
        if not rec.validation_passed:
            raise ValueError("Cannot approve regulatory report with validation failures.")
        if approver_id == rec.prepared_by:
            raise ValueError("Separation of duties: report preparer cannot approve their own report.")
        rec.approved_by = approver_id
        rec.status = RegulatoryReportStatus.READY_FOR_SUBMISSION.value
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def record_submission(
        db: AsyncSession, report_id: str, req: ReportSubmitRequest
    ) -> RegulatoryReportRun:
        rec = (
            await db.execute(
                select(RegulatoryReportRun).where(RegulatoryReportRun.report_id == report_id)
            )
        ).scalar_one()
        if rec.status != RegulatoryReportStatus.READY_FOR_SUBMISSION.value:
            raise ValueError("Report must be approved and READY_FOR_SUBMISSION before recording submission.")
        rec.submitted_by = req.submitted_by
        rec.submission_evidence_ref = req.submission_evidence_ref
        rec.submitted_at = datetime.now(timezone.utc)
        rec.status = (
            RegulatoryReportStatus.RESUBMITTED.value
            if rec.resubmission_of_report_id
            else RegulatoryReportStatus.SUBMITTED.value
        )
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def list_obligations(db: AsyncSession) -> List[RegulatoryObligation]:
        return list((await db.execute(select(RegulatoryObligation))).scalars().all())

    @staticmethod
    async def list_reports(db: AsyncSession) -> List[RegulatoryReportRun]:
        return list(
            (await db.execute(select(RegulatoryReportRun).order_by(RegulatoryReportRun.created_at.desc())))
            .scalars()
            .all()
        )
