"""Comprehensive Tests for M21 Model Inventory, M22 Data Governance/Lineage, and M23 Regulatory Reporting."""
from datetime import date
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from backend.app.core.database import Base
import backend.app.modules.data_governance.models  # noqa: F401
import backend.app.modules.data_governance.evidence_and_audit  # noqa: F401
import backend.app.modules.calculation_engine.models  # noqa: F401
import backend.app.modules.risk_governance.model_inventory.models  # noqa: F401
import backend.app.modules.regulatory_reporting.models  # noqa: F401

from backend.app.modules.data_governance.models import (
    ApprovalStatus,
    CertificationStatus,
    ChangeStatus,
    LineageGranularity,
)
from backend.app.modules.data_governance.schemas import (
    ApprovalCreate,
    ApprovalDecisionRequest,
    CertificationCreate,
    CertificationDecisionRequest,
    ChangeRequestCreate,
    DatasetVersionCreate,
    GovernedDatasetCreate,
    LineageEdgeCreate,
)
from backend.app.modules.data_governance.service import DataGovernanceService
from backend.app.modules.regulatory_reporting.models import RegulatoryReportStatus
from backend.app.modules.regulatory_reporting.schemas import (
    ObligationCreate,
    ReportGenerateRequest,
    ReportSubmitRequest,
    TemplateCreate,
)
from backend.app.modules.regulatory_reporting.service import RegulatoryReportingService
from backend.app.modules.risk_governance.model_inventory.models import ModelVersionStatus
from backend.app.modules.risk_governance.model_inventory.schemas import (
    GovernedModelCreate,
    ModelApproveRequest,
    ModelValidateRequest,
    ModelVersionCreate,
)
from backend.app.modules.risk_governance.model_inventory.service import (
    ModelInventoryService,
)


@pytest_asyncio.fixture
async def db_session() -> AsyncSession:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with session_maker() as session:
        yield session
    await engine.dispose()


