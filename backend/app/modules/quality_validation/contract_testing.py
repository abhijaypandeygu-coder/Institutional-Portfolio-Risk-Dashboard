"""M29 Contract Registry, Schema-Diff, Provider Drift & Financial Schema Audit Utilities."""
from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Mapping, Optional
from pydantic import BaseModel, Field
from sqlalchemy import Float, Table


class ContractCategory(str, Enum):
    API = "API"
    SCHEMA = "SCHEMA"
    DATABASE = "DATABASE"
    MODULE = "MODULE"
    PROVIDER = "PROVIDER"
    JOB_EVENT = "JOB_EVENT"
    CALCULATION = "CALCULATION"
    REPORTING = "REPORTING"


class CompatibilityClassification(str, Enum):
    IDENTICAL = "IDENTICAL"
    BACKWARD_COMPATIBLE = "BACKWARD_COMPATIBLE"
    POTENTIALLY_BREAKING = "POTENTIALLY_BREAKING"
    BREAKING = "BREAKING"


class ContractLifecycleStatus(str, Enum):
    ACTIVE = "ACTIVE"
    DEPRECATED = "DEPRECATED"
    RETIRED = "RETIRED"


class ContractRecord(BaseModel):
    contract_id: str
    contract_name: str
    category: ContractCategory
    producer: str
    consumer: str
    owning_module: str
    version: str = "1.0.0"
    status: ContractLifecycleStatus = ContractLifecycleStatus.ACTIVE
    compatibility_policy: str = "BACKWARD_COMPATIBLE_WITHIN_MAJOR"
    schema_reference: str
    semantic_units: Dict[str, str] = Field(default_factory=dict)
    deprecated_reason: Optional[str] = None
    replacement_contract_id: Optional[str] = None


class SchemaChangeItem(BaseModel):
    field: str
    change_type: str
    severity: CompatibilityClassification
    description: str


class CompatibilityReport(BaseModel):
    contract_id: str
    previous_version: str
    proposed_version: str
    classification: CompatibilityClassification
    added_fields: List[str] = Field(default_factory=list)
    removed_fields: List[str] = Field(default_factory=list)
    type_changes: List[str] = Field(default_factory=list)
    constraint_changes: List[str] = Field(default_factory=list)
    semantic_changes: List[str] = Field(default_factory=list)
    changes: List[SchemaChangeItem] = Field(default_factory=list)
    requires_migration: bool = False


AUTHORITATIVE_CONTRACTS: Dict[str, ContractRecord] = {
    "CTR-API-ERROR-V1": ContractRecord(
        contract_id="CTR-API-ERROR-V1",
        contract_name="Institutional API Error Envelope",
        category=ContractCategory.API,
        producer="M27/backend_api",
        consumer="M25/Frontend & API Clients",
        owning_module="M27",
        version="1.0.0",
        schema_reference="backend.app.modules.infrastructure_platform.backend_api.schemas.common_schemas:APIErrorEnvelope",
    ),
    "CTR-MOD-M01-M02-V1": ContractRecord(
        contract_id="CTR-MOD-M01-M02-V1",
        contract_name="Feed Configuration to Ingestion Start Contract",
        category=ContractCategory.MODULE,
        producer="M01",
        consumer="M02",
        owning_module="M01",
        version="1.0.0",
        schema_reference="backend.app.modules.feed_registry.schemas:FeedResponse",
    ),
    "CTR-MOD-M02-M03-V1": ContractRecord(
        contract_id="CTR-MOD-M02-M03-V1",
        contract_name="Market Observation to Price Validation Contract",
        category=ContractCategory.MODULE,
        producer="M02",
        consumer="M03",
        owning_module="M03",
        version="1.0.0",
        schema_reference="backend.app.modules.market_data_quality.price_validation.schemas:PriceObservationInput",
        semantic_units={"raw_price": "NATIVE_CURRENCY_PRICE"},
    ),
    "CTR-MOD-M08-M09-V1": ContractRecord(
        contract_id="CTR-MOD-M08-M09-V1",
        contract_name="Position Snapshot to Cross-Asset Valuation Contract",
        category=ContractCategory.MODULE,
        producer="M08",
        consumer="M09",
        owning_module="M08",
        version="1.0.0",
        schema_reference="backend.app.modules.portfolio_management.position_management.schemas:PositionSnapshotResponse",
        semantic_units={"net_signed_quantity": "SIGNED_UNITS"},
    ),
    "CTR-CALC-M20-RUN-V1": ContractRecord(
        contract_id="CTR-CALC-M20-RUN-V1",
        contract_name="Calculation Job Submission & Immutable Snapshot Contract",
        category=ContractCategory.JOB_EVENT,
        producer="M20",
        consumer="M09-M19/M21/M22",
        owning_module="M20",
        version="1.0.0",
        schema_reference="backend.app.modules.calculation_engine.schemas:CalculationRunSubmitRequest",
    ),
    "CTR-UX-METRIC-V1": ContractRecord(
        contract_id="CTR-UX-METRIC-V1",
        contract_name="Explainable Risk & Dashboard Metric Envelope",
        category=ContractCategory.CALCULATION,
        producer="M11-M17/M20",
        consumer="M24/M25",
        owning_module="M25",
        version="1.0.0",
        schema_reference="backend.app.modules.dashboard_visualization.explainable_ux.contracts:ExplainableMetricEnvelope",
    ),
    "CTR-RPT-EXPORT-V1": ContractRecord(
        contract_id="CTR-RPT-EXPORT-V1",
        contract_name="Institutional Dataset Export Request & Artifact Contract",
        category=ContractCategory.REPORTING,
        producer="M24",
        consumer="M25/External Auditors",
        owning_module="M24",
        version="1.0.0",
        schema_reference="backend.app.modules.reporting_attribution_audit.export_engine.schemas.export_schemas:ExportCreateRequest",
    ),
    "CTR-PRV-EXT-ENVELOPE-V1": ContractRecord(
        contract_id="CTR-PRV-EXT-ENVELOPE-V1",
        contract_name="Normalized External Provider Envelope",
        category=ContractCategory.PROVIDER,
        producer="External Providers (FRED/SEC/FMP/Upstox)",
        consumer="M02/M03",
        owning_module="M02",
        version="1.0.0",
        schema_reference="backend.app.modules.external_data.service:ExternalDataService",
    ),
}


