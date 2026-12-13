"""Service layer for M21 Model Inventory & Lifecycle."""
from typing import List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.risk_governance.model_inventory.models import (
    GovernedModel,
    GovernedModelVersion,
    ModelVersionStatus,
)
from backend.app.modules.risk_governance.model_inventory.schemas import (
    GovernedModelCreate,
    ModelApproveRequest,
    ModelValidateRequest,
    ModelVersionCreate,
)


class ModelInventoryService:
    """Enforces immutable model versions, independent validation, and approval gates."""

    @staticmethod
    async def register_model(
        db: AsyncSession, payload: GovernedModelCreate
    ) -> GovernedModel:
        mdl = GovernedModel(
            model_code=payload.model_code.upper(),
            model_name=payload.model_name,
            model_category=payload.model_category.upper(),
            model_owner=payload.model_owner,
            model_developer=payload.model_developer,
            intended_use=payload.intended_use,
            prohibited_use=payload.prohibited_use,
            applicable_asset_classes=[a.upper() for a in payload.applicable_asset_classes],
        )
        db.add(mdl)
        await db.flush()
        await db.refresh(mdl)
        return mdl

    @staticmethod
    async def create_version(
        db: AsyncSession, model_id: str, payload: ModelVersionCreate
    ) -> GovernedModelVersion:
        mdl = (
            await db.execute(select(GovernedModel).where(GovernedModel.model_id == model_id))
        ).scalar_one()
        next_ver = mdl.current_version + 1
        mdl.current_version = next_ver
        ver = GovernedModelVersion(
            model_id=model_id,
            version_number=next_ver,
            change_summary=payload.change_summary,
            source_code_revision=payload.source_code_revision,
            parameter_schema=payload.parameter_schema,
            limitations=payload.limitations,
            status=ModelVersionStatus.REGISTERED.value,
        )
        db.add(ver)
        await db.flush()
        await db.refresh(ver)
        return ver

    @staticmethod
    async def validate_version(
        db: AsyncSession, version_id: str, req: ModelValidateRequest
    ) -> GovernedModelVersion:
        ver = (
            await db.execute(
                select(GovernedModelVersion).where(GovernedModelVersion.version_id == version_id)
            )
        ).scalar_one()
        mdl = (
            await db.execute(
                select(GovernedModel).where(GovernedModel.model_id == ver.model_id)
            )
        ).scalar_one()
        if req.validator_id == mdl.model_developer:
            raise ValueError("Separation of duties: model developer cannot independently validate their own model.")
        ver.validator_id = req.validator_id
        ver.validation_passed = req.passed
        ver.status = (
            ModelVersionStatus.VALIDATED.value
            if req.passed
            else ModelVersionStatus.SUSPENDED.value
        )
        await db.flush()
        await db.refresh(ver)
        return ver

    @staticmethod
    async def approve_version(
        db: AsyncSession, version_id: str, req: ModelApproveRequest
    ) -> GovernedModelVersion:
        ver = (
            await db.execute(
                select(GovernedModelVersion).where(GovernedModelVersion.version_id == version_id)
            )
        ).scalar_one()
        mdl = (
            await db.execute(
                select(GovernedModel).where(GovernedModel.model_id == ver.model_id)
            )
        ).scalar_one()
        if not ver.validation_passed or ver.status != ModelVersionStatus.VALIDATED.value:
            raise ValueError("Model version cannot be approved without passing independent validation.")
        if req.approver_id == mdl.model_developer:
            raise ValueError("Separation of duties: model developer cannot approve their own model.")

        ver.approver_id = req.approver_id
        ver.effective_date = req.effective_date
        ver.status = (
            ModelVersionStatus.PRODUCTION.value
            if req.promote_to_production
            else ModelVersionStatus.APPROVED.value
        )
        await db.flush()
        await db.refresh(ver)
        return ver

    @staticmethod
    async def retire_version(
        db: AsyncSession, version_id: str
    ) -> GovernedModelVersion:
        ver = (
            await db.execute(
                select(GovernedModelVersion).where(GovernedModelVersion.version_id == version_id)
            )
        ).scalar_one()
        ver.status = ModelVersionStatus.RETIRED.value
        await db.flush()
        await db.refresh(ver)
        return ver

    @staticmethod
    async def list_models(db: AsyncSession) -> List[GovernedModel]:
        return list((await db.execute(select(GovernedModel))).scalars().all())
