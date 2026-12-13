"""Service layer for M16 Credit & Counterparty Risk."""
from decimal import Decimal, ROUND_HALF_UP
from typing import List
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.credit_counterparty_risk.models import (
    CollateralRecord,
    CounterpartyExposureResult,
    CounterpartyMaster,
    CreditRiskResult,
    NettingSet,
)
from backend.app.modules.credit_counterparty_risk.schemas import (
    CollateralCreate,
    CounterpartyCreate,
    CounterpartyExposureRequest,
    CreditEclRequest,
    NettingSetCreate,
)


class CreditCounterpartyService:
    """Manages counterparties, legally enforceable netting sets, collateral, PFE, and ECL."""

    @staticmethod
    async def create_counterparty(
        db: AsyncSession, payload: CounterpartyCreate
    ) -> CounterpartyMaster:
        cp = CounterpartyMaster(
            legal_name=payload.legal_name,
            counterparty_type=payload.counterparty_type.value,
            lei=payload.lei,
            credit_rating=payload.credit_rating,
            rating_agency=payload.rating_agency,
            exposure_limit=payload.exposure_limit,
            currency=payload.currency.upper(),
        )
        db.add(cp)
        await db.flush()
        await db.refresh(cp)
        return cp

    @staticmethod
    async def create_netting_set(db: AsyncSession, payload: NettingSetCreate) -> NettingSet:
        ns = NettingSet(**payload.model_dump())
        db.add(ns)
        await db.flush()
        await db.refresh(ns)
        return ns

    @staticmethod
    async def record_collateral(db: AsyncSession, payload: CollateralCreate) -> CollateralRecord:
        effective = (
            payload.gross_value * (Decimal("1") - payload.haircut_pct / Decimal("100"))
        ).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        col = CollateralRecord(
            counterparty_id=payload.counterparty_id,
            netting_set_id=payload.netting_set_id,
            collateral_type=payload.collateral_type.upper(),
            direction=payload.direction.upper(),
            gross_value=payload.gross_value,
            haircut_pct=payload.haircut_pct,
            effective_value=effective,
            currency=payload.currency.upper(),
        )
        db.add(col)
        await db.flush()
        await db.refresh(col)
        return col

    @staticmethod
    async def calculate_counterparty_exposure(
        db: AsyncSession, req: CounterpartyExposureRequest
    ) -> CounterpartyExposureResult:
        """
        Netting is applied ONLY when a legally enforceable NettingSet with documented
        agreement_scope is provided. Never auto-offsets unrelated positions.
        """
        cp = (
            await db.execute(
                select(CounterpartyMaster).where(
                    CounterpartyMaster.counterparty_id == req.counterparty_id
                )
            )
        ).scalar_one()

        netting_applied = False
        if req.netting_set_id:
            ns = (
                await db.execute(
                    select(NettingSet).where(
                        and_(
                            NettingSet.netting_set_id == req.netting_set_id,
                            NettingSet.counterparty_id == req.counterparty_id,
                        )
                    )
                )
            ).scalar_one_or_none()
            if ns and ns.is_legally_enforceable and (ns.agreement_scope and ns.agreement_scope.strip()):
                netting_applied = True

        gross_pos = sum((max(Decimal("0"), m) for m in req.position_mtms), Decimal("0"))
        if netting_applied:
            netted = max(Decimal("0"), sum(req.position_mtms, Decimal("0")))
        else:
            netted = gross_pos

        col_stmt = select(CollateralRecord).where(
            and_(
                CollateralRecord.counterparty_id == req.counterparty_id,
                CollateralRecord.direction == "HELD",
            )
        )
        cols = list((await db.execute(col_stmt)).scalars().all())
        col_eff = sum((c.effective_value for c in cols), Decimal("0"))

        net_col_exp = max(Decimal("0"), netted - col_eff)
        notional_abs = sum((abs(m) for m in req.position_mtms), Decimal("0"))
        pfe = (net_col_exp + notional_abs * (req.pfe_addon_pct / Decimal("100"))).quantize(
            Decimal("0.0001"), rounding=ROUND_HALF_UP
        )
        cva = None
        if req.cva_spread_bps is not None:
            cva = (net_col_exp * (req.cva_spread_bps / Decimal("10000"))).quantize(
                Decimal("0.0001"), rounding=ROUND_HALF_UP
            )

        breached = cp.exposure_limit is not None and net_col_exp > cp.exposure_limit

        rec = CounterpartyExposureResult(
            portfolio_id=req.portfolio_id,
            counterparty_id=req.counterparty_id,
            netting_set_id=req.netting_set_id,
            netting_applied=netting_applied,
            currency=req.currency.upper(),
            gross_positive_exposure=gross_pos,
            netted_exposure=netted,
            collateral_effective_value=col_eff,
            net_collateralized_exposure=net_col_exp,
            expected_exposure=net_col_exp,
            potential_future_exposure=pfe,
            cva_estimate=cva,
            limit_breached=breached,
            is_internal_estimate=req.is_internal_estimate,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def calculate_credit_ecl(
        db: AsyncSession, req: CreditEclRequest
    ) -> CreditRiskResult:
        """Simplified ECL = PD * LGD * EAD * DF with explicit horizon & convention."""
        df = Decimal("1") / ((Decimal("1") + req.discount_rate) ** req.horizon_years)
        ecl = (req.pd * req.lgd * req.ead * df).quantize(
            Decimal("0.0001"), rounding=ROUND_HALF_UP
        )
        rec = CreditRiskResult(
            portfolio_id=req.portfolio_id,
            instrument_id=req.instrument_id,
            issuer_id=req.issuer_id,
            currency=req.currency.upper(),
            pd=req.pd,
            lgd=req.lgd,
            ead=req.ead,
            discount_factor=df.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP),
            expected_credit_loss=ecl,
            horizon_years=req.horizon_years,
            pd_convention=req.pd_convention.upper(),
            measure_type=req.measure_type.upper(),
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def list_exposures(
        db: AsyncSession, portfolio_id: str
    ) -> List[CounterpartyExposureResult]:
        res = await db.execute(
            select(CounterpartyExposureResult)
            .where(CounterpartyExposureResult.portfolio_id == portfolio_id)
            .order_by(CounterpartyExposureResult.calculated_at.desc())
        )
        return list(res.scalars().all())
