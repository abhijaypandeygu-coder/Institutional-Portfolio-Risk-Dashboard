"""Service layer for M06 Market Reference Data (FX, Rates & Valuation Curves)."""
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import List, Optional
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.modules.market_reference_data.models import (
    CurrencyMaster,
    CurrencyPair,
    FxRateObservation,
    InterestRateReference,
    ValuationCurve,
    ValuationCurvePoint,
)
from backend.app.modules.market_reference_data.schemas import (
    CurrencyConversionRequest,
    CurrencyConversionResponse,
    CurrencyMasterCreate,
    CurrencyPairCreate,
    CurveDiagnosticsResponse,
    CurvePointInput,
    FxRateObservationCreate,
    InterestRateCreate,
    ValuationCurveCreate,
)


def _utc(dt: Optional[datetime]) -> datetime:
    if dt is None:
        return datetime.now(timezone.utc)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class MarketReferenceDataService:
    """Manages currencies, FX rates with inverse consistency & staleness checks, rates, and curves."""

    @staticmethod
    async def upsert_currency(db: AsyncSession, payload: CurrencyMasterCreate) -> CurrencyMaster:
        code = payload.currency_code.upper()
        stmt = select(CurrencyMaster).where(CurrencyMaster.currency_code == code)
        existing = (await db.execute(stmt)).scalar_one_or_none()
        if existing:
            existing.currency_name = payload.currency_name
            existing.symbol = payload.symbol
            existing.decimal_precision = payload.decimal_precision
            await db.flush()
            await db.refresh(existing)
            return existing
        cur = CurrencyMaster(
            currency_code=code,
            currency_name=payload.currency_name,
            symbol=payload.symbol,
            decimal_precision=payload.decimal_precision,
        )
        db.add(cur)
        await db.flush()
        await db.refresh(cur)
        return cur

    @staticmethod
    async def register_currency_pair(
        db: AsyncSession, payload: CurrencyPairCreate
    ) -> CurrencyPair:
        pair = CurrencyPair(
            pair_code=payload.pair_code.upper(),
            base_currency=payload.base_currency.upper(),
            quote_currency=payload.quote_currency.upper(),
            quote_convention=payload.quote_convention.upper(),
            pip_precision=payload.pip_precision,
        )
        db.add(pair)
        await db.flush()
        await db.refresh(pair)
        return pair

    @staticmethod
    async def record_fx_rate(
        db: AsyncSession, payload: FxRateObservationCreate
    ) -> FxRateObservation:
        obs = FxRateObservation(
            pair_code=payload.pair_code.upper(),
            base_currency=payload.base_currency.upper(),
            quote_currency=payload.quote_currency.upper(),
            rate_type=payload.rate_type.value,
            tenor=payload.tenor.upper(),
            mid_rate=payload.mid_rate,
            bid_rate=payload.bid_rate,
            ask_rate=payload.ask_rate,
            source_provider=payload.source_provider.upper(),
            observation_timestamp=_utc(payload.observation_timestamp),
            quality_status=payload.quality_status.upper(),
        )
        db.add(obs)
        await db.flush()
        await db.refresh(obs)
        return obs

    @staticmethod
    async def convert_currency(
        db: AsyncSession, req: CurrencyConversionRequest
    ) -> CurrencyConversionResponse:
        """
        Explicit currency conversion using Decimal precision, inverse pair consistency,
        and stale/missing FX rate detection. Never silently mixes currencies.
        """
        src = req.from_currency.upper()
        dst = req.to_currency.upper()
        ref_time = _utc(req.as_of)

        if src == dst:
            return CurrencyConversionResponse(
                original_amount=req.amount,
                from_currency=src,
                to_currency=dst,
                converted_amount=req.amount,
                fx_rate_used=Decimal("1"),
                used_inverse_pair=False,
                observation_timestamp=ref_time,
                source_provider="IDENTITY",
                status="CONVERTED",
            )

        # Direct pair lookup
        direct_stmt = (
            select(FxRateObservation)
            .where(
                and_(
                    FxRateObservation.base_currency == src,
                    FxRateObservation.quote_currency == dst,
                    FxRateObservation.observation_timestamp <= ref_time,
                )
            )
            .order_by(FxRateObservation.observation_timestamp.desc())
            .limit(1)
        )
        obs = (await db.execute(direct_stmt)).scalar_one_or_none()
        used_inverse = False

        if obs is None:
            inv_stmt = (
                select(FxRateObservation)
                .where(
                    and_(
                        FxRateObservation.base_currency == dst,
                        FxRateObservation.quote_currency == src,
                        FxRateObservation.observation_timestamp <= ref_time,
                    )
                )
                .order_by(FxRateObservation.observation_timestamp.desc())
                .limit(1)
            )
            obs = (await db.execute(inv_stmt)).scalar_one_or_none()
            used_inverse = True

        if obs is None:
            return CurrencyConversionResponse(
                original_amount=req.amount,
                from_currency=src,
                to_currency=dst,
                status="MISSING_FX_RATE",
                reason=f"No FX rate observation found for {src}/{dst} at or before {ref_time.isoformat()}.",
            )

        obs_ts = _utc(obs.observation_timestamp)
        age_seconds = (ref_time - obs_ts).total_seconds()
        if age_seconds > req.max_staleness_seconds:
            return CurrencyConversionResponse(
                original_amount=req.amount,
                from_currency=src,
                to_currency=dst,
                used_inverse_pair=used_inverse,
                observation_timestamp=obs_ts,
                source_provider=obs.source_provider,
                status="STALE_FX_RATE",
                reason=f"Latest FX rate is {int(age_seconds)}s old (limit {req.max_staleness_seconds}s).",
            )

        rate = (Decimal("1") / obs.mid_rate) if used_inverse else obs.mid_rate
        converted = (req.amount * rate).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
        return CurrencyConversionResponse(
            original_amount=req.amount,
            from_currency=src,
            to_currency=dst,
            converted_amount=converted,
            fx_rate_used=rate.quantize(Decimal("0.00000001"), rounding=ROUND_HALF_UP),
            used_inverse_pair=used_inverse,
            observation_timestamp=obs_ts,
            source_provider=obs.source_provider,
            status="CONVERTED",
        )

    @staticmethod
    async def record_interest_rate(
        db: AsyncSession, payload: InterestRateCreate
    ) -> InterestRateReference:
        rec = InterestRateReference(
            rate_code=payload.rate_code.upper(),
            rate_category=payload.rate_category.value,
            currency=payload.currency.upper(),
            tenor=payload.tenor.upper(),
            rate_value=payload.rate_value,
            day_count_convention=payload.day_count_convention,
            compounding_convention=payload.compounding_convention,
            effective_date=payload.effective_date,
            source_provider=payload.source_provider.upper(),
        )
        db.add(rec)
        await db.flush()
        await db.refresh(rec)
        return rec

    @staticmethod
    async def create_curve(db: AsyncSession, payload: ValuationCurveCreate) -> ValuationCurve:
        curve = ValuationCurve(
            curve_code=payload.curve_code.upper(),
            curve_type=payload.curve_type.value,
            currency=payload.currency.upper(),
            source_provider=payload.source_provider.upper(),
            expected_tenors=[t.upper() for t in payload.expected_tenors],
            methodology_metadata=payload.methodology_metadata,
        )
        db.add(curve)
        await db.flush()
        await db.refresh(curve)
        return curve

    @staticmethod
    async def record_curve_points(
        db: AsyncSession,
        curve_id: str,
        observation_date: date,
        points: List[CurvePointInput],
    ) -> List[ValuationCurvePoint]:
        curve_stmt = select(ValuationCurve).where(ValuationCurve.curve_id == curve_id)
        curve = (await db.execute(curve_stmt)).scalar_one()
        next_version = curve.current_version + 1
        curve.current_version = next_version

        created: List[ValuationCurvePoint] = []
        for pt in points:
            row = ValuationCurvePoint(
                curve_id=curve_id,
                version_number=next_version,
                observation_date=observation_date,
                tenor_label=pt.tenor_label.upper(),
                tenor_days=pt.tenor_days,
                value=pt.value,
            )
            db.add(row)
            created.append(row)
        await db.flush()
        return created

    @staticmethod
    async def diagnose_curve(
        db: AsyncSession,
        curve_id: str,
        observation_date: date,
        reference_date: Optional[date] = None,
        max_stale_days: int = 3,
    ) -> CurveDiagnosticsResponse:
        curve = (
            await db.execute(select(ValuationCurve).where(ValuationCurve.curve_id == curve_id))
        ).scalar_one()
        pts_stmt = select(ValuationCurvePoint).where(
            and_(
                ValuationCurvePoint.curve_id == curve_id,
                ValuationCurvePoint.observation_date == observation_date,
            )
        )
        pts = list((await db.execute(pts_stmt)).scalars().all())
        present = sorted({p.tenor_label for p in pts})
        expected = [t.upper() for t in curve.expected_tenors]
        missing = [t for t in expected if t not in present]
        ref_d = reference_date or date.today()
        is_stale = (ref_d - observation_date).days > max_stale_days

        if not pts:
            q_status = "MISSING"
        elif is_stale:
            q_status = "STALE"
        elif missing:
            q_status = "INCOMPLETE_TENORS"
        else:
            q_status = "VERIFIED"

        return CurveDiagnosticsResponse(
            curve_id=curve_id,
            observation_date=observation_date,
            present_tenors=present,
            missing_tenors=missing,
            is_stale=is_stale,
            quality_status=q_status,
        )
