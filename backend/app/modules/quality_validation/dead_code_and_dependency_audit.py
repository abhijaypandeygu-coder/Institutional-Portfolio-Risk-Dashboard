"""M29.07 — Dead-Code & Dependency Auditing engine.

Owned by M29 (Testing & Quality Engineering). Pure static analysis plus read-only
inspection of installed package metadata. It NEVER deletes code, uninstalls
packages or prints secret values. All findings are advisory and carry an explicit
confidence classification; removal requires human review (M29.07.14).

Sub-features:
  .01 inventory  .02 unused imports  .03 unused symbols  .04 unused functions/modules
  .05 unreachable code  .06 duplicates  .07 config/flags  .08 dependency inventory
  .09 unused deps  .10 version/conflict  .11 vulnerabilities  .12 license/supply chain
  .13 upgrade validation  .14 safe removal policy  .15 reporting  .16 CI enforcement
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parents[4]
AUDIT_SCHEMA_VERSION = "m29.07/v1"

# Confidence classifications required by the specification.
CONFIRMED_UNUSED = "Confirmed unused"
PROBABLY_UNUSED = "Probably unused"
DYNAMIC = "Potentially dynamically used"
FRAMEWORK = "Framework-managed"
PUBLIC_UNUSED = "Public but apparently unused"
UNKNOWN = "Unknown — manual verification required"
INTENTIONAL_VALIDATION = "Intentional independent validation"

PY_ROOTS = {
    "backend/app": "PRODUCTION",
    "backend/tests": "TEST",
    "backend/alembic": "MIGRATION",
    "deployment": "BUILD_AND_DEPLOYMENT",
}
TS_ROOTS = {"frontend/src": "PRODUCTION", "frontend/tests": "TEST", "frontend/e2e": "E2E_AUTOMATION"}
EXCLUDED_DIRS = {"__pycache__", "node_modules", ".venv", "dist", "build", ".pytest_cache"}

# Files whose imports exist purely for side effects (ORM registration / router mounting).
SIDE_EFFECT_FILES = {"backend/app/core/database.py", "backend/app/main.py", "backend/alembic/env.py"}
# Independent re-implementations that exist deliberately (M21/M29 independent validation).
INDEPENDENT_VALIDATION_MARKERS = (
    "testing_infrastructure/reference",
    "quality_validation/verification_and_shadow",
    "backend/tests/",
)
# Decorators that register a function with a framework (never dead even if unreferenced).
FRAMEWORK_DECORATOR_HINTS = (
    "router.", "app.", "validator", "field_validator", "model_validator", "computed_field",
    "fixture", "pytest", "listens_for", "event", "on_event", "property", "cached_property",
    "hybrid_property", "abstractmethod", "staticmethod", "classmethod", "overload",
)

# Distributions with no direct ``import`` that are required at runtime (drivers, servers, plugins).
RUNTIME_ONLY_DISTRIBUTIONS = {
    "uvicorn": "ASGI server launched via `python -m uvicorn` (Dockerfile CMD)",
    "asyncpg": "SQLAlchemy async PostgreSQL driver selected by DATABASE_URL",
    "aiosqlite": "SQLAlchemy async SQLite driver used for local/test databases",
    "psycopg2-binary": "Sync PostgreSQL driver used by backend/alembic/env.py",
    "greenlet": "Required by SQLAlchemy asyncio bridge",
    "python-multipart": "Required by FastAPI for form/upload parsing",
    "pytest-asyncio": "Pytest plugin (asyncio_mode=auto)",
    "pytest-cov": "Pytest plugin (--cov)",
    "starlette": "FastAPI transitive pinned for compatibility",
    "protobuf": "Upstox market-data feed decoding / transitive pin",
}
TEST_ONLY_DISTRIBUTIONS = {"pytest", "pytest-asyncio", "pytest-cov", "hypothesis"}
DIST_TO_IMPORT = {
    "PyYAML": "yaml", "python-dotenv": "dotenv", "python-dateutil": "dateutil",
    "pydantic-settings": "pydantic_settings", "SQLAlchemy": "sqlalchemy",
    "psycopg2-binary": "psycopg2", "python-multipart": "multipart",
    "upstox-python-sdk": "upstox_client", "pytest-asyncio": "pytest_asyncio",
    "pytest-cov": "pytest_cov",
}
# Import namespaces provided by a declared distribution under a different name.
NAMESPACE_PROVIDERS = {"google": "protobuf"}
COPYLEFT_PATTERN = re.compile(r"\b(A?GPL|LGPL|SSPL|EUPL|MPL)\b", re.I)
SECRET_KEY_PATTERN = re.compile(r"(SECRET|PASSWORD|TOKEN|API_KEY|PRIVATE|CREDENTIAL)", re.I)


@dataclass
class Finding:
    category: str
    subfeature: str
    location: str
    symbol: str
    classification: str
    detail: str
    severity: str = "INFO"

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(f"{self.category}|{self.location}|{self.symbol}".encode()).hexdigest()[:16]

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["fingerprint"] = self.fingerprint
        return d


@dataclass
class FileRecord:
    path: str
    language: str
    component: str
    lines: int
    classes: int = 0
    functions: int = 0
    imports: int = 0
    is_entrypoint: bool = False
    side_effect_registration: bool = False


@dataclass
class Requirement:
    name: str
    specifier: str
    manifest: str
    pinned: bool
    extras: str = ""
    source_risk: str | None = None


# --------------------------------------------------------------------------- helpers
def _rel(p: Path, root: Path) -> str:
    return p.relative_to(root).as_posix()


def _iter_files(root: Path, base: str, suffixes: tuple[str, ...]) -> Iterable[Path]:
    start = root / base
    if not start.exists():
        return []
    return (
        p for p in start.rglob("*")
        if p.is_file() and p.suffix in suffixes and not (EXCLUDED_DIRS & set(p.parts))
    )


def _parse(path: Path) -> ast.Module | None:
    try:
        return ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except SyntaxError:
        return None


# --------------------------------------------------------------------------- M29.07.01
def build_inventory(root: Path = REPO_ROOT) -> list[FileRecord]:
    records: list[FileRecord] = []
    for base, component in PY_ROOTS.items():
        for p in _iter_files(root, base, (".py",)):
            rel = _rel(p, root)
            text = p.read_text(encoding="utf-8", errors="replace")
            tree = _parse(p)
            rec = FileRecord(rel, "python", component, text.count("\n") + 1)
            if tree is not None:
                for node in ast.walk(tree):
                    if isinstance(node, ast.ClassDef):
                        rec.classes += 1
                    elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        rec.functions += 1
                    elif isinstance(node, (ast.Import, ast.ImportFrom)):
                        rec.imports += 1
            rec.is_entrypoint = rel in {"backend/app/main.py", "backend/alembic/env.py"} or "__main__" in text
            rec.side_effect_registration = rel in SIDE_EFFECT_FILES
            records.append(rec)
    for base, component in TS_ROOTS.items():
        for p in _iter_files(root, base, (".ts", ".tsx")):
            text = p.read_text(encoding="utf-8", errors="replace")
            records.append(FileRecord(
                _rel(p, root), "typescript", component, text.count("\n") + 1,
                imports=len(re.findall(r"^\s*import\s", text, re.M)),
                functions=len(re.findall(r"\bfunction\s+\w+|=>\s*[{(]", text)),
                is_entrypoint=p.name in {"main.tsx", "App.tsx"},
            ))
    return sorted(records, key=lambda r: r.path)


# --------------------------------------------------------------------------- M29.07.02-05
class _NameCollector(ast.NodeVisitor):
    def __init__(self) -> None:
        self.loaded: set[str] = set()

    def visit_Name(self, node: ast.Name) -> None:
        self.loaded.add(node.id)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        root = node
        while isinstance(root, ast.Attribute):
            root = root.value
        if isinstance(root, ast.Name):
            self.loaded.add(root.id)
        self.generic_visit(node)


def _string_names(tree: ast.Module) -> set[str]:
    """Names referenced inside string annotations / ``__all__`` lists."""
    out: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and len(node.value) < 200:
            out.update(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", node.value))
    return out


def analyze_python_source(
    source: str,
    rel_path: str,
    reexported_symbols: set[str] | None = None,
) -> list[Finding]:
    """Analyse one module: unused imports, unused private helpers, unreachable code."""
    findings: list[Finding] = []
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return [Finding("syntax_error", "M29.07.01", rel_path, "", UNKNOWN, str(exc), "HIGH")]
    lines = source.splitlines()
    collector = _NameCollector()
    collector.visit(tree)
    used = collector.loaded | _string_names(tree)
    is_init = rel_path.endswith("__init__.py")
    side_effect = rel_path in SIDE_EFFECT_FILES
    reexported = reexported_symbols or set()
    parents: dict[ast.AST, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parents[child] = parent

    def _inside_try(node: ast.AST) -> bool:
        cur = parents.get(node)
        while cur is not None:
            if isinstance(cur, ast.Try):
                return True
            cur = parents.get(cur)
        return False

    # .02 unused imports
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        if isinstance(node, ast.ImportFrom) and node.module == "__future__":
            continue
        line = lines[node.lineno - 1] if node.lineno - 1 < len(lines) else ""
        in_try = _inside_try(node)
        for alias in node.names:
            if alias.name == "*":
                continue
            bound = (alias.asname or alias.name).split(".")[0]
            if bound in used:
                continue
            if "noqa" in line or side_effect:
                cls, why = FRAMEWORK, "Import retained for side-effect registration (noqa / registration file)"
            elif is_init or alias.asname == alias.name or bound in reexported:
                cls, why = PUBLIC_UNUSED, "Re-export from package __init__ or imported by dependent module"
            elif in_try:
                cls, why = DYNAMIC, "Optional dependency availability probe inside try block"
            elif "/tests/" in f"/{rel_path}" and bound in {"pytest"}:
                cls, why = FRAMEWORK, "pytest import used implicitly by fixtures/markers"
            else:
                cls, why = CONFIRMED_UNUSED, "Bound name never referenced in module"
            findings.append(Finding("unused_import", "M29.07.02", f"{rel_path}:{node.lineno}", bound, cls, why,
                                    "LOW" if cls == CONFIRMED_UNUSED else "INFO"))

    # .03/.04 unused module-private functions/classes
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name.startswith("_") \
                and not node.name.startswith("__") and node.name not in used:
            decos = [ast.unparse(d) for d in getattr(node, "decorator_list", [])]
            if any(h in d for d in decos for h in FRAMEWORK_DECORATOR_HINTS):
                cls = FRAMEWORK
            elif node.name in reexported:
                cls = PUBLIC_UNUSED
            elif side_effect or "getattr(" in source:
                cls = DYNAMIC
            else:
                cls = PROBABLY_UNUSED
            findings.append(Finding("unused_private_symbol", "M29.07.04", f"{rel_path}:{node.lineno}", node.name, cls,
                                    "Module-private symbol with no in-module reference", "LOW"))

    # .03 unused local variables (assigned once, never read) inside functions
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        stores: dict[str, int] = {}
        loads: set[str] = set()
        for n in ast.walk(fn):
            if isinstance(n, ast.Name):
                if isinstance(n.ctx, ast.Store):
                    stores.setdefault(n.id, n.lineno)
                else:
                    loads.add(n.id)
        if any(isinstance(n, (ast.Global, ast.Nonlocal)) for n in ast.walk(fn)) or "locals()" in ast.unparse(fn):
            continue
        for name, lineno in stores.items():
            if name not in loads and not name.startswith("_"):
                findings.append(Finding("unused_variable", "M29.07.03", f"{rel_path}:{lineno}", name, PROBABLY_UNUSED,
                                        f"Local assigned in {fn.name}() but never read", "LOW"))

    # .05 unreachable statements after terminal statements
    for node in ast.walk(tree):
        for attr in ("body", "orelse", "finalbody"):
            block = getattr(node, attr, None)
            if not isinstance(block, list):
                continue
            for i, stmt in enumerate(block[:-1]):
                if isinstance(stmt, (ast.Return, ast.Raise, ast.Continue, ast.Break)):
                    nxt = block[i + 1]
                    gen_marker = isinstance(nxt, ast.Expr) and isinstance(nxt.value, (ast.Yield, ast.YieldFrom))
                    findings.append(Finding("unreachable_code", "M29.07.05", f"{rel_path}:{nxt.lineno}",
                                            type(stmt).__name__.lower(),
                                            FRAMEWORK if gen_marker else CONFIRMED_UNUSED,
                                            "Unreachable yield kept to make function an (async) generator" if gen_marker
                                            else f"Statement follows unconditional {type(stmt).__name__.lower()}",
                                            "INFO" if gen_marker else "MEDIUM"))
                    break
    return findings


def _module_name(rel_path: str) -> str:
    mod = rel_path[:-3].replace("/", ".")
    return mod[:-9] if mod.endswith(".__init__") else mod


def scan_python(root: Path = REPO_ROOT) -> list[Finding]:
    files = [(p, _rel(p, root), p.read_text(encoding="utf-8", errors="replace"))
             for base in PY_ROOTS for p in _iter_files(root, base, (".py",))]
    reexports: dict[str, set[str]] = {}
    for _, _, text in files:
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                bucket = reexports.setdefault(node.module, set())
                for alias in node.names:
                    bucket.add(alias.name)
    findings: list[Finding] = []
    for _, rel, text in files:
        findings.extend(analyze_python_source(text, rel, reexports.get(_module_name(rel))))
    return findings


def scan_typescript_imports(root: Path = REPO_ROOT) -> list[Finding]:
    """Lightweight named-import usage check (tsc --noUnusedLocals is the authoritative check in CI)."""
    findings: list[Finding] = []
    pat = re.compile(r"^\s*import\s+(?:type\s+)?\{([^}]*)\}\s+from\s+['\"][^'\"]+['\"]", re.M)
    for base in TS_ROOTS:
        for p in _iter_files(root, base, (".ts", ".tsx")):
            text = p.read_text(encoding="utf-8", errors="replace")
            for m in pat.finditer(text):
                body = text[m.end():]
                for raw in m.group(1).split(","):
                    name = raw.strip().replace("type ", "").split(" as ")[-1].strip()
                    if name and not re.search(rf"\b{re.escape(name)}\b", body):
                        line = text[: m.start()].count("\n") + 1
                        findings.append(Finding("unused_import", "M29.07.02", f"{_rel(p, root)}:{line}", name,
                                                PROBABLY_UNUSED, "Named TS import not referenced after import", "LOW"))
    return findings


# --------------------------------------------------------------------------- M29.07.06
def _normalized_body_hash(fn: ast.AST) -> str | None:
    body = getattr(fn, "body", [])
    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant):
        body = body[1:]
    if sum(1 for _ in ast.walk(ast.Module(body=body, type_ignores=[]))) < 40:
        return None  # trivial bodies are not meaningful duplicates
    return hashlib.sha256(ast.dump(ast.Module(body=body, type_ignores=[]), annotate_fields=False).encode()).hexdigest()


def detect_duplicates(root: Path = REPO_ROOT, bases: Iterable[str] = ("backend/app",)) -> list[Finding]:
    groups: dict[str, list[str]] = {}
    for base in bases:
        for p in _iter_files(root, base, (".py",)):
            tree = _parse(p)
            if tree is None:
                continue
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    h = _normalized_body_hash(node)
                    if h:
                        groups.setdefault(h, []).append(f"{_rel(p, root)}:{node.lineno}:{node.name}")
    findings: list[Finding] = []
    for h, locs in groups.items():
        if len(locs) < 2:
            continue
        intentional = any(m in loc for loc in locs for m in INDEPENDENT_VALIDATION_MARKERS)
        findings.append(Finding(
            "duplicate_implementation", "M29.07.06", locs[0], f"{len(locs)} copies",
            INTENTIONAL_VALIDATION if intentional else UNKNOWN,
            "Identical normalized function bodies: " + "; ".join(locs[:6]),
            "INFO" if intentional else "LOW"))
    return findings


# --------------------------------------------------------------------------- M29.07.07
def audit_configuration(root: Path = REPO_ROOT) -> dict[str, Any]:
    cfg = root / "backend/app/core/config.py"
    tree = _parse(cfg) if cfg.exists() else None
    fields: list[str] = []
    if tree:
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and node.name == "Settings":
                fields = [s.target.id for s in node.body if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name)]
    env_keys: list[str] = []
    env_file = root / ".env.example"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                env_keys.append(line.split("=", 1)[0].strip())
    corpus = "\n".join(
        p.read_text(encoding="utf-8", errors="replace")
        for p in _iter_files(root, "backend/app", (".py",)) if _rel(p, root) != "backend/app/core/config.py"
    )
    findings: list[Finding] = []
    for f in fields:
        referenced = re.search(rf"\b{re.escape(f)}\b", corpus) is not None
        if not referenced:
            findings.append(Finding("stale_config", "M29.07.07", "backend/app/core/config.py", f, UNKNOWN,
                                    "Settings field not referenced outside config.py (may be consumed by env/deploy)"))
    sec_src = root / "backend/app/core/security.py"
    dynamic_prefix = "SECRET_REF_" if sec_src.exists() and 'f"SECRET_REF_' in sec_src.read_text(encoding="utf-8") else None
    for k in env_keys:
        if k not in fields:
            if dynamic_prefix and k.startswith(dynamic_prefix):
                findings.append(Finding("orphan_env_key", "M29.07.07", ".env.example", k, DYNAMIC,
                                        "Resolved dynamically by SecretReference (backend/app/core/security.py)"))
            else:
                findings.append(Finding("orphan_env_key", "M29.07.07", ".env.example", k, PROBABLY_UNUSED,
                                        ".env.example key with no matching Settings field", "LOW"))
    flags = [f for f in fields if f.endswith(("_ENABLED", "_ALLOW_30_LEVEL")) or f.startswith(("ENABLE_", "FEATURE_"))]
    return {
        "settings_fields": len(fields),
        "env_example_keys": len(env_keys),
        "secret_like_fields": sorted(f for f in fields if SECRET_KEY_PATTERN.search(f)),  # names only, never values
        "feature_flags": sorted(flags),
        "findings": [x.to_dict() for x in findings],
    }


# --------------------------------------------------------------------------- M29.07.08-10
_REQ_LINE = re.compile(r"^\s*([A-Za-z0-9_.\-]+)(\[[^\]]+\])?\s*(.*)$")


def parse_requirements(path: Path, root: Path = REPO_ROOT) -> list[Requirement]:
    out: list[Requirement] = []
    if not path.exists():
        return out
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("-"):
            continue
        risk = None
        if "git+" in line or "://" in line:
            risk = "DIRECT_URL_OR_VCS_REFERENCE"
        m = _REQ_LINE.match(line)
        if not m:
            continue
        spec = m.group(3).split(";")[0].strip()
        pinned = spec.startswith("==")
        if not spec:
            risk = risk or "UNCONSTRAINED_VERSION"
        out.append(Requirement(m.group(1), spec, _rel(path, root), pinned, m.group(2) or "", risk))
    return out


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _installed_version(name: str) -> str | None:
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def _satisfies(version: str, spec: str) -> bool | None:
    try:
        from packaging.specifiers import SpecifierSet
        return version in SpecifierSet(spec) if spec else True
    except Exception:  # packaging unavailable or invalid spec
        return None


def _imports_in_repo(root: Path) -> dict[str, set[str]]:
    """Top-level import names grouped by component (production vs test)."""
    out: dict[str, set[str]] = {"PRODUCTION": set(), "TEST": set()}
    for base, comp in PY_ROOTS.items():
        bucket = out["TEST" if comp == "TEST" else "PRODUCTION"]
        for p in _iter_files(root, base, (".py",)):
            tree = _parse(p)
            if tree is None:
                continue
            for n in ast.walk(tree):
                if isinstance(n, ast.Import):
                    bucket.update(a.name.split(".")[0] for a in n.names)
                elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                    bucket.add(n.module.split(".")[0])
    return out


def audit_python_dependencies(root: Path = REPO_ROOT) -> dict[str, Any]:
    runtime = parse_requirements(root / "requirements.txt", root)
    docker = parse_requirements(root / "deployment/docker/requirements.docker.txt", root)
    optional = parse_requirements(root / "backend/requirements-upstox.txt", root)
    imports = _imports_in_repo(root)
    findings: list[Finding] = []
    inventory: list[dict[str, Any]] = []
    docker_map = {_norm(r.name): r for r in docker}
    runtime_map = {_norm(r.name): r for r in runtime}

    for req in runtime + optional:
        key = _norm(req.name)
        import_name = DIST_TO_IMPORT.get(req.name, req.name.replace("-", "_").lower())
        used_prod = import_name in imports["PRODUCTION"]
        used_test = import_name in imports["TEST"]
        scope = "OPTIONAL" if req in optional else ("TEST" if req.name in TEST_ONLY_DISTRIBUTIONS else "RUNTIME")
        installed = _installed_version(req.name)
        inventory.append({
            "name": req.name, "manifest": req.manifest, "specifier": req.specifier, "scope": scope,
            "installed_version": installed, "used_in_production_code": used_prod, "used_in_tests": used_test,
            "docker_pin": docker_map[key].specifier if key in docker_map else None,
        })
        # .09 unused dependency detection
        if not used_prod and not used_test:
            if req.name in RUNTIME_ONLY_DISTRIBUTIONS:
                cls, why = FRAMEWORK, RUNTIME_ONLY_DISTRIBUTIONS[req.name]
            else:
                cls, why = PROBABLY_UNUSED, "No import found in backend/, tests or migrations"
            findings.append(Finding("unused_dependency", "M29.07.09", req.manifest, req.name, cls, why,
                                    "LOW" if cls == PROBABLY_UNUSED else "INFO"))
        # .10 manifest drift: runtime requirement missing from Docker pin set
        if scope == "RUNTIME" and key not in docker_map:
            findings.append(Finding("manifest_drift", "M29.07.10", "deployment/docker/requirements.docker.txt",
                                    req.name, UNKNOWN, "Runtime requirement absent from Docker-pinned set", "HIGH"))
        if scope == "RUNTIME" and key in docker_map and req.extras and not docker_map[key].extras:
            findings.append(Finding("extras_drift", "M29.07.10", "deployment/docker/requirements.docker.txt", req.name,
                                    UNKNOWN, f"requirements.txt requests extras {req.extras} but Docker pin does not",
                                    "LOW"))
        # .10 docker pin must satisfy the declared range
        if key in docker_map and docker_map[key].specifier.startswith("=="):
            ok = _satisfies(docker_map[key].specifier[2:], req.specifier)
            if ok is False:
                findings.append(Finding("version_conflict", "M29.07.10", "deployment/docker/requirements.docker.txt",
                                        req.name, UNKNOWN,
                                        f"Docker pin {docker_map[key].specifier} violates range {req.specifier}", "HIGH"))
        if req.source_risk:
            findings.append(Finding("supply_chain", "M29.07.12", req.manifest, req.name, UNKNOWN, req.source_risk, "MEDIUM"))

    for req in docker:
        if not req.pinned:
            findings.append(Finding("supply_chain", "M29.07.12", req.manifest, req.name, UNKNOWN,
                                    "Production Docker dependency not exactly pinned", "MEDIUM"))
        if req.name in TEST_ONLY_DISTRIBUTIONS:
            findings.append(Finding("scope_leak", "M29.07.08", req.manifest, req.name, UNKNOWN,
                                    "Test-only package present in production image", "MEDIUM"))
        if _norm(req.name) not in runtime_map:
            findings.append(Finding("manifest_drift", "M29.07.10", req.manifest, req.name, UNKNOWN,
                                    "Docker pin with no matching requirements.txt entry", "LOW"))

    # Imports of third-party modules not declared in any manifest (undeclared dependency).
    declared = {DIST_TO_IMPORT.get(r.name, r.name.replace("-", "_").lower()) for r in runtime + optional}
    declared |= {ns for ns, dist in NAMESPACE_PROVIDERS.items() if _norm(dist) in runtime_map}
    stdlib = set(getattr(sys, "stdlib_module_names", ()))
    for name in sorted(imports["PRODUCTION"] - declared - stdlib - {"backend", "alembic", "packaging"}):
        if name.startswith("_"):
            continue
        findings.append(Finding("undeclared_dependency", "M29.07.08", "requirements.txt", name, UNKNOWN,
                                "Imported by production code but not declared in requirements.txt", "MEDIUM"))
    return {
        "manifests": sorted({r.manifest for r in runtime + docker + optional}),
        "direct_runtime": sum(1 for r in runtime if r.name not in TEST_ONLY_DISTRIBUTIONS),
        "direct_test": sum(1 for r in runtime if r.name in TEST_ONLY_DISTRIBUTIONS),
        "docker_pinned": len(docker), "optional": len(optional),
        "inventory": inventory, "findings": [f.to_dict() for f in findings],
    }


def audit_frontend_dependencies(root: Path = REPO_ROOT) -> dict[str, Any]:
    pkg_path, lock_path = root / "frontend/package.json", root / "frontend/package-lock.json"
    if not pkg_path.exists():
        return {"available": False}
    pkg = json.loads(pkg_path.read_text(encoding="utf-8"))
    lock = json.loads(lock_path.read_text(encoding="utf-8")) if lock_path.exists() else {}
    packages = lock.get("packages", {})
    corpus = "\n".join(p.read_text(encoding="utf-8", errors="replace")
                       for b in TS_ROOTS for p in _iter_files(root, b, (".ts", ".tsx")))
    for extra in ("frontend/vite.config.ts", "frontend/playwright.config.ts", "frontend/src/index.css"):
        if (root / extra).exists():
            corpus += (root / extra).read_text(encoding="utf-8", errors="replace")
    findings: list[Finding] = []
    inventory: list[dict[str, Any]] = []
    tooling = {"typescript", "vite", "@types/react", "@types/react-dom"}
    for scope in ("dependencies", "devDependencies"):
        for name, spec in pkg.get(scope, {}).items():
            entry = packages.get(f"node_modules/{name}", {})
            used = name in tooling or re.search(rf"['\"@]{re.escape(name)}['\"/]", corpus) is not None
            inventory.append({"name": name, "scope": scope, "specifier": spec, "locked_version": entry.get("version"),
                              "license": entry.get("license") or "LICENSE_METADATA_MISSING", "referenced": used})
            if not used:
                findings.append(Finding("unused_dependency", "M29.07.09", "frontend/package.json", name,
                                        PROBABLY_UNUSED, "No import/config reference found", "LOW"))
            if not entry:
                findings.append(Finding("lockfile_drift", "M29.07.10", "frontend/package-lock.json", name, UNKNOWN,
                                        "Declared dependency missing from lockfile", "HIGH"))
            elif not str(entry.get("resolved", "https://registry.npmjs.org")).startswith("https://registry.npmjs.org"):
                findings.append(Finding("supply_chain", "M29.07.12", "frontend/package-lock.json", name, UNKNOWN,
                                        "Resolved from non-default registry", "MEDIUM"))
    transitive = sum(1 for k in packages if k.startswith("node_modules/"))
    return {"available": True, "direct": len(inventory), "lockfile_packages": transitive,
            "inventory": inventory, "findings": [f.to_dict() for f in findings]}


# --------------------------------------------------------------------------- M29.07.11-12
def run_pip_check() -> dict[str, Any]:
    proc = subprocess.run([sys.executable, "-m", "pip", "check"], capture_output=True, text=True, timeout=120)
    issues = [l for l in proc.stdout.splitlines() if l.strip() and "No broken requirements" not in l]
    return {"tool": "pip check", "exit_code": proc.returncode, "issues": issues,
            "scope_note": "Reports the whole interpreter environment, which may include packages unrelated to this project."}


def run_vulnerability_audit(root: Path = REPO_ROOT, timeout: int = 120) -> dict[str, Any]:
    """Run available scanners. Missing tools/offline runs are reported, never treated as 'clean'."""
    result: dict[str, Any] = {"python": None, "npm": None}
    try:
        import importlib.util
        if importlib.util.find_spec("pip_audit"):
            p = subprocess.run([sys.executable, "-m", "pip_audit", "-r", str(root / "deployment/docker/requirements.docker.txt"),
                                "-f", "json"], capture_output=True, text=True, timeout=timeout)
            result["python"] = {"tool": "pip-audit", "exit_code": p.returncode, "raw": p.stdout[:20000]}
        else:
            result["python"] = {"tool": "pip-audit", "status": "NOT_EXECUTED", "reason": "pip-audit not installed"}
    except Exception as exc:  # noqa: BLE001
        result["python"] = {"tool": "pip-audit", "status": "ERROR", "reason": str(exc)}
    try:
        npm = "npm.cmd" if sys.platform == "win32" else "npm"
        p = subprocess.run([npm, "audit", "--json", "--package-lock-only"], cwd=root / "frontend",
                           capture_output=True, text=True, timeout=timeout)
        data = json.loads(p.stdout or "{}")
        meta = data.get("metadata", {}).get("vulnerabilities", {})
        result["npm"] = {"tool": "npm audit", "status": "EXECUTED" if meta else "NO_METADATA", "counts": meta,
                         "advisories": sorted(data.get("vulnerabilities", {}).keys())}
    except Exception as exc:  # noqa: BLE001
        result["npm"] = {"tool": "npm audit", "status": "NOT_EXECUTED", "reason": str(exc)}
    return result


def license_inventory(names: Iterable[str]) -> list[dict[str, Any]]:
    out = []
    for n in sorted(set(names)):
        try:
            md = metadata.metadata(n)
            lic = md.get("License-Expression") or md.get("License") or ""
            classifiers = [c.split("::")[-1].strip() for c in md.get_all("Classifier") or [] if c.startswith("License")]
            lic = (lic if lic and len(lic) < 80 else "") or "; ".join(classifiers) or "LICENSE_METADATA_MISSING"
            status = "REQUIRES_REVIEW" if COPYLEFT_PATTERN.search(lic) or lic == "LICENSE_METADATA_MISSING" else "RECORDED"
            out.append({"name": n, "version": md.get("Version"), "license": lic, "review_status": status})
        except metadata.PackageNotFoundError:
            out.append({"name": n, "version": None, "license": "NOT_INSTALLED", "review_status": "REQUIRES_REVIEW"})
    return out


# --------------------------------------------------------------------------- SBOM (CycloneDX 1.5)
def generate_cyclonedx_sbom(py_inv: list[dict[str, Any]], fe_inv: list[dict[str, Any]],
                            licenses: list[dict[str, Any]], docker_pins: list[Requirement]) -> dict[str, Any]:
    lic_map = {l["name"]: l for l in licenses}
    components = []
    for r in docker_pins:
        ver = r.specifier[2:] if r.pinned else (_installed_version(r.name) or "unknown")
        comp = {"type": "library", "bom-ref": f"pkg:pypi/{_norm(r.name)}@{ver}", "name": r.name, "version": ver,
                "purl": f"pkg:pypi/{_norm(r.name)}@{ver}", "scope": "required"}
        lic = lic_map.get(r.name, {}).get("license")
        if lic and lic not in {"LICENSE_METADATA_MISSING", "NOT_INSTALLED"}:
            comp["licenses"] = [{"license": {"name": lic}}]
        components.append(comp)
    for f in fe_inv:
        ver = f.get("locked_version") or "unknown"
        comp = {"type": "library", "bom-ref": f"pkg:npm/{f['name']}@{ver}", "name": f["name"], "version": ver,
                "purl": f"pkg:npm/{f['name'].replace('@', '%40')}@{ver}",
                "scope": "required" if f["scope"] == "dependencies" else "optional"}
        if f["license"] != "LICENSE_METADATA_MISSING":
            comp["licenses"] = [{"license": {"name": f["license"]}}]
        components.append(comp)
    return {
        "bomFormat": "CycloneDX", "specVersion": "1.5", "version": 1,
        "serialNumber": "urn:uuid:" + _uuid_from(json.dumps([c["bom-ref"] for c in components])),
        "metadata": {"component": {"type": "application", "name": "institutional-portfolio-risk-dashboard",
                                   "bom-ref": "app"},
                     "tools": [{"vendor": "M29", "name": "dead_code_and_dependency_audit", "version": AUDIT_SCHEMA_VERSION}]},
        "components": sorted(components, key=lambda c: c["bom-ref"]),
    }


def _uuid_from(seed: str) -> str:
    h = hashlib.sha256(seed.encode()).hexdigest()
    return f"{h[:8]}-{h[8:12]}-5{h[13:16]}-a{h[17:20]}-{h[20:32]}"


# --------------------------------------------------------------------------- M29.07.13-15
def load_reviewed_exceptions(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    out = {}
    for e in data.get("exceptions", []):
        for key in ("fingerprint", "category", "symbol", "justification", "reviewer", "review_date"):
            if not e.get(key):
                raise ValueError(f"Reviewed exception missing required field '{key}': {e}")
        out[e["fingerprint"]] = e
    return out


def apply_exceptions(findings: list[dict[str, Any]], exceptions: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    for f in findings:
        if f["fingerprint"] in exceptions:
            f["suppressed"] = True
            f["suppression_justification"] = exceptions[f["fingerprint"]]["justification"]
    return findings


def safe_removal_candidates(findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """M29.07.14: only Confirmed-unused, non-suppressed, non-side-effect findings qualify for review."""
    return [f for f in findings if f["classification"] == CONFIRMED_UNUSED and not f.get("suppressed")
            and not any(f["location"].startswith(s) for s in SIDE_EFFECT_FILES)]


def compare_audit_snapshots(previous: dict[str, Any], current: dict[str, Any]) -> dict[str, Any]:
    prev = {f["fingerprint"]: f for f in previous.get("findings", [])}
    curr = {f["fingerprint"]: f for f in current.get("findings", [])}
    new = [curr[k] for k in curr.keys() - prev.keys()]
    return {
        "new": sorted(new, key=lambda f: f["fingerprint"]),
        "resolved": sorted((prev[k] for k in prev.keys() - curr.keys()), key=lambda f: f["fingerprint"]),
        "unchanged": len(curr.keys() & prev.keys()),
        "new_high_severity": [f for f in new if f.get("severity") == "HIGH" and not f.get("suppressed")],
    }


def run_full_audit(root: Path = REPO_ROOT, include_external_tools: bool = True,
                   exceptions_path: Path | None = None) -> dict[str, Any]:
    inventory = build_inventory(root)
    code = scan_python(root) + scan_typescript_imports(root) + detect_duplicates(root)
    config = audit_configuration(root)
    py = audit_python_dependencies(root)
    fe = audit_frontend_dependencies(root)
    docker = parse_requirements(root / "deployment/docker/requirements.docker.txt", root)
    licenses = license_inventory([i["name"] for i in py["inventory"]] + [r.name for r in docker])
    findings = [f.to_dict() for f in code] + config["findings"] + py["findings"] + fe.get("findings", [])
    exceptions = load_reviewed_exceptions(exceptions_path or root / "backend/tests/audit_artifacts/reviewed_exceptions_v1.json")
    findings = apply_exceptions(findings, exceptions)
    summary: dict[str, dict[str, int]] = {}
    for f in findings:
        summary.setdefault(f["category"], {}).setdefault(f["classification"], 0)
        summary[f["category"]][f["classification"]] += 1
    report = {
        "schema_version": AUDIT_SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "inventory_summary": {
            "files": len(inventory),
            "python_files": sum(1 for r in inventory if r.language == "python"),
            "typescript_files": sum(1 for r in inventory if r.language == "typescript"),
            "lines": sum(r.lines for r in inventory),
            "by_component": {c: sum(1 for r in inventory if r.component == c) for c in sorted({r.component for r in inventory})},
            "entrypoints": [r.path for r in inventory if r.is_entrypoint and r.language == "python"][:50],
            "side_effect_registration_files": [r.path for r in inventory if r.side_effect_registration],
        },
        "finding_summary": summary,
        "configuration": {k: v for k, v in config.items() if k != "findings"},
        "python_dependencies": {k: v for k, v in py.items() if k != "findings"},
        "frontend_dependencies": {k: v for k, v in fe.items() if k != "findings"},
        "licenses": licenses,
        "safe_removal_candidates": len(safe_removal_candidates(findings)),
        "findings": sorted(findings, key=lambda f: (f["category"], f["location"])),
    }
    if include_external_tools:
        report["pip_check"] = run_pip_check()
        report["vulnerabilities"] = run_vulnerability_audit(root)
    report["sbom"] = generate_cyclonedx_sbom(py["inventory"], fe.get("inventory", []), licenses, docker)
    return report


def main() -> None:  # pragma: no cover - CLI wrapper
    out_dir = REPO_ROOT / "docs/audits"
    out_dir.mkdir(parents=True, exist_ok=True)
    report = run_full_audit()
    sbom = report.pop("sbom")
    (out_dir / "sbom.cdx.json").write_text(json.dumps(sbom, indent=2), encoding="utf-8")
    (out_dir / "m29_07_audit_baseline.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(json.dumps({"inventory": report["inventory_summary"]["files"], "findings": len(report["findings"]),
                      "summary": report["finding_summary"]}, indent=2))


if __name__ == "__main__":  # pragma: no cover
    main()