@pytest.mark.asyncio
async def test_m22_lineage_certification_approvals_and_changes(db_session: AsyncSession):
    ds_raw = await DataGovernanceService.register_dataset(
        db_session,
        GovernedDatasetCreate(
            dataset_code="RAW_EQ_PRICES",
            dataset_name="Raw Equity Prices",
            data_domain="MARKET_DATA",
            source_system="UPSTOX",
            business_owner="desk_head",
            technical_owner="data_eng",
            data_steward="steward_1",
        ),
    )
    ds_norm = await DataGovernanceService.register_dataset(
        db_session,
        GovernedDatasetCreate(
            dataset_code="NORM_EQ_PRICES",
            dataset_name="Normalized Equity Prices",
            data_domain="MARKET_DATA",
            source_system="M02_NORMALIZER",
            business_owner="desk_head",
            technical_owner="data_eng",
            data_steward="steward_1",
        ),
    )

    v_raw = await DataGovernanceService.create_dataset_version(
        db_session,
        DatasetVersionCreate(
            dataset_id=ds_raw.dataset_id,
            granularity=LineageGranularity.BATCH,
            source_provider="UPSTOX",
            source_batch_or_file="batch_20260601.parquet",
        ),
    )
    v_norm = await DataGovernanceService.create_dataset_version(
        db_session,
        DatasetVersionCreate(
            dataset_id=ds_norm.dataset_id,
            granularity=LineageGranularity.BATCH,
            source_provider="INTERNAL",
        ),
    )
    await DataGovernanceService.add_lineage_edge(
        db_session,
        LineageEdgeCreate(
            parent_version_id=v_raw.version_id,
            child_version_id=v_norm.version_id,
            transformation_name="CurrencyAndTickNormalization",
            source_module="M02",
        ),
    )
    lin = await DataGovernanceService.traverse_lineage(db_session, v_norm.version_id)
    assert lin["upstream_versions"] == [v_raw.version_id]

    # Certification SOD check
    cert = await DataGovernanceService.create_certification(
        db_session,
        CertificationCreate(
            dataset_id=ds_norm.dataset_id,
            version_id=v_norm.version_id,
            requested_by="steward_1",
            checklist_passed=True,
            valid_until=date(2026, 12, 31),
        ),
    )
    with pytest.raises(ValueError, match="Separation of duties"):
        await DataGovernanceService.decide_certification(
            db_session,
            cert.certification_id,
            CertificationDecisionRequest(reviewer_id="steward_1", decision=CertificationStatus.CERTIFIED),
        )
    cert_ok = await DataGovernanceService.decide_certification(
        db_session,
        cert.certification_id,
        CertificationDecisionRequest(reviewer_id="governance_lead", decision=CertificationStatus.CERTIFIED),
    )
    assert cert_ok.status == CertificationStatus.CERTIFIED.value

    # Approval SOD & mandatory rejection reason
    apr = await DataGovernanceService.create_approval_request(
        db_session,
        ApprovalCreate(
            workflow_type="LIMIT_CHANGE",
            target_entity_type="RISK_LIMIT",
            target_entity_id="LIM_VAR_1",
            requester_id="pm_alice",
            justification="Increase desk VaR limit",
        ),
    )
    with pytest.raises(ValueError, match="Separation of duties"):
        await DataGovernanceService.decide_approval(
            db_session, apr.approval_id, ApprovalDecisionRequest(approver_id="pm_alice", approved=True)
        )
    with pytest.raises(ValueError, match="Mandatory rejection reason"):
        await DataGovernanceService.decide_approval(
            db_session, apr.approval_id, ApprovalDecisionRequest(approver_id="cro_bob", approved=False)
        )
    apr_done = await DataGovernanceService.decide_approval(
        db_session,
        apr.approval_id,
        ApprovalDecisionRequest(approver_id="cro_bob", approved=False, decision_notes="Exceeds board appetite"),
    )
    assert apr_done.status == ApprovalStatus.REJECTED.value

    # Change Management
    chg = await DataGovernanceService.create_change_request(
        db_session,
        ChangeRequestCreate(
            title="Update Corporate Action Split Factor Logic",
            change_category="DATA_TRANSFORMATION",
            requester_id="dev_1",
            business_justification="Handle bonus + split combined ex-dates",
            affected_modules=["M05", "M09", "M12"],
            rollback_plan="Revert to v1.0.0 transformation",
        ),
    )
    chg_app = await DataGovernanceService.approve_change(db_session, chg.change_id, "lead_2")
    assert chg_app.status == ChangeStatus.APPROVED.value
    chg_ver = await DataGovernanceService.verify_change(db_session, chg.change_id, "qa_3")
    assert chg_ver.status == ChangeStatus.VERIFIED.value


@pytest.mark.asyncio
async def test_m21_model_inventory_validation_and_approval_gates(db_session: AsyncSession):
    mdl = await ModelInventoryService.register_model(
        db_session,
        GovernedModelCreate(
            model_code="ES_HIST_V2",
            model_name="Historical Expected Shortfall",
            model_category="EXPECTED_SHORTFALL",
            model_owner="head_quant",
            model_developer="quant_dev",
            intended_use="Daily portfolio tail risk",
            applicable_asset_classes=["EQUITIES", "FX"],
        ),
    )
    ver = await ModelInventoryService.create_version(
        db_session,
        mdl.model_id,
        ModelVersionCreate(
            change_summary="Fractional tail boundary weighting",
            source_code_revision="410a942",
        ),
    )
    assert ver.status == ModelVersionStatus.REGISTERED.value

    # Cannot approve without passing independent validation
    with pytest.raises(ValueError, match="independent validation"):
        await ModelInventoryService.approve_version(
            db_session,
            ver.version_id,
            ModelApproveRequest(approver_id="mrc_chair", effective_date=date(2026, 6, 1)),
        )

    # Developer cannot validate own model
    with pytest.raises(ValueError, match="Separation of duties"):
        await ModelInventoryService.validate_version(
            db_session, ver.version_id, ModelValidateRequest(validator_id="quant_dev", passed=True)
        )

    ver_val = await ModelInventoryService.validate_version(
        db_session, ver.version_id, ModelValidateRequest(validator_id="indep_val", passed=True)
    )
    assert ver_val.status == ModelVersionStatus.VALIDATED.value

    ver_prod = await ModelInventoryService.approve_version(
        db_session,
        ver.version_id,
        ModelApproveRequest(approver_id="mrc_chair", effective_date=date(2026, 6, 1), promote_to_production=True),
    )
    assert ver_prod.status == ModelVersionStatus.PRODUCTION.value


