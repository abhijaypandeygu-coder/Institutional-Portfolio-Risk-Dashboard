"""SQLAlchemy 2.x Database engine, sessionmaker, and Base."""
from typing import AsyncGenerator
from sqlalchemy import event
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import declarative_base
from backend.app.core.config import settings

engine_kwargs = {
    "echo": False,
    "future": True,
}

if "sqlite" in settings.DATABASE_URL:
    engine_kwargs["connect_args"] = {"check_same_thread": False, "timeout": 30}

engine = create_async_engine(
    settings.DATABASE_URL,
    **engine_kwargs
)

if "sqlite" in settings.DATABASE_URL and ":memory:" not in settings.DATABASE_URL:
    @event.listens_for(engine.sync_engine, "connect")
    def _configure_sqlite_wal(dbapi_conn, _connection_record) -> None:
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.close()

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)

Base = declarative_base()

_MODELS_IMPORTED = False
_INITIALIZED_DB_URLS: set[str] = set()


async def init_db(force: bool = False) -> None:
    """Initialize database tables idempotently."""
    global _MODELS_IMPORTED
    if not _MODELS_IMPORTED:
        _import_all_models()
        _MODELS_IMPORTED = True

    db_key = str(engine.url)
    if not force and db_key in _INITIALIZED_DB_URLS and engine.dialect.name == "sqlite":
        async with engine.connect() as conn:
            from sqlalchemy import text
            res = await conn.execute(text("SELECT count(*) FROM sqlite_master WHERE type='table'"))
            existing_count = res.scalar_one() or 0
            if existing_count >= len(Base.metadata.tables):
                return

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_ensure_additive_columns)
    _INITIALIZED_DB_URLS.add(db_key)


