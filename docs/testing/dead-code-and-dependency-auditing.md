# M29.07 — Dead-Code & Dependency Auditing

Owner: **M29 Testing & Quality Engineering**. Engine:
`backend/app/modules/quality_validation/dead_code_and_dependency_audit.py` (pure static analysis + read-only
package metadata; it never deletes code, uninstalls packages or emits secret values).

## Commands

```powershell
# Generate report + SBOM (docs/audits/m29_07_audit_baseline.json, docs/audits/sbom.cdx.json)
python -m backend.app.modules.quality_validation.dead_code_and_dependency_audit
# Run the audit test suite
python -m pytest backend/tests/quality_audit -v -m "code_audit or dependency_audit"
```

## Sub-feature map

| ID | Capability | Implementation |
|---|---|---|
| .01 | Inventory & classification | `build_inventory` (PRODUCTION / TEST / MIGRATION / BUILD_AND_DEPLOYMENT / E2E_AUTOMATION, entrypoints, side-effect files) |
| .02–.05 | Unused imports / variables / private symbols / unreachable code | `analyze_python_source`, `scan_typescript_imports` (CI also runs `tsc --noEmit`) |
| .06 | Duplicate implementations | `detect_duplicates` (normalized AST body hash; independent-validation code marked `Intentional independent validation`) |
| .07 | Config & feature flags | `audit_configuration` (Settings fields vs `.env.example` vs code refs; names only) |
| .08–.10 | Dependency inventory, unused deps, drift/conflicts | `audit_python_dependencies`, `audit_frontend_dependencies` |
| .11 | Vulnerabilities | `run_vulnerability_audit` (`npm audit --package-lock-only`; `pip-audit` when installed, otherwise reported `NOT_EXECUTED`) |
| .12 | Licenses & supply chain | `license_inventory` (from installed metadata, never invented), VCS/URL/unpinned checks |
| .13 | Upgrade validation | Docker pins must satisfy `requirements.txt` ranges; baseline diff must show no new HIGH findings |
| .14 | Safe removal policy | `safe_removal_candidates` — only `Confirmed unused`, unsuppressed, non-side-effect findings; human review + full regression run required |
| .15 | Reporting & history | JSON report, CycloneDX 1.5 SBOM, `compare_audit_snapshots`, reviewed-exception registry `backend/tests/audit_artifacts/reviewed_exceptions_v1.json` |
| .16 | CI enforcement | `.github/workflows/ci-cd.yml` job `dependency-and-dead-code-audit` (push, PR, weekly cron) |

## Measured baseline (post-M29.07.14 cleanup)

- Inventory: **1,554 files** (1,372 Python, 182 TypeScript), ~283,400 lines.
- Unused imports: **0 `Confirmed unused`** (down from 2,140), 277 public re-exports, 171 framework-managed (`database.py` ORM registration, `main.py`), 2 optional dependency availability probes (`try:` blocks), 8 probable TS named imports in WIP unstaged file.
- Unused Python locals: **0** (down from 168). Unreachable code: 1 (intentional `yield` after `raise` in `alpha_vantage.py` — framework-managed).
- Private helpers: 2 cross-module `_normalize_tz` helpers re-exported to sibling services (`Public but apparently unused`), 1 framework-managed.
- Duplicates: 13 groups, manual review required.
- Config: 7 Settings fields with no code reference (`LOG_LEVEL`, `SECRET_KEY`, `SYNC_DATABASE_URL`, `SECRETS_PROVIDER_BACKEND`, `MARKET_DATA_SIMULATOR_ENABLED`, `MARKET_DATA_DEFAULT_PROVIDER`, `ALPACA_DATA_URL`); 4 `SECRET_REF_*` keys resolved dynamically by `SecretReference`.
- Dependencies: 4 probably unused (`python-dotenv`, `PyYAML`, `statsmodels`, `bcrypt`); 8 runtime-only drivers/plugins classified framework-managed.
- Vulnerabilities: `npm audit` 0 advisories; Python scan not executed locally (pip-audit not installed locally — this is **not** a clean result; CI runs `pip-audit`).
- Licenses needing review: `hypothesis` (MPL-2.0, test only), `psycopg2-binary` (LGPL with exceptions). No legal conclusion is made.
- SBOM: 43 components.

## Fixes & M29.07.14 Safe Cleanup Applied (verified)

- **Manifest drift (HIGH):** `deployment/docker/requirements.docker.txt` lacked `psycopg2-binary`, yet `backend/alembic/env.py` uses `postgresql+psycopg2`, so migrations would fail in the container. Pinned `psycopg2-binary==2.9.13`.
- **Extras drift:** Docker pin now `uvicorn[standard]==0.30.6` to match `requirements.txt`.
- **Unused Python imports removed:** 2,136 `Confirmed unused` imports removed across 585 Python files while preserving cross-module re-exports, `__init__.py` exports, `database.py` ORM registrations, and `try:` availability probes.
- **Unused Python local variables cleaned:** 169 unused local bindings cleaned across 98 Python files (pure dead statements deleted; unused call return bindings unwrapped so call side-effects execute identically; unused tuple-unpack elements replaced with `_`).
- **Unused TypeScript named imports removed:** 60 unused named specifiers removed across 28 TypeScript files (`tsc --noEmit` verified).
- **Test ID collision fix:** Disambiguated `REF_CORR_A_`/`REF_CORR_B_` price-reference observation IDs in `test_correlation.py` so sub-second runs alongside `test_beta.py` never collide.

## Limitations

- Static analysis cannot see `getattr`/string-based dispatch, plugin entry points or external consumers.
- `pip check` reports the whole interpreter; locally it lists unrelated packages (langchain, opencv, mediapipe). CI runs in a clean venv.
- CVE presence ≠ exploitability; license fields are vendor metadata, not legal advice.