@pytest.mark.asyncio
async def test_m23_regulatory_reporting_validation_sod_and_resubmission(db_session: AsyncSession):
    obl = await RegulatoryReportingService.create_obligation(
        db_session,
        ObligationCreate(
            obligation_code="SEBI_AIF_QTR",
            framework_name="SEBI AIF Quarterly Risk Filing",
            jurisdiction="IN",
            regulatory_authority="SEBI",
            legal_entity="Alpha India Fund I",
            reporting_frequency="QUARTERLY",
            retention_days=2920,
            compliance_owner="cco_india",
        ),
    )
    tmpl = await RegulatoryReportingService.create_template(
        db_session,
        TemplateCreate(
            obligation_id=obl.obligation_id,
            template_code="AIF_CAT3_LEV",
            schema_version="2.1.0",
            required_fields=["total_nav", "gross_leverage", "var_99"],
        ),
    )

    # Missing required field -> VALIDATION_FAILED, cannot approve
    bad_rep = await RegulatoryReportingService.generate_report(
        db_session,
        ReportGenerateRequest(
            obligation_id=obl.obligation_id,
            template_id=tmpl.template_id,
            portfolio_id="PORT_IN_1",
            reporting_period="2026-Q2",
            cutoff_date=date(2026, 6, 30),
            currency="INR",
            reported_values={"total_nav": "500000000", "gross_leverage": "1.25"},
            unavailable_fields=["var_99"],
            prepared_by="ops_analyst",
        ),
    )
    assert bad_rep.status == RegulatoryReportStatus.VALIDATION_FAILED.value
    with pytest.raises(ValueError, match="validation failures"):
        await RegulatoryReportingService.approve_report(db_session, bad_rep.report_id, "cco_india")

    # Complete report -> approve (SOD enforced) -> submit with evidence -> resubmission
    rep1 = await RegulatoryReportingService.generate_report(
        db_session,
        ReportGenerateRequest(
            obligation_id=obl.obligation_id,
            template_id=tmpl.template_id,
            portfolio_id="PORT_IN_1",
            reporting_period="2026-Q2",
            cutoff_date=date(2026, 6, 30),
            currency="INR",
            reported_values={"total_nav": "500000000", "gross_leverage": "1.25", "var_99": "12500000"},
            prepared_by="ops_analyst",
        ),
    )
    with pytest.raises(ValueError, match="Separation of duties"):
        await RegulatoryReportingService.approve_report(db_session, rep1.report_id, "ops_analyst")

    rep1_app = await RegulatoryReportingService.approve_report(db_session, rep1.report_id, "cco_india")
    assert rep1_app.status == RegulatoryReportStatus.READY_FOR_SUBMISSION.value

    rep1_sub = await RegulatoryReportingService.record_submission(
        db_session,
        rep1.report_id,
        ReportSubmitRequest(submitted_by="cco_india", submission_evidence_ref="SEBI_ACK_2026_Q2_991"),
    )
    assert rep1_sub.status == RegulatoryReportStatus.SUBMITTED.value

    # Resubmission retains link to original report
    rep2 = await RegulatoryReportingService.generate_report(
        db_session,
        ReportGenerateRequest(
            obligation_id=obl.obligation_id,
            template_id=tmpl.template_id,
            portfolio_id="PORT_IN_1",
            reporting_period="2026-Q2",
            cutoff_date=date(2026, 6, 30),
            currency="INR",
            reported_values={"total_nav": "501000000", "gross_leverage": "1.24", "var_99": "12400000"},
            prepared_by="ops_analyst",
            resubmission_of_report_id=rep1.report_id,
        ),
    )
    await RegulatoryReportingService.approve_report(db_session, rep2.report_id, "cco_india")
    rep2_resub = await RegulatoryReportingService.record_submission(
        db_session,
        rep2.report_id,
        ReportSubmitRequest(submitted_by="cco_india", submission_evidence_ref="SEBI_ACK_2026_Q2_992_REV"),
    )
    assert rep2_resub.status == RegulatoryReportStatus.RESUBMITTED.value


