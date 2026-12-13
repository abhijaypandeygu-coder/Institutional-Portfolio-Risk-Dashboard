"""Service layer for M21 Methodology Documentation, VaR Backtesting & Validation."""
from decimal import Decimal
from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.risk_governance.validation.backtest_math import (
    compute_var_backtest_statistics,
)
from backend.app.modules.risk_governance.validation.models import (
    ModelValidationRecord,
    RiskMethodologyDoc,
    RiskMethodologyVersion,
    VarBacktestRecord,
)
from backend.app.modules.risk_governance.validation.schemas import (
    MethodologyDocCreate,
    ModelValidationCreate,
    VarBacktestRequest,
)


class RiskValidationService:
    """Manages versioned methodology docs, VaR backtesting, and independent validation."""

    @staticmethod
    async def publish_methodology(
        db: AsyncSession, payload: MethodologyDocCreate
    ) -> RiskMethodologyVersion:
        code = payload.methodology_code.upper()
        doc = (
            await db.execute(
                select(RiskMethodologyDoc).where(RiskMethodologyDoc.methodology_code == code)
            )
        ).scalar_one_or_none()
        if doc is None:
            doc = RiskMethodologyDoc(
                methodology_code=code,
                methodology_name=payload.methodology_name,
                current_version=1,
                approval_status=payload.approval_status.upper(),
            )
            db.add(doc)
            await db.flush()
            ver_num = 1
        else:
            ver_num = doc.current_version + 1
            doc.current_version = ver_num
            doc.methodology_name = payload.methodology_name
            doc.approval_status = payload.approval_status.upper()

        ver = RiskMethodologyVersion(
            methodology_id=doc.methodology_id,
            version_number=ver_num,
            purpose=payload.purpose,
            risk_measured=payload.risk_measured,
            mathematical_definition=payload.mathematical_definition,
            formula=payload.formula,
            input_data=payload.input_data,
            loss_convention=payload.loss_convention,
            estimation_process=payload.estimation_process,
            confidence_level_treatment=payload.confidence_level_treatment,
            holding_period_treatment=payload.holding_period_treatment,
            lookback_configuration=payload.lookback_configuration,
            distribution_assumptions=payload.distribution_assumptions,
            missing_data_treatment=payload.missing_data_treatment,
            parameter_estimation=payload.parameter_estimation,
            portfolio_valuation_requirements=payload.portfolio_valuation_requirements,
            limitations=payload.limitations,
            known_weaknesses=payload.known_weaknesses,
            numerical_implementation=payload.numerical_implementation,
            validation_methodology=payload.validation_methodology,
            backtesting_requirements=payload.backtesting_requirements,
            approval_status=payload.approval_status.upper(),
            change_description=payload.change_description,
            created_by=payload.created_by,
        )
        db.add(ver)
        await db.flush()
        await db.refresh(ver)
        return ver

    @staticmethod
    async def list_methodologies(db: AsyncSession) -> List[RiskMethodologyDoc]:
        res = await db.execute(
            select(RiskMethodologyDoc).order_by(RiskMethodologyDoc.methodology_code)
        )
        return list(res.scalars().all())

    @staticmethod
    async def get_methodology_versions(
        db: AsyncSession, methodology_id: str
    ) -> List[RiskMethodologyVersion]:
        res = await db.execute(
            select(RiskMethodologyVersion)
            .where(RiskMethodologyVersion.methodology_id == methodology_id)
            .order_by(RiskMethodologyVersion.version_number.desc())
        )
        return list(res.scalars().all())

    @staticmethod
    async def run_var_backtest(
        db: AsyncSession, req: VarBacktestRequest
    ) -> VarBacktestRecord:
        stats = compute_var_backtest_statistics(
            predicted_var=req.predicted_var,
            realized_losses=req.realized_losses,
            confidence_level=float(req.confidence_level),
            dates=req.dates,
        )
        rec = VarBacktestRecord(
            portfolio_id=req.portfolio_id,
            methodology_code=req.methodology_code.upper(),
            confidence_level=req.confidence_level,
            observation_count=stats["observation_count"],
            exception_count=stats["exception_count"],
            observed_exception_rate=Decimal(str(round(stats["observed_exception_rate"], 6))),
            kupiec_lr_pof=Decimal(str(round(stats["kupiec_lr_pof"], 6))),
            kupiec_p_value=Decimal(str(round(stats["kupiec_p_value"], 6))),
            christoffersen_lr_ind=Decimal(str(round(stats["christoffersen_lr_ind"], 6))),
            christoffersen_p_value=Decimal(str(round(stats["christoffersen_p_value"], 6))),
            conditional_coverage_lr_cc=Decimal(str(round(stats["conditional_coverage_lr_cc"], 6))),
            conditional_coverage_p_value=Decimal(str(round(stats["conditional_coverage_p_value"], 6))),
            details_json={
                "expected_exceptions": stats["expected_exceptions"],
                "max_consecutive_exceptions": stats["max_consecutive_exceptions"],
                "transitions": stats["transitions"],
                "exceptions": stats["exceptions"],
            },
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def record_validation(
        db: AsyncSession, payload: ModelValidationCreate
    ) -> ModelValidationRecord:
        rec = ModelValidationRecord(
            methodology_code=payload.methodology_code.upper(),
            model_version=payload.model_version,
            validation_type=payload.validation_type.upper(),
            passed=payload.passed,
            discrepancy_detected=payload.discrepancy_detected,
            validator_identity=payload.validator_identity,
            evidence_summary=payload.evidence_summary,
            limitations_noted=payload.limitations_noted,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def list_validations(
        db: AsyncSession, methodology_code: Optional[str] = None
    ) -> List[ModelValidationRecord]:
        stmt = select(ModelValidationRecord)
        if methodology_code:
            stmt = stmt.where(
                ModelValidationRecord.methodology_code == methodology_code.upper()
            )
        res = await db.execute(stmt.order_by(ModelValidationRecord.created_at.desc()))
        return list(res.scalars().all())
