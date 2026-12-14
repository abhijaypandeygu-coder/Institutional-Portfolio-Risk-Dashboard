"""M29.09 — File-Level Formatting & Lint Fixes test suite."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.app.modules.quality_validation import formatting_and_lint as fl

ROOT = fl.REPO_ROOT


@pytest.mark.formatting_lint
def test_config_and_tooling_detection_valid():
    tooling = fl.detect_tooling_and_config(ROOT)
    assert tooling["configs"]["pyproject.toml"] is True
    assert tooling["configs"][".editorconfig"] is True
    assert tooling["configs"]["frontend/tsconfig.json"] is True

    cfg = fl.validate_formatting_config(ROOT)
    assert cfg["valid"] is True, cfg["issues"]
    assert cfg["line_length"] == 120
    assert cfg["python_indent_size"] == 4
    assert cfg["typescript_strict"] is True


@pytest.mark.formatting_lint
def test_scope_identification_and_protected_file_exclusion():
    entries = fl.identify_file_scope(
        [
            "backend/app/modules/quality_validation/formatting_and_lint.py",
            "frontend/package-lock.json",
            "docs/api/openapi.json",
            "backend/alembic/versions/0001_initial_baseline_schema.py",
        ],
        ROOT,
    )
    by_path = {e.path: e for e in entries}
    assert by_path["backend/app/modules/quality_validation/formatting_and_lint.py"].protected is False
    assert by_path["backend/app/modules/quality_validation/formatting_and_lint.py"].owning_module == "quality_validation"
    assert by_path["frontend/package-lock.json"].protected is True
    assert by_path["docs/api/openapi.json"].protected is True
    assert by_path["backend/alembic/versions/0001_initial_baseline_schema.py"].protected is True


@pytest.mark.formatting_lint
def test_safe_formatting_is_idempotent_and_skips_protected(tmp_path: Path):
    target = tmp_path / "sample.py"
    target.write_text("x = 1   \n\n\n", encoding="utf-8")

    # Dry-run check detects issues without modifying file
    dry = fl.format_file_safe("sample.py", root=tmp_path, apply=False)
    assert dry.checked is True
    assert dry.modified is False
    assert "trailing_whitespace" in dry.issues_detected

    # Apply fixes and verify idempotency on second pass
    applied = fl.format_file_safe("sample.py", root=tmp_path, apply=True)
    assert applied.modified is True
    assert applied.idempotent is True
    assert target.read_text(encoding="utf-8") == "x = 1\n"

    second = fl.format_file_safe("sample.py", root=tmp_path, apply=True)
    assert second.modified is False
    assert second.issues_detected == []

    # Protected file must never be modified even when apply=True
    lock_res = fl.format_file_safe("frontend/package-lock.json", root=ROOT, apply=True)
    assert lock_res.excluded is True
    assert lock_res.modified is False


@pytest.mark.formatting_lint
def test_python_and_typescript_lint_rule_detection(tmp_path: Path):
    py_file = tmp_path / "bad.py"
    py_file.write_text(
        "from backend.app.main import app\n"
        "import os   \n"
        "def f(items=[]):\n"
        "    d = {'a': 1, 'a': 2}\n"
        "    try:\n"
        "        return d\n"
        "    except:\n"
        "        pass\n",
        encoding="utf-8",
    )
    py_rules = {f.rule: f for f in fl.lint_python_file("bad.py", root=tmp_path)}
    assert "W291" in py_rules
    assert "B006" in py_rules and py_rules["B006"].classification == fl.MANUAL_CORRECTION
    assert "E722" in py_rules
    assert "F601" in py_rules
    assert "I001" in py_rules and py_rules["I001"].classification == fl.IMPORT_ORGANIZATION

    ts_dir = tmp_path / "frontend" / "src"
    ts_dir.mkdir(parents=True)
    (ts_dir / "comp.tsx").write_text("export const x: any = 1;  \nconsole.log(x);\n", encoding="utf-8")
    ts_rules = {f.rule: f for f in fl.lint_typescript_file("frontend/src/comp.tsx", root=tmp_path)}
    assert "TS-WS" in ts_rules
    assert "TS-ANY" in ts_rules and ts_rules["TS-ANY"].classification == fl.TYPE_SAFETY_ISSUE
    assert "TS-CONSOLE" in ts_rules


@pytest.mark.formatting_lint
def test_diff_scope_verification_and_audit_report(tmp_path: Path):
    bad_scope = fl.verify_diff_scope(["a.py"], ["a.py", "b.py"])
    assert bad_scope["scope_valid"] is False
    assert bad_scope["out_of_scope_files"] == ["b.py"]

    prot_scope = fl.verify_diff_scope(["docs/api/openapi.json"], ["docs/api/openapi.json"])
    assert prot_scope["scope_valid"] is False
    assert prot_scope["protected_files_modified"] == ["docs/api/openapi.json"]

    report = fl.run_file_level_cleanup(
        ["backend/app/modules/quality_validation/formatting_and_lint.py"],
        root=ROOT,
        apply=False,
    )
    assert report["diff_scope_verification"]["scope_valid"] is True
    assert report["lint_summary"]["after_count"] == 0
    out = fl.write_lint_audit_report(report, tmp_path / "m29_09_report.json")
    assert json.loads(out.read_text(encoding="utf-8"))["schema_version"] == fl.REPORT_SCHEMA_VERSION
