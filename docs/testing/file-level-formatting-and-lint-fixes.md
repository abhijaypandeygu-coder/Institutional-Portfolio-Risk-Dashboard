# M29.09 — File-Level Formatting & Lint Fixes

Owner: **M29 Testing & Quality Engineering**.  
Engine: `backend/app/modules/quality_validation/formatting_and_lint.py`  
Configuration: `pyproject.toml`, `.editorconfig`, `frontend/tsconfig.json`  
Test Suite: `backend/tests/quality_audit/test_m29_09_formatting_and_lint.py`

## Commands

```powershell
# Run M29.09 formatting & lint test suite
python -m pytest backend/tests/quality_audit/test_m29_09_formatting_and_lint.py -v

# Check a specific list of files without modifying them (dry-run)
python -c "import json; from backend.app.modules.quality_validation import formatting_and_lint as fl; print(json.dumps(fl.run_file_level_cleanup(['backend/app/modules/quality_validation/formatting_and_lint.py'], apply=False), indent=2))"

# Frontend TypeScript check
cd frontend && npm test
```

## Sub-feature Map (`M29.09.01`–`M29.09.13`)

| ID | Capability | Implementation |
|---|---|---|
| `.01`–`.02` | Scope, Style Detection & Config Validation | `identify_file_scope`, `detect_tooling_and_config`, `validate_formatting_config` |
| `.03` | File-Level Formatting & Idempotency | `format_file_safe` (trailing whitespace, final newline, trailing blank lines, Markdown preservation) |
| `.04`–`.07` | Lint Detection, Safe Fixes, Manual Remediation & Import Order | `lint_python_file` (`W291`, `W191`, `E501`, `B006`, `E722`, `S110`, `F601`, `I001`), `lint_typescript_file` (`TS-WS`, `TS-ANY`, `TS-CONSOLE`) |
| `.08`–`.10` | Type Checks, Regression & Diff Scope Verification | `run_type_checks` (`tsc --noEmit`), `verify_diff_scope` |
| `.11`–`.13` | CI Integration & Audit Evidence | Covered in `.github/workflows/ci-cd.yml` (`backend/tests/quality_audit`), `write_lint_audit_report` |

## Protected Files (Never Auto-Formatted)

- `backend/alembic/versions/*`
- `frontend/package-lock.json`
- `docs/api/openapi.json`
- `docs/audits/*`

## Limitations

- `ruff`, `black`, and `mypy` are not installed in the local Python environment; `formatting_and_lint.py` provides deterministic stdlib/AST formatting and lint checks locally, and `pyproject.toml` configures Ruff for environments where Ruff is installed.
- `run_file_level_cleanup` only modifies files explicitly passed in `requested_files` when `apply=True`.
