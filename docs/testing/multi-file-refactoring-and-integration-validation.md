# M29.08 — Multi-File Refactoring & Integration Validation

Owner: **M29 Testing & Quality Engineering**.  
Engine: `backend/app/modules/quality_validation/refactoring_validation.py`  
Integration Suite: `backend/tests/integration/test_m29_08_refactoring_and_integration.py` (extends M29.02 `backend/tests/integration/`).

## Commands

```powershell
# Run M29.08 refactoring & cross-module integration validation tests
python -m pytest backend/tests/integration/test_m29_08_refactoring_and_integration.py backend/tests/modules/market_microstructure -v
```

## Sub-feature Map (`M29.08.01`–`M29.08.13`)

| ID | Capability | Implementation |
|---|---|---|
| `.01` | Refactoring Scope Analysis | `RefactoringScope`, `ChangeCategory` |
| `.02` | Cross-File Dependency Mapping | `build_dependency_graph`, `find_symbol_consumers`, `detect_cycles` |
| `.03` | Module Boundary & Interface Analysis | `analyze_module_boundaries`, `owning_domain_module` (enforces M01–M30 ownership & zero M29 leaks) |
| `.04` | Refactoring Change Planning | `FileChangePlan`, `order_change_plan` (topological dependency ordering) |
| `.05` | Coordinated Multi-File Implementation | Verified on `REF-M15-001` (`market_microstructure/shared_time.py` + 3 calculation modules) |
| `.06` | API & Contract Compatibility Validation | `validate_openapi_compatibility` (live `app.openapi()` vs `docs/api/openapi.json`) |
| `.07`–`.10` | DB, Cross-Module, Financial & Transaction Validation | `test_m29_08_refactoring_and_integration.py` (UTC/IST/EST numerical equivalence + SQLAlchemy rollback atomicity) |
| `.11`–`.13` | Regression, Diff Review & Auditable Evidence | `assess_change_risk`, `build_evidence_report`, `write_evidence_report` |

## Reference Refactoring Executed (`REF-M15-001`)

- **Objective:** Consolidate 3 duplicated `_normalize_tz` implementations across `market_microstructure` (`liquidity_math.py`, `impact_math.py`, `depth_math.py`) into canonical `backend/app/modules/market_microstructure/shared_time.py`.
- **Ownership:** Kept strictly inside M15 (`market_microstructure`); zero business logic moved into M29.
- **Compatibility:** Retained backward-compatible `_normalize_tz` aliases in `liquidity_math.py` and `impact_math.py`; verified `0` removed OpenAPI routes/methods and identical numerical persistence outputs across naive, UTC, IST (`+05:30`), and EST (`-05:00`) timestamps.
- **Risk Classification:** `LOW` (no database migration, zero circular dependencies, zero boundary or OpenAPI regressions).
- **Limitations:** Static AST import mapping does not trace dynamic `importlib.import_module` calls; runtime integration tests remain mandatory.