def _import_all_models() -> None:
    """Ensure all SQLAlchemy models are registered on Base.metadata."""
    import backend.app.modules.feed_registry.models  # noqa: F401
    import backend.app.modules.market_data_ingestion.persistence.models  # noqa: F401
    import backend.app.modules.market_data_quality.missing_data.models  # noqa: F401
    import backend.app.modules.market_data_quality.price_validation.models  # noqa: F401
    import backend.app.modules.market_data_quality.timestamp_validation.models  # noqa: F401
    import backend.app.modules.market_data_quality.order_book.models  # noqa: F401
    import backend.app.modules.market_data_quality.duplicate_detection.models  # noqa: F401
    import backend.app.modules.market_data_quality.consistency.models  # noqa: F401
    import backend.app.modules.market_data_quality.quality_scoring.models  # noqa: F401
    import backend.app.modules.market_data_quality.exception_management.models  # noqa: F401
    import backend.app.modules.instrument_reference_data.instrument_master.models  # noqa: F401
    import backend.app.modules.instrument_reference_data.security_classification.models  # noqa: F401
    import backend.app.modules.instrument_reference_data.corporate_actions.models  # noqa: F401
    import backend.app.modules.instrument_reference_data.trading_calendar.models  # noqa: F401
    import backend.app.modules.instrument_reference_data.price_reference.models  # noqa: F401
    import backend.app.modules.instrument_reference_data.instrument_lifecycle.models  # noqa: F401
    import backend.app.modules.instrument_reference_data.instrument_mapping.models  # noqa: F401
    import backend.app.modules.portfolio_management.portfolio_creation.models  # noqa: F401
    import backend.app.modules.portfolio_management.position_management.models  # noqa: F401
    import backend.app.modules.portfolio_management.position_valuation.models  # noqa: F401
    import backend.app.modules.portfolio_management.cash_management.models  # noqa: F401
    import backend.app.modules.portfolio_management.transaction_management.models  # noqa: F401
    import backend.app.modules.portfolio_management.portfolio_reconciliation.models  # noqa: F401
    import backend.app.modules.portfolio_management.portfolio_history.models  # noqa: F401
    import backend.app.modules.portfolio_management.multi_portfolio_management.models  # noqa: F401
    import backend.app.modules.risk_management.gross_exposure.models  # noqa: F401
    import backend.app.modules.risk_management.net_exposure.models  # noqa: F401
    import backend.app.modules.risk_management.sector_exposure.models  # noqa: F401
    import backend.app.modules.risk_management.instrument_exposure.models  # noqa: F401
    import backend.app.modules.instrument_reference_data.geographic_classification.models  # noqa: F401
    import backend.app.modules.risk_management.geographic_exposure.models  # noqa: F401
    import backend.app.modules.risk_management.concentration_analytics.models  # noqa: F401
    import backend.app.modules.risk_management.portfolio_allocation.models  # noqa: F401
    import backend.app.modules.risk_management.exposure_limits.models  # noqa: F401
    import backend.app.modules.market_risk.historical_volatility.models  # noqa: F401
    import backend.app.modules.market_risk.value_at_risk.models  # noqa: F401
    import backend.app.modules.market_risk.expected_shortfall.models  # noqa: F401
    import backend.app.modules.market_risk.drawdown_analytics.models  # noqa: F401
    import backend.app.modules.market_risk.correlation.models  # noqa: F401
    import backend.app.modules.market_risk.covariance.models  # noqa: F401
    import backend.app.modules.market_risk.beta.models  # noqa: F401
    import backend.app.modules.market_risk.sharpe_sortino.models  # noqa: F401
    import backend.app.modules.market_risk.risk_contribution.models  # noqa: F401
    import backend.app.modules.market_risk.risk_forecasting.models  # noqa: F401
    import backend.app.modules.factor_risk.factor_definition.models  # noqa: F401
    import backend.app.modules.factor_risk.factor_exposure.models  # noqa: F401
    import backend.app.modules.factor_risk.factor_sensitivity.models  # noqa: F401
    import backend.app.modules.factor_risk.factor_attribution.models  # noqa: F401
    import backend.app.modules.factor_risk.systematic_risk.models  # noqa: F401
    import backend.app.modules.factor_risk.idiosyncratic_risk.models  # noqa: F401
    import backend.app.modules.factor_risk.factor_correlation.models  # noqa: F401
    import backend.app.modules.factor_risk.factor_monitoring.models  # noqa: F401
    import backend.app.modules.market_microstructure.bid_ask_spread.models  # noqa: F401
    import backend.app.modules.market_microstructure.order_book_depth.models  # noqa: F401
    import backend.app.modules.market_microstructure.liquidity_estimation.models  # noqa: F401
    import backend.app.modules.market_microstructure.market_impact.models  # noqa: F401
    import backend.app.modules.market_microstructure.slippage_estimation.models  # noqa: F401
    import backend.app.modules.market_microstructure.liquidity_stress_testing.models  # noqa: F401
    import backend.app.modules.market_microstructure.position_liquidation.models  # noqa: F401
    import backend.app.modules.market_microstructure.order_book_imbalance.models  # noqa: F401
    import backend.app.modules.market_microstructure.microstructure_monitoring.models  # noqa: F401
    import backend.app.modules.scenario_analysis.historical_scenarios.models  # noqa: F401
    import backend.app.modules.scenario_analysis.hypothetical_scenarios.models  # noqa: F401
    import backend.app.modules.scenario_analysis.market_crash.models  # noqa: F401
    import backend.app.modules.scenario_analysis.sector_shock.models  # noqa: F401
    import backend.app.modules.scenario_analysis.correlation_shock.models  # noqa: F401
    import backend.app.modules.scenario_analysis.liquidity_stress.models  # noqa: F401
    import backend.app.modules.scenario_analysis.monte_carlo.models  # noqa: F401
    import backend.app.modules.scenario_analysis.scenario_comparison.models  # noqa: F401
    import backend.app.modules.scenario_analysis.loss_attribution.models  # noqa: F401
    import backend.app.modules.risk_limits.portfolio_risk_limits.models  # noqa: F401
    import backend.app.modules.risk_limits.position_limits.models  # noqa: F401
    import backend.app.modules.risk_limits.sector_limits.models  # noqa: F401
    import backend.app.modules.risk_limits.liquidity_limits.models  # noqa: F401
    import backend.app.modules.risk_limits.dynamic_limits.models.dynamic_limit_models  # noqa: F401
    import backend.app.modules.risk_limits.breach_detection.models.breach_detection_models  # noqa: F401
    import backend.app.modules.risk_limits.breach_classification.models.breach_classification_models  # noqa: F401
    import backend.app.modules.risk_limits.risk_escalation.models.risk_escalation_models  # noqa: F401
    import backend.app.modules.risk_limits.pretrade_risk_checks.models.pretrade_risk_models  # noqa: F401
    import backend.app.modules.risk_alerts.models.risk_alerts_models  # noqa: F401
    import backend.app.modules.risk_alerts.market_alerts.models.market_alerts_models  # noqa: F401
    import backend.app.modules.risk_alerts.liquidity_alerts.models.liquidity_alerts_models  # noqa: F401
    import backend.app.modules.risk_alerts.portfolio_alerts.models.portfolio_alerts_models  # noqa: F401
    import backend.app.modules.risk_alerts.alert_prioritization.models.alert_prioritization_models  # noqa: F401
    import backend.app.modules.risk_alerts.alert_management.models.alert_management_models  # noqa: F401
    import backend.app.modules.risk_alerts.notification_channels.models.notification_channels_models  # noqa: F401
    import backend.app.modules.risk_alerts.alert_history.models.alert_history_models  # noqa: F401
    import backend.app.modules.dashboard_visualization.alerts_dashboard.models.alerts_dashboard_models  # noqa: F401
    import backend.app.modules.dashboard_visualization.stress_dashboard.models.stress_dashboard_models  # noqa: F401
    import backend.app.modules.dashboard_visualization.historical_analytics.models.historical_analytics_models  # noqa: F401
    import backend.app.modules.dashboard_visualization.custom_views.models.custom_views_models  # noqa: F401
    import backend.app.modules.reporting_attribution_audit.daily_risk_reports.models.daily_risk_report_models  # noqa: F401
    import backend.app.modules.reporting_attribution_audit.portfolio_performance.models.performance_report_models  # noqa: F401
    import backend.app.modules.reporting_attribution_audit.risk_attribution.models.risk_attribution_models  # noqa: F401
    import backend.app.modules.reporting_attribution_audit.stress_testing.models.stress_report_models  # noqa: F401
    import backend.app.modules.reporting_attribution_audit.liquidity.models.liquidity_report_models  # noqa: F401
    import backend.app.modules.reporting_attribution_audit.export_engine.models.export_models  # noqa: F401
    import backend.app.modules.reporting_attribution_audit.audit_trail.models.audit_models  # noqa: F401
    import backend.app.modules.reporting_attribution_audit.report_archive.models.archive_models  # noqa: F401
    import backend.app.modules.infrastructure_platform.database_infrastructure.models.database_models  # noqa: F401
    import backend.app.modules.infrastructure_platform.authentication.models.auth_models  # noqa: F401
    import backend.app.modules.infrastructure_platform.authorization.models.authz_models  # noqa: F401
    import backend.app.modules.infrastructure_platform.encryption.models.encryption_models  # noqa: F401
    import backend.app.modules.infrastructure_platform.system_monitoring.models.monitoring_models  # noqa: F401
    import backend.app.modules.infrastructure_platform.testing_infrastructure.models.testing_models  # noqa: F401
    import backend.app.modules.infrastructure_platform.deployment.models.deployment_models  # noqa: F401
    import backend.app.modules.infrastructure_platform.operational_safety.models.safety_models  # noqa: F401
    import backend.app.modules.feed_registry.coverage.models  # noqa: F401
    import backend.app.modules.instrument_reference_data.asset_class_specs.models  # noqa: F401
    import backend.app.modules.instrument_reference_data.benchmarks.models  # noqa: F401
    import backend.app.modules.instrument_reference_data.point_in_time.models  # noqa: F401
    import backend.app.modules.instrument_reference_data.esg.models  # noqa: F401
    import backend.app.modules.market_reference_data.models  # noqa: F401
    import backend.app.modules.portfolio_management.private_assets.models  # noqa: F401
    import backend.app.modules.portfolio_management.accounting_coverage.models  # noqa: F401
    import backend.app.modules.risk_governance.parameters.models  # noqa: F401
    import backend.app.modules.risk_governance.validation.models  # noqa: F401
    import backend.app.modules.derivatives_risk.models  # noqa: F401
    import backend.app.modules.credit_counterparty_risk.models  # noqa: F401
    import backend.app.modules.portfolio_analytics.attribution.models  # noqa: F401
    import backend.app.modules.cross_asset_valuation.models  # noqa: F401
    import backend.app.modules.calculation_engine.models  # noqa: F401
    import backend.app.modules.market_data_quality.rule_registry.models  # noqa: F401
    import backend.app.modules.market_data_quality.source_authority.models  # noqa: F401
    import backend.app.modules.market_data_quality.reconciliation.models  # noqa: F401
    import backend.app.modules.market_data_quality.overrides.models  # noqa: F401
    import backend.app.modules.data_governance.models  # noqa: F401
    import backend.app.modules.data_governance.evidence_and_audit  # noqa: F401
    import backend.app.modules.risk_governance.model_inventory.models  # noqa: F401
    import backend.app.modules.regulatory_reporting.models  # noqa: F401
    import backend.app.modules.enterprise_security.sso_mfa  # noqa: F401
    import backend.app.modules.enterprise_security.abac_sod  # noqa: F401
    import backend.app.modules.enterprise_security.posture_residency  # noqa: F401
    import backend.app.modules.operational_resilience.registry_ha  # noqa: F401
    import backend.app.modules.operational_resilience.backup_dr  # noqa: F401
    import backend.app.modules.operational_resilience.alerts_incidents_ops  # noqa: F401
    import backend.app.modules.quality_validation.registry_and_golden  # noqa: F401
    import backend.app.modules.quality_validation.verification_and_shadow  # noqa: F401
    import backend.app.modules.dashboard_visualization.explainable_ux.contracts  # noqa: F401
    import backend.app.modules.risk_governance.methodologies.models  # noqa: F401
    import backend.app.modules.portfolio_management.accounting_ledger.models  # noqa: F401
    import backend.app.modules.cross_asset_valuation.ipv_controls  # noqa: F401
    import backend.app.modules.data_governance.institutional_controls  # noqa: F401
    import backend.app.modules.data_governance.config_control  # noqa: F401
    import backend.app.modules.risk_limits.ownership_governance  # noqa: F401
    import backend.app.modules.risk_governance.governance_controls  # noqa: F401
    import backend.app.modules.operational_resilience.scale_and_latency  # noqa: F401
    import backend.app.modules.operational_resilience.production_ops  # noqa: F401
    import backend.app.modules.market_data_quality.reconciliation.control_totals  # noqa: F401
    _ensure_models_imported_tail = True


