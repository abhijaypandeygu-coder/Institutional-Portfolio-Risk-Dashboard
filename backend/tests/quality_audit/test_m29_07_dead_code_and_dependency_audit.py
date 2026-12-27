"""M29.07 Dead-Code & Dependency Auditing test suite."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.app.modules.quality_validation import dead_code_and_dependency_audit as audit

ROOT = audit.REPO_ROOT


@pytest.fixture(scope="module")
def report():
    return audit.run_full_audit(ROOT, include_external_tools=False)


# ---- M29.07.01 inventory --------------------------------------------------------
@pytest.mark.code_audit
def test_inventory_covers_backend_frontend_and_flags_side_effect_files(report):
    inv = report["inventory_summary"]
    assert inv["python_files"] >= 1000 and inv["typescript_files"] > 50
    assert "backend/app/core/database.py" in inv["side_effect_registration_files"]
    assert "backend/app/main.py" in inv["entrypoints"]


@pytest.mark.code_audit
def test_orm_registration_imports_never_confirmed_unused(report):
    for f in report["findings"]:
        if f["location"].startswith("backend/app/core/database.py") and f["category"] == "unused_import":
            assert f["classification"] == audit.FRAMEWORK


# ---- M29.07.02-05 static analysis accuracy ---------------------------------------
@pytest.mark.code_audit
def test_unused_import_variable_and_unreachable_detection():
    src = (
        "import os\nimport json  # noqa: F401\nfrom typing import Any\n"
        "def f(x: Any):\n    y = 1\n    return x\n    print('dead')\n"
        "async def g():\n    raise RuntimeError()\n    yield {}\n"
    )
    found = {(f.category, f.symbol): f for f in audit.analyze_python_source(src, "backend/app/x.py")}
    assert found[("unused_import", "os")].classification == audit.CONFIRMED_UNUSED
    assert found[("unused_import", "json")].classification == audit.FRAMEWORK
    assert ("unused_import", "Any") not in found  # annotation usage counts
    assert ("unused_variable", "y") in found
    unreachable = [f for f in found.values() if f.category == "unreachable_code"]
    assert {f.classification for f in unreachable} == {audit.CONFIRMED_UNUSED, audit.FRAMEWORK}


@pytest.mark.code_audit
def test_init_reexports_are_public_not_confirmed():
    out = audit.analyze_python_source("from .a import thing\n", "backend/app/pkg/__init__.py")
    assert out[0].classification == audit.PUBLIC_UNUSED


@pytest.mark.code_audit
def test_framework_decorated_private_function_not_flagged_as_dead():
    src = "from fastapi import APIRouter\nrouter = APIRouter()\n@router.get('/x')\ndef _h():\n    return 1\n"
    out = [f for f in audit.analyze_python_source(src, "backend/app/r.py") if f.category == "unused_private_symbol"]
    assert out and out[0].classification == audit.FRAMEWORK


# ---- M29.07.06 duplicates ---------------------------------------------------------
@pytest.mark.code_audit
def test_independent_validation_duplicates_are_not_merge_candidates(tmp_path: Path):
    body = "def calc(xs):\n" + "".join(f"    a{i} = sum(x * {i} for x in xs) / (len(xs) + {i})\n" for i in range(6)) + "    return a0 + a5\n"
    for rel in ("backend/app/modules/risk/math.py",
                "backend/app/modules/infrastructure_platform/testing_infrastructure/reference/math_reference.py"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text(body, encoding="utf-8")
    dups = audit.detect_duplicates(tmp_path)
    assert len(dups) == 1 and dups[0].classification == audit.INTENTIONAL_VALIDATION


# ---- M29.07.07 configuration ------------------------------------------------------
@pytest.mark.code_audit
def test_config_audit_never_leaks_secret_values(report):
    text = json.dumps(report["configuration"]) + json.dumps(
        [f for f in report["findings"] if f["category"] in {"stale_config", "orphan_env_key"}])
    env = (ROOT / ".env.example").read_text(encoding="utf-8")
    for line in env.splitlines():
        if "=" in line and not line.startswith("#"):
            value = line.split("=", 1)[1].strip()
            if len(value) >= 12 and audit.SECRET_KEY_PATTERN.search(line.split("=")[0]):
                assert value not in text
    assert "SECRET_KEY" in report["configuration"]["secret_like_fields"]


# ---- M29.07.08-12 dependencies ----------------------------------------------------
@pytest.mark.dependency_audit
def test_docker_manifest_pinned_runtime_only_and_aligned(report):
    docker = audit.parse_requirements(ROOT / "deployment/docker/requirements.docker.txt")
    assert all(r.pinned for r in docker)
    assert not {r.name for r in docker} & audit.TEST_ONLY_DISTRIBUTIONS
    high = [f for f in report["findings"] if f["category"] in {"manifest_drift", "version_conflict", "lockfile_drift"}
            and f["severity"] == "HIGH" and not f.get("suppressed")]
    assert high == [], high


@pytest.mark.dependency_audit
def test_runtime_only_drivers_classified_framework_managed(report):
    by_name = {f["symbol"]: f for f in report["findings"] if f["category"] == "unused_dependency"}
    for name in ("uvicorn", "asyncpg", "aiosqlite"):
        if name in by_name:
            assert by_name[name]["classification"] == audit.FRAMEWORK


@pytest.mark.dependency_audit
def test_no_vcs_or_unconstrained_supply_chain_references(report):
    assert not [f for f in report["findings"] if f["category"] == "supply_chain" and not f.get("suppressed")]


@pytest.mark.dependency_audit
def test_license_inventory_never_invents_licenses():
    out = audit.license_inventory(["definitely-not-installed-pkg-xyz", "fastapi"])
    missing = next(o for o in out if o["name"].startswith("definitely"))
    assert missing["license"] == "NOT_INSTALLED" and missing["review_status"] == "REQUIRES_REVIEW"


# ---- SBOM / reporting / exceptions / history (M29.07.13-15) -----------------------
@pytest.mark.dependency_audit
def test_cyclonedx_sbom_structure(report):
    sbom = report["sbom"]
    assert sbom["bomFormat"] == "CycloneDX" and sbom["specVersion"] == "1.5"
    refs = [c["bom-ref"] for c in sbom["components"]]
    assert len(refs) == len(set(refs)) and any(r.startswith("pkg:pypi/fastapi@") for r in refs)
    assert any(r.startswith("pkg:npm/react@") for r in refs)


@pytest.mark.code_audit
def test_reviewed_exception_registry_validation_and_suppression(tmp_path: Path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"exceptions": [{"fingerprint": "x"}]}), encoding="utf-8")
    with pytest.raises(ValueError):
        audit.load_reviewed_exceptions(bad)
    good = {"abc": {"justification": "dynamic plugin"}}
    out = audit.apply_exceptions([{"fingerprint": "abc", "classification": audit.CONFIRMED_UNUSED, "location": "x"}], good)
    assert out[0]["suppressed"] and audit.safe_removal_candidates(out) == []
    assert audit.load_reviewed_exceptions(ROOT / "backend/tests/audit_artifacts/reviewed_exceptions_v1.json") == {}


@pytest.mark.code_audit
def test_historical_snapshot_diff_flags_new_high_findings():
    prev = {"findings": [{"fingerprint": "a", "severity": "LOW"}]}
    curr = {"findings": [{"fingerprint": "b", "severity": "HIGH"}]}
    diff = audit.compare_audit_snapshots(prev, curr)
    assert [f["fingerprint"] for f in diff["new"]] == ["b"] and diff["resolved"][0]["fingerprint"] == "a"
    assert len(diff["new_high_severity"]) == 1


@pytest.mark.code_audit
def test_committed_baseline_has_no_new_high_severity_regressions(report):
    baseline = json.loads((ROOT / "docs/audits/m29_07_audit_baseline.json").read_text(encoding="utf-8"))
    assert audit.compare_audit_snapshots(baseline, report)["new_high_severity"] == []


@pytest.mark.code_audit
def test_zero_confirmed_unused_imports_and_unused_python_locals(report):
    confirmed = [f for f in report["findings"] if f["classification"] == audit.CONFIRMED_UNUSED and not f.get("suppressed")]
    unused_vars = [f for f in report["findings"] if f["category"] == "unused_variable" and not f.get("suppressed")]
    assert confirmed == [], confirmed[:10]
    assert unused_vars == [], unused_vars[:10]

