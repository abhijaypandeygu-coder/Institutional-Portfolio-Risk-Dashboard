"""M29.08 — Multi-File Refactoring & Integration Validation engine.

Owned by M29 (Testing & Quality Engineering). Provides deterministic AST-based
dependency mapping, module-boundary analysis, topological change planning,
OpenAPI contract compatibility verification, and auditable change-evidence
reporting for coordinated multi-file refactorings.

Sub-features:
  .01 scope analysis      .02 dependency mapping    .03 module boundary analysis
  .04 change planning     .05 coordinated impl      .06 API/contract compatibility
  .07 DB/schema checks    .08 cross-module tests    .09 financial workflow tests
  .10 error/tx checks     .11 regression/build      .12 impact/diff review
  .13 change evidence & documentation
"""
from __future__ import annotations

import ast
import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parents[4]
EVIDENCE_SCHEMA_VERSION = "m29.08/v1"
EXCLUDED_DIRS = {"__pycache__", ".venv", "node_modules", ".pytest_cache", "dist", "build"}


class ChangeCategory(str, Enum):
    CODE_RESTRUCTURING = "code_restructuring"
    FUNCTION_CONSOLIDATION = "function_consolidation"
    CLASS_RESTRUCTURING = "class_restructuring"
    MODULE_RELOCATION = "module_relocation"
    SERVICE_BOUNDARY = "service_boundary_adjustment"
    API_CONTRACT = "api_contract_change"
    DATA_MODEL = "data_model_change"
    DATABASE_SCHEMA = "database_schema_change"
    DEPENDENCY_INJECTION = "dependency_injection_change"
    CONFIGURATION = "configuration_change"
    FRONTEND_INTEGRATION = "frontend_integration_change"
    TEST_ARCHITECTURE = "test_architecture_change"


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


@dataclass
class RefactoringScope:
    """M29.08.01 — Structured scope definition for a coordinated refactoring."""
    refactoring_id: str
    title: str
    objective: str
    categories: list[str]
    current_behavior: str
    desired_behavior: str
    preserved_invariants: list[str]
    in_scope_files: list[str]
    out_of_scope: list[str]
    stable_interfaces: list[str]
    migration_required: bool = False
    rollback_strategy: str = "git revert commit; no destructive schema changes"


@dataclass
class FileChangePlan:
    """M29.08.04 — File-level change specification."""
    file_path: str
    owning_module: str
    current_responsibility: str
    proposed_change: str
    dependencies: list[str]
    compatibility_impact: str
    required_tests: list[str]
    risk: str = RiskLevel.LOW.value
    verification: str = "pytest + AST/OpenAPI contract check"


@dataclass
class BoundaryViolation:
    file_path: str
    rule: str
    detail: str
    severity: str = "HIGH"


@dataclass
class RefactoringEvidenceReport:
    """M29.08.12-13 — Auditable record of a completed multi-file refactoring."""
    schema_version: str
    generated_at: str
    scope: dict[str, Any]
    dependency_graph: dict[str, Any]
    boundary_check: dict[str, Any]
    ordered_change_plan: list[dict[str, Any]]
    openapi_compatibility: dict[str, Any]
    risk_assessment: dict[str, Any]
    test_evidence: list[dict[str, Any]] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)


# --------------------------------------------------------------------------- helpers
def _rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def _module_from_rel(rel_path: str) -> str:
    mod = rel_path[:-3].replace("/", ".")
    return mod[:-9] if mod.endswith(".__init__") else mod


def _iter_py(root: Path, bases: Iterable[str] = ("backend/app", "backend/tests")) -> Iterable[Path]:
    for base in bases:
        start = root / base
        if not start.exists():
            continue
        for p in start.rglob("*.py"):
            if not (EXCLUDED_DIRS & set(p.parts)):
                yield p


