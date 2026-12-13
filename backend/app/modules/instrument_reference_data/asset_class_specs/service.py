"""Service layer for M04 Multi-Asset Security Master Extensions."""
from datetime import date, datetime, timezone
from typing import List, Optional
from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.instrument_reference_data.asset_class_specs.models import (
    CreditRatingHistory,
    DerivativeSpec,
    EquitySpec,
    FixedIncomeSpec,
    FundHolding,
    FundNavObservation,
    FundSpec,
    Issuer,
)
from backend.app.modules.instrument_reference_data.asset_class_specs.schemas import (
    CreditRatingCreate,
    DerivativeSpecCreate,
    EquitySpecCreate,
    FixedIncomeSpecCreate,
    FundHoldingCreate,
    FundNavCreate,
    FundSpecCreate,
    IssuerCreate,
)


class AssetClassSpecService:
    """Manages Issuers and Multi-Asset Security Master extensions (M04)."""

    @staticmethod
    async def create_issuer(db: AsyncSession, payload: IssuerCreate) -> Issuer:
        issuer = Issuer(
            legal_name=payload.legal_name,
            short_name=payload.short_name,
            lei=payload.lei,
            issuer_type=payload.issuer_type.value,
            domicile_country=payload.domicile_country.upper() if payload.domicile_country else None,
            parent_issuer_id=payload.parent_issuer_id,
            sector=payload.sector,
            valid_from=payload.valid_from or datetime.now(timezone.utc),
        )
        db.add(issuer)
        await db.flush()
        await db.refresh(issuer)
        return issuer

    @staticmethod
    async def list_issuers(db: AsyncSession, issuer_type: Optional[str] = None) -> List[Issuer]:
        stmt = select(Issuer)
        if issuer_type:
            stmt = stmt.where(Issuer.issuer_type == issuer_type.upper())
        res = await db.execute(stmt.order_by(Issuer.legal_name))
        return list(res.scalars().all())

    @staticmethod
    async def upsert_equity_spec(db: AsyncSession, payload: EquitySpecCreate) -> EquitySpec:
        stmt = select(EquitySpec).where(EquitySpec.instrument_id == payload.instrument_id)
        existing = (await db.execute(stmt)).scalar_one_or_none()
        if existing:
            for k, v in payload.model_dump(exclude={"instrument_id"}).items():
                setattr(existing, k, v)
            await db.flush()
            await db.refresh(existing)
            return existing
        spec = EquitySpec(**payload.model_dump())
        db.add(spec)
        await db.flush()
        await db.refresh(spec)
        return spec

    @staticmethod
    async def upsert_fixed_income_spec(
        db: AsyncSession, payload: FixedIncomeSpecCreate
    ) -> FixedIncomeSpec:
        stmt = select(FixedIncomeSpec).where(FixedIncomeSpec.instrument_id == payload.instrument_id)
        existing = (await db.execute(stmt)).scalar_one_or_none()
        data = payload.model_dump()
        data["bond_type"] = payload.bond_type.value
        data["par_currency"] = payload.par_currency.upper()
        if existing:
            for k, v in data.items():
                if k != "instrument_id":
                    setattr(existing, k, v)
            await db.flush()
            await db.refresh(existing)
            return existing
        spec = FixedIncomeSpec(**data)
        db.add(spec)
        await db.flush()
        await db.refresh(spec)
        return spec

    @staticmethod
    async def add_credit_rating(db: AsyncSession, payload: CreditRatingCreate) -> CreditRatingHistory:
        rec = CreditRatingHistory(
            instrument_id=payload.instrument_id,
            issuer_id=payload.issuer_id,
            agency=payload.agency.upper(),
            rating_symbol=payload.rating_symbol,
            outlook=payload.outlook,
            valid_from=payload.valid_from,
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def upsert_derivative_spec(
        db: AsyncSession, payload: DerivativeSpecCreate
    ) -> DerivativeSpec:
        stmt = select(DerivativeSpec).where(DerivativeSpec.instrument_id == payload.instrument_id)
        existing = (await db.execute(stmt)).scalar_one_or_none()
        data = payload.model_dump()
        data["derivative_type"] = payload.derivative_type.value
        if existing:
            for k, v in data.items():
                if k != "instrument_id":
                    setattr(existing, k, v)
            await db.flush()
            await db.refresh(existing)
            return existing
        spec = DerivativeSpec(**data)
        db.add(spec)
        await db.flush()
        await db.refresh(spec)
        return spec

    @staticmethod
    async def upsert_fund_spec(db: AsyncSession, payload: FundSpecCreate) -> FundSpec:
        stmt = select(FundSpec).where(FundSpec.instrument_id == payload.instrument_id)
        existing = (await db.execute(stmt)).scalar_one_or_none()
        data = payload.model_dump()
        data["fund_type"] = payload.fund_type.value
        if existing:
            for k, v in data.items():
                if k != "instrument_id":
                    setattr(existing, k, v)
            await db.flush()
            await db.refresh(existing)
            return existing
        spec = FundSpec(**data)
        db.add(spec)
        await db.flush()
        await db.refresh(spec)
        return spec

    @staticmethod
    async def record_fund_nav(db: AsyncSession, payload: FundNavCreate) -> FundNavObservation:
        obs = FundNavObservation(
            fund_instrument_id=payload.fund_instrument_id,
            observation_date=payload.observation_date,
            nav_per_share=payload.nav_per_share,
            total_net_assets=payload.total_net_assets,
            currency=payload.currency.upper(),
            net_flow_amount=payload.net_flow_amount,
            distribution_per_share=payload.distribution_per_share,
            source_provider=payload.source_provider.upper(),
        )
        db.add(obs)
        await db.flush()
        await db.refresh(obs)
        return obs

    @staticmethod
    async def add_fund_holding(db: AsyncSession, payload: FundHoldingCreate) -> FundHolding:
        holding = FundHolding(**payload.model_dump())
        db.add(holding)
        await db.flush()
        await db.refresh(holding)
        return holding

    @staticmethod
    async def get_fund_holdings_as_of(
        db: AsyncSession, fund_instrument_id: str, as_of_date: date
    ) -> List[FundHolding]:
        stmt = select(FundHolding).where(
            and_(
                FundHolding.fund_instrument_id == fund_instrument_id,
                FundHolding.valid_from <= as_of_date,
                or_(FundHolding.valid_to.is_(None), FundHolding.valid_to >= as_of_date),
            )
        )
        res = await db.execute(stmt.order_by(FundHolding.weight_pct.desc()))
        return list(res.scalars().all())
