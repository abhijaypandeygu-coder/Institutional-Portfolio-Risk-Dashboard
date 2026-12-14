"""Service layer for the Unified Data Coverage Registry."""
from datetime import datetime, timezone
from typing import Dict, List, Optional
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.modules.feed_registry.coverage.models import (
    CoverageQualityStatus,
    CoverageStatus,
    DataCoverageEntry,
    DataCoverageFieldRule,
    LicenseStatus,
)
from backend.app.modules.feed_registry.coverage.schemas import (
    CoverageEntryCreate,
    CoverageFieldRuleCreate,
    CoverageMatrixSummary,
    FieldAuthorityResolution,
)


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class DataCoverageService:
    """Manages multi-asset data coverage matrix, staleness evaluation, and field authority."""

    @staticmethod
    async def register_coverage(
        db: AsyncSession, payload: CoverageEntryCreate
    ) -> DataCoverageEntry:
        """Register or update a data coverage entry."""
        entry = DataCoverageEntry(
            asset_class=payload.asset_class.upper(),
            geography=payload.geography.upper(),
            market_venue=payload.market_venue.upper() if payload.market_venue else None,
            instrument_id=payload.instrument_id,
            currency=payload.currency.upper() if payload.currency else None,
            dataset_name=payload.dataset_name.upper(),
            provider_code=payload.provider_code.upper(),
            feed_id=payload.feed_id,
            coverage_status=payload.coverage_status.value,
            quality_status=payload.quality_status.value,
            license_status=payload.license_status.value,
            entitlement_scope=payload.entitlement_scope,
            update_frequency=payload.update_frequency.value,
            delay_seconds=payload.delay_seconds,
            staleness_threshold_seconds=payload.staleness_threshold_seconds,
            earliest_observation=_ensure_utc(payload.earliest_observation),
            latest_observation=_ensure_utc(payload.latest_observation),
            historical_coverage_available=payload.historical_coverage_available,
            current_coverage_available=payload.current_coverage_available,
            supported_fields=payload.supported_fields,
            unsupported_fields=payload.unsupported_fields,
            authoritative_fields=payload.authoritative_fields,
            is_authoritative_provider=payload.is_authoritative_provider,
            notes=payload.notes,
            metadata_json=payload.metadata_json,
        )
        db.add(entry)
        await db.flush()
        await db.refresh(entry)
        return entry

    @staticmethod
    async def sync_provider_entitlements(db: AsyncSession) -> int:
        """Automatically sync Upstox coverage & license status from live token configuration."""
        has_upstox_token = bool((settings.UPSTOX_ACCESS_TOKEN or "").strip())
        res = await db.execute(
            select(DataCoverageEntry).where(DataCoverageEntry.provider_code == "UPSTOX")
        )
        entries = list(res.scalars().all())
        updated = 0
        for entry in entries:
            is_auto = (entry.metadata_json or {}).get("auto_sync_entitlement") or (
                entry.dataset_name == "OPTION_CHAIN_GREEKS"
            )
            if not is_auto:
                continue
            target_cov = CoverageStatus.SUPPORTED.value if has_upstox_token else CoverageStatus.RESTRICTED.value
            target_lic = LicenseStatus.LICENSED.value if has_upstox_token else LicenseStatus.RESTRICTED.value
            target_qual = (
                CoverageQualityStatus.VERIFIED.value if has_upstox_token else CoverageQualityStatus.UNKNOWN.value
            )
            if (
                entry.coverage_status != target_cov
                or entry.license_status != target_lic
                or entry.quality_status != target_qual
            ):
                entry.coverage_status = target_cov
                entry.license_status = target_lic
                entry.quality_status = target_qual
                updated += 1
        if updated:
            await db.flush()
        return updated

    @staticmethod
    async def query_coverage_matrix(
        db: AsyncSession,
        asset_class: Optional[str] = None,
        geography: Optional[str] = None,
        instrument_id: Optional[str] = None,
        dataset_name: Optional[str] = None,
        provider_code: Optional[str] = None,
        coverage_status: Optional[CoverageStatus] = None,
        license_status: Optional[LicenseStatus] = None,
        as_of: Optional[datetime] = None,
    ) -> List[DataCoverageEntry]:
        """Query the coverage matrix across any combination of dimensions."""
        await DataCoverageService.sync_provider_entitlements(db)
        conditions = []
        if asset_class:
            conditions.append(DataCoverageEntry.asset_class == asset_class.upper())
        if geography:
            conditions.append(DataCoverageEntry.geography == geography.upper())
        if instrument_id:
            conditions.append(DataCoverageEntry.instrument_id == instrument_id)
        if dataset_name:
            conditions.append(DataCoverageEntry.dataset_name == dataset_name.upper())
        if provider_code:
            conditions.append(DataCoverageEntry.provider_code == provider_code.upper())
        if coverage_status:
            conditions.append(DataCoverageEntry.coverage_status == coverage_status.value)
        if license_status:
            conditions.append(DataCoverageEntry.license_status == license_status.value)

        stmt = select(DataCoverageEntry)
        if conditions:
            stmt = stmt.where(and_(*conditions))
        stmt = stmt.order_by(
            DataCoverageEntry.asset_class,
            DataCoverageEntry.geography,
            DataCoverageEntry.dataset_name,
        )
        res = await db.execute(stmt)
        entries = list(res.scalars().all())

        # Dynamically evaluate staleness if threshold is configured and reference time is given
        ref_time = _ensure_utc(as_of) or datetime.now(timezone.utc)
        for entry in entries:
            if (
                entry.coverage_status == CoverageStatus.SUPPORTED.value
                and entry.staleness_threshold_seconds is not None
                and entry.latest_observation is not None
            ):
                age = (ref_time - _ensure_utc(entry.latest_observation)).total_seconds()
                if age > entry.staleness_threshold_seconds:
                    entry.coverage_status = CoverageStatus.STALE.value
                    entry.quality_status = CoverageQualityStatus.STALE.value

        return entries

    @staticmethod
    async def get_summary(db: AsyncSession) -> CoverageMatrixSummary:
        """Compute high-level coverage matrix summary counts."""
        await DataCoverageService.sync_provider_entitlements(db)
        res = await db.execute(select(DataCoverageEntry))
        entries = list(res.scalars().all())
        counts: Dict[str, int] = {s.value: 0 for s in CoverageStatus}
        asset_classes = set()
        geographies = set()
        providers = set()
        for e in entries:
            counts[e.coverage_status] = counts.get(e.coverage_status, 0) + 1
            asset_classes.add(e.asset_class)
            geographies.add(e.geography)
            providers.add(e.provider_code)

        return CoverageMatrixSummary(
            total_entries=len(entries),
            supported_count=counts[CoverageStatus.SUPPORTED.value],
            partially_supported_count=counts[CoverageStatus.PARTIALLY_SUPPORTED.value],
            not_supported_count=counts[CoverageStatus.NOT_SUPPORTED.value],
            not_available_count=counts[CoverageStatus.NOT_AVAILABLE.value],
            stale_count=counts[CoverageStatus.STALE.value],
            delayed_count=counts[CoverageStatus.DELAYED.value],
            restricted_count=counts[CoverageStatus.RESTRICTED.value],
            invalid_count=counts[CoverageStatus.INVALID.value],
            asset_classes=sorted(asset_classes),
            geographies=sorted(geographies),
            providers=sorted(providers),
        )

    @staticmethod
    async def upsert_field_rule(
        db: AsyncSession, payload: CoverageFieldRuleCreate
    ) -> DataCoverageFieldRule:
        """Create or update an authoritative provider rule for a specific field."""
        stmt = select(DataCoverageFieldRule).where(
            and_(
                DataCoverageFieldRule.asset_class == payload.asset_class.upper(),
                DataCoverageFieldRule.geography == payload.geography.upper(),
                DataCoverageFieldRule.dataset_name == payload.dataset_name.upper(),
                DataCoverageFieldRule.field_name == payload.field_name,
            )
        )
        existing = (await db.execute(stmt)).scalar_one_or_none()
        if existing:
            existing.authoritative_provider = payload.authoritative_provider.upper()
            existing.fallback_providers = [p.upper() for p in payload.fallback_providers]
            existing.require_licensed = payload.require_licensed
            await db.flush()
            await db.refresh(existing)
            return existing

        rule = DataCoverageFieldRule(
            asset_class=payload.asset_class.upper(),
            geography=payload.geography.upper(),
            dataset_name=payload.dataset_name.upper(),
            field_name=payload.field_name,
            authoritative_provider=payload.authoritative_provider.upper(),
            fallback_providers=[p.upper() for p in payload.fallback_providers],
            require_licensed=payload.require_licensed,
        )
        db.add(rule)
        await db.flush()
        await db.refresh(rule)
        return rule

    @staticmethod
    async def resolve_field_authority(
        db: AsyncSession,
        asset_class: str,
        geography: str,
        dataset_name: str,
        field_name: str,
    ) -> FieldAuthorityResolution:
        """
        Determine which provider is authoritative for a given field, explicitly
        distinguishing restricted, unlicensed, unsupported, or unavailable states.
        """
        ac = asset_class.upper()
        geo = geography.upper()
        ds = dataset_name.upper()

        rule_stmt = select(DataCoverageFieldRule).where(
            and_(
                DataCoverageFieldRule.asset_class == ac,
                DataCoverageFieldRule.geography == geo,
                DataCoverageFieldRule.dataset_name == ds,
                DataCoverageFieldRule.field_name == field_name,
                DataCoverageFieldRule.is_active == True,  # noqa: E712
            )
        )
        rule = (await db.execute(rule_stmt)).scalar_one_or_none()

        entries = await DataCoverageService.query_coverage_matrix(
            db, asset_class=ac, geography=geo, dataset_name=ds
        )
        if not entries:
            return FieldAuthorityResolution(
                asset_class=ac,
                geography=geo,
                dataset_name=ds,
                field_name=field_name,
                resolved_provider=None,
                coverage_status=CoverageStatus.NOT_AVAILABLE,
                reason="No coverage entries registered for this asset class, geography, and dataset.",
            )

        candidates = []
        if rule:
            ordered_providers = [rule.authoritative_provider] + list(rule.fallback_providers)
            provider_map = {e.provider_code: e for e in entries}
            for p in ordered_providers:
                if p in provider_map:
                    candidates.append(provider_map[p])
        else:
            candidates = sorted(entries, key=lambda e: not e.is_authoritative_provider)

        for entry in candidates:
            if field_name in entry.unsupported_fields:
                continue
            if entry.supported_fields and field_name not in entry.supported_fields:
                continue
            if entry.license_status in (
                LicenseStatus.UNLICENSED.value,
                LicenseStatus.EXPIRED.value,
                LicenseStatus.RESTRICTED.value,
            ):
                if rule and rule.require_licensed:
                    return FieldAuthorityResolution(
                        asset_class=ac,
                        geography=geo,
                        dataset_name=ds,
                        field_name=field_name,
                        resolved_provider=entry.provider_code,
                        coverage_status=CoverageStatus.RESTRICTED,
                        license_status=LicenseStatus(entry.license_status),
                        reason=f"Provider {entry.provider_code} has license status {entry.license_status}.",
                    )
            return FieldAuthorityResolution(
                asset_class=ac,
                geography=geo,
                dataset_name=ds,
                field_name=field_name,
                resolved_provider=entry.provider_code,
                coverage_status=CoverageStatus(entry.coverage_status),
                license_status=LicenseStatus(entry.license_status),
                reason="Resolved via authoritative coverage registry.",
            )

        return FieldAuthorityResolution(
            asset_class=ac,
            geography=geo,
            dataset_name=ds,
            field_name=field_name,
            resolved_provider=None,
            coverage_status=CoverageStatus.NOT_SUPPORTED,
            reason=f"Field '{field_name}' is not supported by any registered provider for {ac}/{geo}/{ds}.",
        )

    @staticmethod
    async def seed_default_entries(db: AsyncSession) -> List[DataCoverageEntry]:
        """Idempotently seed baseline M01-M08 coverage matrix entries when empty."""
        existing = (await db.execute(select(DataCoverageEntry))).scalars().all()
        if existing:
            return existing

        from backend.app.modules.feed_registry.coverage.models import UpdateFrequency

        defaults = [
            CoverageEntryCreate(
                asset_class="EQUITY",
                geography="IN",
                market_venue="NSE",
                currency="INR",
                dataset_name="EOD_OHLCV_AND_QUOTES",
                provider_code="UPSTOX",
                coverage_status=CoverageStatus.SUPPORTED,
                quality_status=CoverageQualityStatus.VERIFIED,
                license_status=LicenseStatus.LICENSED,
                update_frequency=UpdateFrequency.REALTIME,
                historical_coverage_available=True,
                current_coverage_available=True,
                supported_fields=["open", "high", "low", "close", "volume", "ltp", "depth"],
                is_authoritative_provider=True,
            ),
            CoverageEntryCreate(
                asset_class="EQUITY",
                geography="US",
                market_venue="NASDAQ",
                currency="USD",
                dataset_name="EOD_OHLCV",
                provider_code="YFINANCE",
                coverage_status=CoverageStatus.SUPPORTED,
                quality_status=CoverageQualityStatus.VERIFIED,
                license_status=LicenseStatus.PUBLIC_DOMAIN,
                update_frequency=UpdateFrequency.DAILY,
                delay_seconds=900,
                historical_coverage_available=True,
                current_coverage_available=True,
                supported_fields=["open", "high", "low", "close", "adj_close", "volume"],
                is_authoritative_provider=True,
            ),
            CoverageEntryCreate(
                asset_class="EQUITY",
                geography="US",
                market_venue="NYSE",
                currency="USD",
                dataset_name="FUNDAMENTALS_AND_FX",
                provider_code="ALPHA_VANTAGE",
                coverage_status=CoverageStatus.DELAYED,
                quality_status=CoverageQualityStatus.VERIFIED,
                license_status=LicenseStatus.TRIAL,
                update_frequency=UpdateFrequency.DAILY,
                delay_seconds=900,
                historical_coverage_available=True,
                current_coverage_available=True,
                supported_fields=["close", "eps", "pe_ratio", "fx_rate"],
                is_authoritative_provider=False,
            ),
            CoverageEntryCreate(
                asset_class="FX",
                geography="GLOBAL",
                currency="USD",
                dataset_name="SPOT_FX_RATES",
                provider_code="YFINANCE",
                coverage_status=CoverageStatus.SUPPORTED,
                quality_status=CoverageQualityStatus.VERIFIED,
                license_status=LicenseStatus.PUBLIC_DOMAIN,
                update_frequency=UpdateFrequency.DAILY,
                historical_coverage_available=True,
                current_coverage_available=True,
                supported_fields=["USDINR", "EURUSD", "GBPUSD", "USDJPY"],
                is_authoritative_provider=True,
            ),
            CoverageEntryCreate(
                asset_class="FIXED_INCOME",
                geography="US",
                currency="USD",
                dataset_name="TREASURY_YIELD_CURVE",
                provider_code="FRED",
                coverage_status=CoverageStatus.PARTIALLY_SUPPORTED,
                quality_status=CoverageQualityStatus.VERIFIED,
                license_status=LicenseStatus.PUBLIC_DOMAIN,
                update_frequency=UpdateFrequency.DAILY,
                historical_coverage_available=True,
                current_coverage_available=True,
                supported_fields=["2Y", "5Y", "10Y", "30Y"],
                is_authoritative_provider=True,
            ),
            CoverageEntryCreate(
                asset_class="DERIVATIVE",
                geography="IN",
                market_venue="NSE_FO",
                currency="INR",
                dataset_name="OPTION_CHAIN_GREEKS",
                provider_code="UPSTOX",
                coverage_status=CoverageStatus.RESTRICTED,
                quality_status=CoverageQualityStatus.UNKNOWN,
                license_status=LicenseStatus.RESTRICTED,
                update_frequency=UpdateFrequency.INTRADAY,
                historical_coverage_available=False,
                current_coverage_available=True,
                supported_fields=["strike", "expiry", "iv", "delta", "gamma"],
                is_authoritative_provider=True,
                metadata_json={"auto_sync_entitlement": True},
            ),
        ]
        created: List[DataCoverageEntry] = []
        for item in defaults:
            created.append(await DataCoverageService.register_coverage(db, item))
        return created