def _extract_prop_type(prop: Mapping[str, Any]) -> str:
    if "type" in prop:
        return str(prop["type"])
    if "anyOf" in prop:
        types = sorted(str(item.get("type", item.get("$ref", "unknown"))) for item in prop["anyOf"])
        return "|".join(types)
    if "$ref" in prop:
        return str(prop["$ref"])
    return "object"


def compare_json_schemas(
    baseline: Mapping[str, Any],
    candidate: Mapping[str, Any],
    *,
    contract_id: str = "UNSPECIFIED",
    previous_version: str = "1.0.0",
    proposed_version: str = "1.1.0",
    semantic_before: Optional[Mapping[str, str]] = None,
    semantic_after: Optional[Mapping[str, str]] = None,
) -> CompatibilityReport:
    """Compare two Pydantic/OpenAPI JSON Schemas and classify backward compatibility."""
    base_props: Mapping[str, Any] = baseline.get("properties", {})
    cand_props: Mapping[str, Any] = candidate.get("properties", {})
    base_req = set(baseline.get("required", []))
    cand_req = set(candidate.get("required", []))

    added = sorted(set(cand_props) - set(base_props))
    removed = sorted(set(base_props) - set(cand_props))
    changes: List[SchemaChangeItem] = []
    type_changes: List[str] = []
    constraint_changes: List[str] = []
    semantic_changes: List[str] = []

    for f in removed:
        changes.append(
            SchemaChangeItem(
                field=f,
                change_type="FIELD_REMOVED",
                severity=CompatibilityClassification.BREAKING,
                description=f"Field '{f}' was removed from schema.",
            )
        )

    for f in added:
        if f in cand_req:
            changes.append(
                SchemaChangeItem(
                    field=f,
                    change_type="REQUIRED_FIELD_ADDED",
                    severity=CompatibilityClassification.BREAKING,
                    description=f"New mandatory field '{f}' added without default.",
                )
            )
        else:
            changes.append(
                SchemaChangeItem(
                    field=f,
                    change_type="OPTIONAL_FIELD_ADDED",
                    severity=CompatibilityClassification.BACKWARD_COMPATIBLE,
                    description=f"Optional field '{f}' added.",
                )
            )

    for f in sorted(set(base_props) & set(cand_props)):
        bp = base_props[f]
        cp = cand_props[f]
        bt = _extract_prop_type(bp)
        ct = _extract_prop_type(cp)
        if bt != ct:
            type_changes.append(f"{f}: {bt} -> {ct}")
            changes.append(
                SchemaChangeItem(
                    field=f,
                    change_type="TYPE_CHANGED",
                    severity=CompatibilityClassification.BREAKING,
                    description=f"Field '{f}' changed type from '{bt}' to '{ct}'.",
                )
            )

        if f not in base_req and f in cand_req:
            constraint_changes.append(f"{f}: optional -> required")
            changes.append(
                SchemaChangeItem(
                    field=f,
                    change_type="OPTIONAL_MADE_REQUIRED",
                    severity=CompatibilityClassification.BREAKING,
                    description=f"Optional field '{f}' became required.",
                )
            )

        if "enum" in bp and "enum" in cp:
            removed_enums = sorted(set(bp["enum"]) - set(cp["enum"]))
            added_enums = sorted(set(cp["enum"]) - set(bp["enum"]))
            if removed_enums:
                constraint_changes.append(f"{f}: removed enum {removed_enums}")
                changes.append(
                    SchemaChangeItem(
                        field=f,
                        change_type="ENUM_VALUE_REMOVED",
                        severity=CompatibilityClassification.BREAKING,
                        description=f"Field '{f}' removed enum values {removed_enums}.",
                    )
                )
            elif added_enums:
                constraint_changes.append(f"{f}: added enum {added_enums}")
                changes.append(
                    SchemaChangeItem(
                        field=f,
                        change_type="ENUM_VALUE_ADDED",
                        severity=CompatibilityClassification.POTENTIALLY_BREAKING,
                        description=f"Field '{f}' added enum values {added_enums}.",
                    )
                )

        for min_key in ("minimum", "minLength"):
            if min_key in bp and min_key in cp and cp[min_key] > bp[min_key]:
                constraint_changes.append(f"{f}: {min_key} tightened {bp[min_key]} -> {cp[min_key]}")
                changes.append(
                    SchemaChangeItem(
                        field=f,
                        change_type="CONSTRAINT_NARROWED",
                        severity=CompatibilityClassification.POTENTIALLY_BREAKING,
                        description=f"Field '{f}' tightened {min_key} from {bp[min_key]} to {cp[min_key]}.",
                    )
                )

    sem_a = dict(semantic_before or {})
    sem_b = dict(semantic_after or {})
    for field_name, unit_before in sem_a.items():
        unit_after = sem_b.get(field_name, unit_before)
        if unit_after != unit_before:
            semantic_changes.append(f"{field_name}: {unit_before} -> {unit_after}")
            changes.append(
                SchemaChangeItem(
                    field=field_name,
                    change_type="SEMANTIC_UNIT_CHANGED",
                    severity=CompatibilityClassification.BREAKING,
                    description=f"Semantic unit/convention for '{field_name}' changed from '{unit_before}' to '{unit_after}'.",
                )
            )

    severities = {c.severity for c in changes}
    if CompatibilityClassification.BREAKING in severities:
        overall = CompatibilityClassification.BREAKING
    elif CompatibilityClassification.POTENTIALLY_BREAKING in severities:
        overall = CompatibilityClassification.POTENTIALLY_BREAKING
    elif CompatibilityClassification.BACKWARD_COMPATIBLE in severities:
        overall = CompatibilityClassification.BACKWARD_COMPATIBLE
    else:
        overall = CompatibilityClassification.IDENTICAL

    return CompatibilityReport(
        contract_id=contract_id,
        previous_version=previous_version,
        proposed_version=proposed_version,
        classification=overall,
        added_fields=added,
        removed_fields=removed,
        type_changes=type_changes,
        constraint_changes=constraint_changes,
        semantic_changes=semantic_changes,
        changes=changes,
        requires_migration=(overall == CompatibilityClassification.BREAKING),
    )