def _ensure_additive_columns(sync_conn) -> None:
    """Idempotently add new nullable/defaulted columns to existing tables."""
    from sqlalchemy import inspect, text

    ts_type = "TIMESTAMP" if sync_conn.dialect.name == "postgresql" else "DATETIME"
    inspector = inspect(sync_conn)
    additions = {
        "corporate_actions": [
            ("validation_status", "VARCHAR(32) NOT NULL DEFAULT 'VERIFIED'"),
            ("dedup_key", "VARCHAR(128)"),
            ("source_publication_time", ts_type),
            ("source_ingestion_time", ts_type),
            ("knowledge_from", ts_type),
            ("knowledge_to", ts_type),
        ],
        "external_identifier_mappings": [
            ("confidence_score", "FLOAT DEFAULT 1.0"),
            ("review_status", "VARCHAR(32) NOT NULL DEFAULT 'AUTO_VERIFIED'"),
            ("approved_by", "VARCHAR(64)"),
            ("approved_at", ts_type),
        ],
    }
    existing_tables = set(inspector.get_table_names())
    for table_name, cols in additions.items():
        if table_name not in existing_tables:
            continue
        existing_cols = {c["name"] for c in inspector.get_columns(table_name)}
        for col_name, col_ddl in cols:
            if col_name not in existing_cols:
                sync_conn.execute(
                    text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_ddl}")
                )


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency providing a transaction-managed async session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