def _parse_imports(path: Path) -> set[str]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return set()
    mods: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                mods.add(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            mods.add(node.module)
    return mods


def owning_domain_module(rel_path: str) -> str:
    """Map repository file path to its Version 2.0 domain owner."""
    parts = rel_path.split("/")
    if rel_path.startswith("backend/app/modules/") and len(parts) >= 4:
        return parts[3]
    if rel_path.startswith("backend/app/core/"):
        return "core_platform"
    if rel_path.startswith("backend/tests/"):
        return "M29_testing"
    return "root"


# --------------------------------------------------------------------------- M29.08.02
def build_dependency_graph(
    root: Path = REPO_ROOT,
    target_files: Iterable[str] = (),
) -> dict[str, Any]:
    """Map upstream dependencies and downstream consumers for target files."""
    targets = sorted(set(target_files))
    target_mods = {_module_from_rel(t): t for t in targets if t.endswith(".py")}
    upstream: dict[str, list[str]] = {t: [] for t in targets}
    downstream: dict[str, list[str]] = {t: [] for t in targets}

    all_imports: dict[str, set[str]] = {}
    for p in _iter_py(root):
        rel = _rel(p, root)
        all_imports[rel] = _parse_imports(p)

    for t in targets:
        if t in all_imports:
            upstream[t] = sorted(m for m in all_imports[t] if m.startswith("backend."))

    for rel, imps in all_imports.items():
        for mod, target_rel in target_mods.items():
            if rel == target_rel:
                continue
            if mod in imps or any(imp.startswith(f"{mod}.") for imp in imps):
                downstream[target_rel].append(rel)

    for k in downstream:
        downstream[k] = sorted(set(downstream[k]))

    # Subgraph among target files for cycle detection
    internal_edges: dict[str, set[str]] = {t: set() for t in targets}
    for t in targets:
        for mod in upstream.get(t, []):
            if mod in target_mods and target_mods[mod] != t:
                internal_edges[t].add(target_mods[mod])

    return {
        "target_files": targets,
        "upstream": upstream,
        "downstream": downstream,
        "cycles": detect_cycles(internal_edges),
    }


def detect_cycles(edges: dict[str, set[str]]) -> list[list[str]]:
    """Detect directed cycles in a dependency adjacency map."""
    visited: set[str] = set()
    in_stack: set[str] = set()
    stack: list[str] = []
    cycles: list[list[str]] = []

    def dfs(node: str) -> None:
        visited.add(node)
        in_stack.add(node)
        stack.append(node)
        for nxt in sorted(edges.get(node, ())):
            if nxt not in visited:
                dfs(nxt)
            elif nxt in in_stack:
                idx = stack.index(nxt)
                cycles.append(stack[idx:] + [nxt])
        stack.pop()
        in_stack.remove(node)

    for n in sorted(edges):
        if n not in visited:
            dfs(n)
    return cycles


def find_symbol_consumers(root: Path, module_name: str, symbol: str) -> list[str]:
    """Return sorted relative paths of files importing `symbol` from `module_name`."""
    consumers: list[str] = []
    for p in _iter_py(root):
        try:
            tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == module_name:
                if any(a.name == symbol for a in node.names):
                    consumers.append(_rel(p, root))
                    break
    return sorted(set(consumers))


# --------------------------------------------------------------------------- M29.08.03
def analyze_module_boundaries(
    root: Path = REPO_ROOT,
    target_files: Iterable[str] = (),
) -> dict[str, Any]:
    """Verify architectural module boundaries and zero circular imports."""
    graph = build_dependency_graph(root, target_files)
    violations: list[BoundaryViolation] = []

    for cycle in graph["cycles"]:
        violations.append(
            BoundaryViolation(
                file_path=cycle[0],
                rule="NO_CIRCULAR_DEPENDENCIES",
                detail="Circular import chain detected: " + " -> ".join(cycle),
                severity="HIGH",
            )
        )

    for rel in graph["target_files"]:
        owner = owning_domain_module(rel)
        for imp in graph["upstream"].get(rel, []):
            # Production domain modules must never depend on test modules
            if rel.startswith("backend/app/") and imp.startswith("backend.tests."):
                violations.append(
                    BoundaryViolation(
                        file_path=rel,
                        rule="NO_TEST_DEPENDENCY_IN_PRODUCTION",
                        detail=f"Production file imports test module {imp}",
                        severity="CRITICAL",
                    )
                )
            # Non-M29 domain modules must not depend on M29 testing/validation internals
            if owner not in {"quality_validation", "M29_testing", "core_platform"} and ".quality_validation." in imp:
                violations.append(
                    BoundaryViolation(
                        file_path=rel,
                        rule="RESPECT_M29_BOUNDARY",
                        detail=f"Domain module '{owner}' imports M29 module {imp}",
                        severity="HIGH",
                    )
                )

    return {
        "owners": {rel: owning_domain_module(rel) for rel in graph["target_files"]},
        "cycles": graph["cycles"],
        "violations": [asdict(v) for v in violations],
        "passed": len(violations) == 0,
    }


# --------------------------------------------------------------------------- M29.08.04
def order_change_plan(plans: list[FileChangePlan]) -> list[FileChangePlan]:
    """Topologically order file change plans so dependencies are updated before consumers."""
    by_path = {p.file_path: p for p in plans}
    in_degree: dict[str, int] = {p.file_path: 0 for p in plans}
    dependents: dict[str, list[str]] = {p.file_path: [] for p in plans}

    for p in plans:
        for dep in p.dependencies:
            if dep in by_path and dep != p.file_path:
                in_degree[p.file_path] += 1
                dependents[dep].append(p.file_path)

    queue = sorted(k for k, d in in_degree.items() if d == 0)
    ordered: list[FileChangePlan] = []
    while queue:
        cur = queue.pop(0)
        ordered.append(by_path[cur])
        for nxt in sorted(dependents[cur]):
            in_degree[nxt] -= 1
            if in_degree[nxt] == 0:
                queue.append(nxt)
                queue.sort()

    # Append any remaining nodes (cycle fallback) deterministically
    seen = {p.file_path for p in ordered}
    for p in plans:
        if p.file_path not in seen:
            ordered.append(p)
    return ordered


# --------------------------------------------------------------------------- M29.08.06
def validate_openapi_compatibility(
    baseline_spec: dict[str, Any],
    current_spec: dict[str, Any],
) -> dict[str, Any]:
    """Verify no existing API paths or HTTP methods were accidentally removed."""
    base_paths = baseline_spec.get("paths", {})
    curr_paths = current_spec.get("paths", {})
    removed_paths = sorted(set(base_paths) - set(curr_paths))
    added_paths = sorted(set(curr_paths) - set(base_paths))
    removed_methods: list[str] = []

    http_verbs = {"get", "post", "put", "patch", "delete", "options", "head"}
    for path in sorted(set(base_paths) & set(curr_paths)):
        b_methods = {m.lower() for m in base_paths[path] if m.lower() in http_verbs}
        c_methods = {m.lower() for m in curr_paths[path] if m.lower() in http_verbs}
        for missing in sorted(b_methods - c_methods):
            removed_methods.append(f"{missing.upper()} {path}")

    return {
        "baseline_path_count": len(base_paths),
        "current_path_count": len(curr_paths),
        "added_paths": added_paths,
        "removed_paths": removed_paths,
        "removed_methods": removed_methods,
        "compatible": len(removed_paths) == 0 and len(removed_methods) == 0,
    }


# --------------------------------------------------------------------------- M29.08.12-13
def assess_change_risk(
    scope: RefactoringScope,
    boundary_check: dict[str, Any],
    openapi_compat: dict[str, Any],
) -> dict[str, Any]:
    """Classify final change-set risk based on objective engineering signals."""
    reasons: list[str] = []
    level = RiskLevel.LOW
    if not boundary_check.get("passed", False):
        level = RiskLevel.HIGH
        reasons.append("Module boundary or circular-dependency violations detected.")
    if not openapi_compat.get("compatible", True):
        level = RiskLevel.CRITICAL
        reasons.append("Breaking OpenAPI route or HTTP method removal detected.")
    if scope.migration_required and level == RiskLevel.LOW:
        level = RiskLevel.MEDIUM
        reasons.append("Database schema migration required.")
    if not reasons:
        reasons.append("Backward-compatible internal consolidation; zero boundary or API contract regressions.")
    return {"risk_level": level.value, "reasons": reasons}


def build_evidence_report(
    scope: RefactoringScope,
    plans: list[FileChangePlan],
    baseline_openapi: dict[str, Any],
    current_openapi: dict[str, Any],
    test_evidence: list[dict[str, Any]],
    limitations: list[str],
    root: Path = REPO_ROOT,
) -> RefactoringEvidenceReport:
    ordered = order_change_plan(plans)
    graph = build_dependency_graph(root, scope.in_scope_files)
    boundary = analyze_module_boundaries(root, scope.in_scope_files)
    compat = validate_openapi_compatibility(baseline_openapi, current_openapi)
    risk = assess_change_risk(scope, boundary, compat)
    return RefactoringEvidenceReport(
        schema_version=EVIDENCE_SCHEMA_VERSION,
        generated_at=datetime.now(timezone.utc).isoformat(),
        scope=asdict(scope),
        dependency_graph=graph,
        boundary_check=boundary,
        ordered_change_plan=[asdict(p) for p in ordered],
        openapi_compatibility=compat,
        risk_assessment=risk,
        test_evidence=test_evidence,
        limitations=limitations,
    )


def write_evidence_report(report: RefactoringEvidenceReport, output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(asdict(report), indent=2, default=str), encoding="utf-8")
    return output_path