def detect_provider_payload_drift(
    required_fields: Mapping[str, type | tuple[type, ...]],
    observed_payload: Mapping[str, Any],
    optional_fields: Optional[set[str]] = None,
) -> Dict[str, Any]:
    """Detect removed, mistyped, or unexpected fields in an external provider payload."""
    known = set(required_fields.keys()) | (optional_fields or set())
    missing = [k for k in required_fields if k not in observed_payload]
    type_mismatches = [
        k for k, expected_t in required_fields.items()
        if k in observed_payload and observed_payload[k] is not None and not isinstance(observed_payload[k], expected_t)
    ]
    unexpected = sorted(set(observed_payload.keys()) - known)

    if missing or type_mismatches:
        status = "BREAKING_DRIFT"
    elif unexpected:
        status = "COMPATIBLE_EXTENSION"
    else:
        status = "COMPATIBLE"

    return {
        "drift_status": status,
        "missing_required_fields": missing,
        "type_mismatches": type_mismatches,
        "unexpected_fields": unexpected,
    }


_AUTHORITATIVE_MONETARY_PATTERNS = (
    "signed_market_value",
    "signed_cost_basis",
    "unrealized_pnl",
    "realized_pnl",
    "net_signed_quantity",
    "settled_quantity",
    "mark_price",
)


def audit_authoritative_financial_columns(tables: Mapping[str, Table]) -> List[str]:
    """Return any authoritative accounting/valuation columns improperly defined as binary Float."""
    violations: List[str] = []
    for tname, tbl in sorted(tables.items()):
        for col in tbl.columns:
            if any(pat in col.name for pat in _AUTHORITATIVE_MONETARY_PATTERNS):
                if isinstance(col.type, Float):
                    violations.append(f"{tname}.{col.name} uses Float instead of Numeric")
    return violations