@pytest.mark.asyncio
async def test_m22_audit_hash_chain_redaction_evidence_and_provenance(db_session: AsyncSession):
    from backend.app.modules.calculation_engine.schemas import (
        CalculationRunCompleteRequest,
        CalculationRunSubmitRequest,
    )
    from backend.app.modules.calculation_engine.service import CalculationEngineService
    from backend.app.modules.data_governance.evidence_and_audit import (
        GovernanceAuditAndEvidenceService,
    )

    ev1 = await GovernanceAuditAndEvidenceService.record_audit_event(
        db_session,
        event_type="FEED_CREDENTIAL_UPDATE",
        event_category="SECURITY_EVENT",
        actor_id="admin_1",
        source_module="M01",
        target_entity_type="FEED",
        target_entity_id="UPSTOX_FEED",
        operation="UPDATE",
        after_state={"api_key": "super_secret_123", "status": "ACTIVE"},
    )
    assert ev1.after_state["api_key"] == "[REDACTED]"

    ev2 = await GovernanceAuditAndEvidenceService.record_audit_event(
        db_session,
        event_type="LIMIT_UPDATED",
        event_category="CONTROL_DECISION",
        actor_id="cro_1",
        source_module="M18",
        target_entity_type="FEED",
        target_entity_id="UPSTOX_FEED",
        operation="APPROVE",
    )
    assert ev2.prev_hash == ev1.event_hash

    check = await GovernanceAuditAndEvidenceService.verify_audit_chain(db_session)
    assert check["chain_intact"] is True
    assert check["total_events_checked"] == 2

    hist = await GovernanceAuditAndEvidenceService.get_entity_audit_history(
        db_session, "FEED", "UPSTOX_FEED"
    )
    assert len(hist) == 2

    art = await GovernanceAuditAndEvidenceService.register_evidence(
        db_session,
        target_entity_type="MODEL_VERSION",
        target_entity_id="MVER_1",
        file_name="validation_report.pdf",
        media_type="application/pdf",
        file_size_bytes=204800,
        sha256_checksum="a" * 64,
        storage_uri="evidence/models/MVER_1/validation_report.pdf",
        uploaded_by="validator_1",
        legal_hold=True,
    )
    assert art.legal_hold is True

    run = await CalculationEngineService.submit_run(
        db_session,
        CalculationRunSubmitRequest(
            calculation_type="PORTFOLIO_ES",
            portfolio_id="PORT_1",
            model_id="MDL_ES",
            model_version="2.0.0",
            random_seed=42,
            input_references={"prices": "DSV_123"},
        ),
    )
    await CalculationEngineService.start_run(db_session, run.run_id)
    await CalculationEngineService.complete_run(
        db_session, run.run_id, CalculationRunCompleteRequest(outputs_summary={"es_99": 32500.0})
    )
    prov = await GovernanceAuditAndEvidenceService.get_calculation_provenance(
        db_session, run.run_id
    )
    assert prov["reproducibility_classification"] == "EXACT_REPRODUCTION_CAPABLE"
    assert prov["snapshot"]["output_hash"] is not None
