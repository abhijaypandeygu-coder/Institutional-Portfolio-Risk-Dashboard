"""Service layer for M03.01 Rule Registry & Downstream Eligibility."""
from decimal import Decimal
from typing import List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.market_data_quality.rule_registry.models import (
    DataEligibilityAssessment,
    DataQualityRule,
    DataQualityRuleVersion,
    EligibilityStatus,
)
from backend.app.modules.market_data_quality.rule_registry.schemas import (
    DataQualityRuleCreate,
    EligibilityEvaluateRequest,
)


class RuleRegistryService:
    """Manages versioned data-quality rules and downstream data eligibility gates."""

    @staticmethod
    async def upsert_rule(
        db: AsyncSession, payload: DataQualityRuleCreate
    ) -> DataQualityRuleVersion:
        code = payload.rule_code.upper()
        rule = (
            await db.execute(select(DataQualityRule).where(DataQualityRule.rule_code == code))
        ).scalar_one_or_none()
        if rule is None:
            rule = DataQualityRule(
                rule_code=code,
                rule_name=payload.rule_name,
                rule_category=payload.rule_category.upper(),
                dataset_name=payload.dataset_name.upper(),
                severity=payload.severity.value,
                current_version=1,
                rule_owner=payload.rule_owner,
            )
            db.add(rule)
            await db.flush()
            ver_num = 1
        else:
            ver_num = rule.current_version + 1
            rule.current_version = ver_num
            rule.rule_name = payload.rule_name
            rule.severity = payload.severity.value

        ver = DataQualityRuleVersion(
            rule_id=rule.rule_id,
            version_number=ver_num,
            description=payload.description,
            applicable_asset_classes=payload.applicable_asset_classes,
            validation_logic=payload.validation_logic,
            threshold_value=payload.threshold_value,
            tolerance_value=payload.tolerance_value,
            effective_date=payload.effective_date,
            execution_frequency=payload.execution_frequency.upper(),
            escalation_policy=payload.escalation_policy,
            downstream_impact=payload.downstream_impact.upper(),
        )
        db.add(ver)
        await db.flush()
        await db.refresh(ver)
        return ver

    @staticmethod
    async def list_rules(db: AsyncSession) -> List[DataQualityRule]:
        res = await db.execute(select(DataQualityRule).order_by(DataQualityRule.rule_code))
        return list(res.scalars().all())

    @staticmethod
    async def evaluate_eligibility(
        db: AsyncSession, req: EligibilityEvaluateRequest
    ) -> DataEligibilityAssessment:
        """
        Determine downstream calculation eligibility.
        Critical hard-fail conditions ALWAYS block/quarantine regardless of aggregate score.
        Use-case specific freshness/reconciliation rules apply.
        """
        reasons = list(req.blocking_reasons)
        uc = req.use_case.upper()

        if req.critical_hard_fail:
            status = EligibilityStatus.BLOCKED
            if "Critical hard-fail validation condition triggered." not in reasons:
                reasons.append("Critical hard-fail validation condition triggered.")
        elif req.has_unresolved_breaks and uc in ("EOD_VALUATION", "NAV_REPORTING"):
            status = EligibilityStatus.BLOCKED
            reasons.append("Unresolved reconciliation breaks block valuation/NAV.")
        elif req.is_stale and uc == "LIVE_LIQUIDITY":
            status = EligibilityStatus.RESTRICTED
            reasons.append("Stale quotes restricted for live liquidity monitoring.")
        elif req.aggregate_score < Decimal("60"):
            status = EligibilityStatus.QUARANTINED
            reasons.append("Aggregate quality score below 60% quarantine threshold.")
        elif req.aggregate_score < Decimal("85") or req.is_stale:
            status = EligibilityStatus.ELIGIBLE_WITH_WARNINGS
        else:
            status = EligibilityStatus.ELIGIBLE

        rec = DataEligibilityAssessment(
            dataset_name=req.dataset_name.upper(),
            target_scope=req.target_scope,
            use_case=uc,
            aggregate_score=req.aggregate_score,
            critical_hard_fail=req.critical_hard_fail,
            eligibility_status=status.value,
            blocking_reasons=reasons,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec
