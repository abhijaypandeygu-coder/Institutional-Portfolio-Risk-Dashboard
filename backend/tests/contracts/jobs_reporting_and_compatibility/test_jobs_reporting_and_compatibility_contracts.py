"""M29.07-M29.11 Job/Event, Calculation Provenance, Export Dataset, and Schema Versioning/Diff Contracts."""
from datetime import date, datetime, timezone
import importlib
import json
from pathlib import Path
from pydantic import ValidationError
import pytest

from backend.app.modules.calculation_engine.schemas import (
    CalculationRunSubmitRequest,
    SnapshotResponse,
)
from backend.app.modules.quality_validation.contract_testing import (
    AUTHORITATIVE_CONTRACTS,
    CompatibilityClassification,
    compare_json_schemas,
)
from backend.app.modules.reporting_attribution_audit.export_engine.registry.dataset_registry import (
    DATASET_DEFINITIONS,
)


@pytest.mark.contract
@pytest.mark.job_contract
def test_calculation_job_backward_compatible_payload_and_provenance_snapshot_contract():
    """Verify older minimal job payloads parse cleanly and SnapshotResponse enforces immutable provenance."""
    # Minimal v1.0 producer payload (omits optional seed/dependencies)
    minimal_job = CalculationRunSubmitRequest.model_validate(
        {"calculation_type": "HISTORICAL_VAR", "portfolio_id": "PORT_01"}
    )
    assert minimal_job.model_version == "1.0.0"
    assert minimal_job.priority == 5

    # Out-of-bounds priority must fail contract validation
    with pytest.raises(ValidationError):
        CalculationRunSubmitRequest.model_validate(
            {"calculation_type": "HISTORICAL_VAR", "priority": 99}
        )

    # Output provenance snapshot contract
    now = datetime(2026, 6, 15, 18, 0, tzinfo=timezone.utc)
    snap = SnapshotResponse(
        snapshot_id="SNAP_001",
        run_id="RUN_001",
        calculation_type="HISTORICAL_VAR",
        portfolio_id="PORT_01",
        valuation_date=date(2026, 6, 15),
        model_id="MDL_HIST_VAR",
        model_version="2.0.0",
        input_snapshot={"returns_window_days": 252},
        parameter_config={"confidence_level": 0.99},
        rng_config={"deterministic": True, "seed": None},
        environment_manifest={"python": "3.10"},
        outputs_summary={"var_99_usd": "45210.50"},
        output_hash="sha256:abcdef0123456789",
        is_immutable=True,
        created_at=now,
    )
    dumped = snap.model_dump(mode="json")
    assert dumped["is_immutable"] is True
    assert dumped["model_version"] == "2.0.0"
    assert dumped["output_hash"].startswith("sha256:")


@pytest.mark.contract
@pytest.mark.reporting_contract
def test_export_dataset_registry_column_and_format_contracts():
    """Verify every registered M24 export dataset defines valid formats, schema_version, and ordered columns."""
    assert len(DATASET_DEFINITIONS) >= 1
    for code, spec in DATASET_DEFINITIONS.items():
        assert spec["dataset_code"] == code
        assert spec.get("schema_version")
        assert len(spec.get("supported_formats", [])) >= 1
        fields = spec.get("fields", [])
        assert len(fields) >= 1, f"Dataset {code} has no fields"

        orders = [f["field_order"] for f in fields]
        names = [f["field_name"] for f in fields]
        assert len(names) == len(set(names)), f"Duplicate column names in dataset {code}"
        assert len(orders) == len(set(orders)), f"Duplicate field_order in dataset {code}"
        for col in fields:
            assert col["data_type"] in {
                "STRING", "NUMERIC", "DECIMAL", "FLOAT", "INTEGER", "BOOLEAN", "DATE", "DATETIME", "TIMESTAMP"
            }


@pytest.mark.contract
@pytest.mark.compatibility_contract
def test_registered_contracts_match_versioned_baseline_artifact():
    """Verify live Pydantic models satisfy every baseline required field in contract_registry_v1.json."""
    artifact_path = Path(__file__).resolve().parents[2] / "contract_artifacts" / "contract_registry_v1.json"
    artifact = json.loads(artifact_path.read_text(encoding="utf-8"))

    for entry in artifact["contracts"]:
        cid = entry["contract_id"]
        assert cid in AUTHORITATIVE_CONTRACTS, f"Unregistered contract {cid}"
        rec = AUTHORITATIVE_CONTRACTS[cid]
        assert rec.version == entry["version"]

        if ":" in rec.schema_reference and "required_fields" in entry:
            mod_name, cls_name = rec.schema_reference.split(":", 1)
            mod = importlib.import_module(mod_name)
            cls = getattr(mod, cls_name)
            if hasattr(cls, "model_json_schema"):
                js = cls.model_json_schema()
                props = set(js.get("properties", {}).keys())
                for req_field in entry["required_fields"]:
                    assert req_field in props, f"Breaking removal of '{req_field}' from {cid} ({cls_name})"


@pytest.mark.contract
@pytest.mark.compatibility_contract
def test_schema_diff_and_breaking_change_classifier():
    """Verify compare_json_schemas distinguishes identical, backward-compatible, potentially breaking, and breaking diffs."""
    v1 = {
        "type": "object",
        "required": ["portfolio_id", "var_amount", "status"],
        "properties": {
            "portfolio_id": {"type": "string", "minLength": 2},
            "var_amount": {"type": "string"},
            "status": {"type": "string", "enum": ["VALID", "STALE"]},
        },
    }

    # 1. Identical -> IDENTICAL
    r_same = compare_json_schemas(v1, v1, contract_id="CTR-TEST")
    assert r_same.classification == CompatibilityClassification.IDENTICAL

    # 2. Optional field added -> BACKWARD_COMPATIBLE
    v1_1_opt = {
        **v1,
        "properties": {**v1["properties"], "confidence_note": {"type": "string"}},
    }
    r_opt = compare_json_schemas(v1, v1_1_opt, contract_id="CTR-TEST")
    assert r_opt.classification == CompatibilityClassification.BACKWARD_COMPATIBLE
    assert r_opt.requires_migration is False
    assert r_opt.added_fields == ["confidence_note"]

    # 3. Constraint tightened / enum added -> POTENTIALLY_BREAKING
    v1_2_tight = {
        **v1,
        "properties": {
            **v1["properties"],
            "portfolio_id": {"type": "string", "minLength": 8},
            "status": {"type": "string", "enum": ["VALID", "STALE", "ESTIMATED"]},
        },
    }
    r_tight = compare_json_schemas(v1, v1_2_tight, contract_id="CTR-TEST")
    assert r_tight.classification == CompatibilityClassification.POTENTIALLY_BREAKING

    # 4. Removed field or type change -> BREAKING
    v2_break = {
        "type": "object",
        "required": ["portfolio_id"],
        "properties": {
            "portfolio_id": {"type": "string"},
            "var_amount": {"type": "number"},  # string Decimal -> binary float number
        },
    }
    r_break = compare_json_schemas(v1, v2_break, contract_id="CTR-TEST", proposed_version="2.0.0")
    assert r_break.classification == CompatibilityClassification.BREAKING
    assert r_break.requires_migration is True
    assert "status" in r_break.removed_fields
    assert any("var_amount" in tc for tc in r_break.type_changes)

    # 5. Semantic unit change without structural change (e.g. decimal -> bps) -> BREAKING
    r_sem = compare_json_schemas(
        v1,
        v1,
        contract_id="CTR-TEST",
        semantic_before={"var_amount": "LOSS_POSITIVE_USD"},
        semantic_after={"var_amount": "PNL_SIGNED_USD"},
    )
    assert r_sem.classification == CompatibilityClassification.BREAKING
    assert len(r_sem.semantic_changes) == 1
