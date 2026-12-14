"""M29.09 — File-Level Formatting & Lint Fixes engine.

Owned by M29 (Testing & Quality Engineering). Inspects, formats, lints, and
safely remediates explicitly requested files without altering unrelated files,
protected artifacts, or financial/business logic.

Sub-features:
  .01 scope & tooling detection   .02 config validation       .03 file formatting
  .04 lint rule detection         .05 safe auto-fixes         .06 manual remediation guide
  .07 import organization check   .08 type/quality checks     .09 regression validation
  .10 diff & scope verification   .11 CI/CD integration       .12-.13 audit evidence
"""
from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

REPO_ROOT = Path(__file__).resolve().parents[4]
REPORT_SCHEMA_VERSION = "m29.09/v1"

# Protected paths that must NEVER be casually reformatted or auto-modified
PROTECTED_PREFIXES = (
    "backend/alembic/versions/",
    "docs/api/",
    "docs/audits/",
    "frontend/node_modules/",
    "frontend/dist/",
)
PROTECTED_EXACT = {
    "frontend/package-lock.json",
    "docs/api/openapi.json",
}

SIDE_EFFECT_FILES = {
    "backend/app/core/database.py",
    "backend/app/main.py",
    "backend/alembic/env.py",
}

# Finding classifications required by M29.09.04
FORMATTING_ISSUE = "Formatting issue"
SAFE_LINT_FIX = "Safe lint fix"
MANUAL_CORRECTION = "Manual code correction"
TYPE_SAFETY_ISSUE = "Type-safety issue"
IMPORT_ORGANIZATION = "Import organization"
FRAMEWORK_WARNING = "Framework-related warning"
FALSE_POSITIVE = "False positive"

EXT_TO_LANG = {
    ".py": "python",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".js": "javascript",
    ".jsx": "javascript",
    ".json": "json",
    ".yml": "yaml",
    ".yaml": "yaml",
    ".toml": "toml",
    ".md": "markdown",
    ".ini": "ini",
}


@dataclass
class FileScopeEntry:
    path: str
    exists: bool
    extension: str
    language: str
    owning_module: str
    role: str
    protected: bool
    protection_reason: str | None = None


@dataclass
class LintFinding:
    file_path: str
    line: int
    rule: str
    classification: str
    message: str
    auto_fixable: bool = False
    severity: str = "LOW"


@dataclass
class FormattingResult:
    file_path: str
    checked: bool
    modified: bool
    issues_detected: list[str]
    issues_fixed: list[str]
    idempotent: bool
    excluded: bool = False


# --------------------------------------------------------------------------- M29.09.01
def _rel(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def _owning_module(rel_path: str) -> str:
    parts = rel_path.split("/")
    if rel_path.startswith("backend/app/modules/") and len(parts) >= 4:
        return parts[3]
    if rel_path.startswith("backend/app/core/"):
        return "core_platform"
    if rel_path.startswith("backend/tests/"):
        return "M29_testing"
    if rel_path.startswith("frontend/"):
        return "M25_frontend"
    return "repository_config"


def _file_role(rel_path: str, protected: bool) -> str:
    if protected:
        return "PROTECTED"
    if rel_path.startswith("backend/tests/") or rel_path.startswith("frontend/e2e/"):
        return "TEST"
    if rel_path.startswith("backend/alembic/"):
        return "MIGRATION"
    if rel_path.startswith("docs/") or rel_path.endswith(".md"):
        return "DOCS"
    if rel_path.startswith(("backend/app/", "frontend/src/")):
        return "PRODUCTION"
    return "CONFIG"


def is_protected_file(rel_path: str) -> tuple[bool, str | None]:
    norm = rel_path.replace("\\", "/").lstrip("./")
    if norm in PROTECTED_EXACT:
        return True, "Generated lockfile or OpenAPI specification"
    for pref in PROTECTED_PREFIXES:
        if norm.startswith(pref):
            return True, f"Protected path prefix ({pref})"
    return False, None


def identify_file_scope(
    requested_files: Iterable[str],
    root: Path = REPO_ROOT,
) -> list[FileScopeEntry]:
    """Classify every explicitly requested file without expanding to unrelated files."""
    entries: list[FileScopeEntry] = []
    for raw in requested_files:
        norm = raw.replace("\\", "/").lstrip("./")
        p = root / norm
        ext = p.suffix.lower()
        protected, reason = is_protected_file(norm)
        entries.append(
            FileScopeEntry(
                path=norm,
                exists=p.is_file(),
                extension=ext,
                language=EXT_TO_LANG.get(ext, "other"),
                owning_module=_owning_module(norm),
                role=_file_role(norm, protected),
                protected=protected,
                protection_reason=reason,
            )
        )
    return entries


def detect_tooling_and_config(root: Path = REPO_ROOT) -> dict[str, Any]:
    """Discover existing formatting/lint configs and installed tools."""
    configs = {
        "pyproject.toml": (root / "pyproject.toml").is_file(),
        ".editorconfig": (root / ".editorconfig").is_file(),
        "pytest.ini": (root / "pytest.ini").is_file(),
        "frontend/tsconfig.json": (root / "frontend/tsconfig.json").is_file(),
        "frontend/package.json": (root / "frontend/package.json").is_file(),
        ".github/workflows/ci-cd.yml": (root / ".github/workflows/ci-cd.yml").is_file(),
    }
    tools = {
        "python": sys.version.split()[0],
        "ruff": shutil.which("ruff") is not None,
        "black": shutil.which("black") is not None,
        "mypy": shutil.which("mypy") is not None,
        "npx_tsc": shutil.which("npx") is not None or shutil.which("npx.cmd") is not None,
    }
    return {"configs": configs, "tools": tools}


# --------------------------------------------------------------------------- M29.09.02
def validate_formatting_config(root: Path = REPO_ROOT) -> dict[str, Any]:
    """Validate pyproject.toml, .editorconfig, and tsconfig.json consistency."""
    issues: list[str] = []
    line_length = 120
    py_indent = 4

    pyproject = root / "pyproject.toml"
    if not pyproject.is_file():
        issues.append("pyproject.toml is missing")
    else:
        text = pyproject.read_text(encoding="utf-8")
        m_len = re.search(r"line-length\s*=\s*(\d+)", text)
        if m_len:
            line_length = int(m_len.group(1))
        if "backend/alembic/versions" not in text:
            issues.append("pyproject.toml should exclude backend/alembic/versions")

    editorconfig = root / ".editorconfig"
    if not editorconfig.is_file():
        issues.append(".editorconfig is missing")
    else:
        ec_text = editorconfig.read_text(encoding="utf-8")
        m_ec_len = re.search(r"max_line_length\s*=\s*(\d+)", ec_text)
        if m_ec_len and int(m_ec_len.group(1)) != line_length:
            issues.append(
                f"Line-length mismatch: pyproject.toml={line_length} vs .editorconfig={m_ec_len.group(1)}"
            )
        m_indent = re.search(
            r"\[ \*\.py \].*?indent_size\s*=\s*(\d+)|\[\*\.py\].*?indent_size\s*=\s*(\d+)",
            ec_text,
            re.S,
        )
        if m_indent:
            py_indent = int(m_indent.group(1) or m_indent.group(2))

    tsconfig = root / "frontend/tsconfig.json"
    ts_strict = False
    if tsconfig.is_file():
        try:
            ts_data = json.loads(tsconfig.read_text(encoding="utf-8"))
            ts_strict = bool(ts_data.get("compilerOptions", {}).get("strict", False))
        except json.JSONDecodeError as exc:
            issues.append(f"Invalid frontend/tsconfig.json: {exc}")
    else:
        issues.append("frontend/tsconfig.json is missing")

    return {
        "valid": len(issues) == 0,
        "line_length": line_length,
        "python_indent_size": py_indent,
        "typescript_strict": ts_strict,
        "issues": issues,
    }


# --------------------------------------------------------------------------- M29.09.03
def _format_text_content(content: str, language: str) -> tuple[str, list[str]]:
    """Apply safe, deterministic, idempotent whitespace/newline normalization."""
    issues: list[str] = []
    if not content:
        return content, issues

    raw_lines = content.splitlines()
    had_trailing_ws = any(line != line.rstrip(" \t") for line in raw_lines)
    if had_trailing_ws:
        issues.append("trailing_whitespace")

    cleaned_lines = [line.rstrip(" \t") for line in raw_lines]
    # Trim excess trailing blank lines to at most one final newline
    excess_blanks = len(cleaned_lines) > 0 and cleaned_lines[-1] == ""
    while cleaned_lines and cleaned_lines[-1] == "":
        cleaned_lines.pop()
    if excess_blanks:
        issues.append("trailing_blank_lines")

    missing_final_nl = not content.endswith("\n")
    if missing_final_nl:
        issues.append("missing_final_newline")

    if language == "json":
        try:
            json.loads(content)
        except json.JSONDecodeError:
            issues.append("invalid_json_syntax")
            return content, issues

    new_content = ("\n".join(cleaned_lines) + "\n") if cleaned_lines else ""
    return new_content, issues


def format_file_safe(
    rel_path: str,
    root: Path = REPO_ROOT,
    apply: bool = False,
) -> FormattingResult:
    """Check or safely format a single requested file, verifying idempotency."""
    protected, _ = is_protected_file(rel_path)
    p = root / rel_path
    if protected or not p.is_file():
        return FormattingResult(
            file_path=rel_path,
            checked=False,
            modified=False,
            issues_detected=[],
            issues_fixed=[],
            idempotent=True,
            excluded=True,
        )

    lang = EXT_TO_LANG.get(p.suffix.lower(), "other")
    if lang == "markdown":
        # Respect .editorconfig: preserve intentional trailing spaces in Markdown
        return FormattingResult(rel_path, True, False, [], [], True, False)

    original = p.read_text(encoding="utf-8")
    formatted, issues = _format_text_content(original, lang)

    if lang == "python" and formatted != original:
        # Never write if syntax check fails
        ast.parse(formatted)

    modified = False
    fixed: list[str] = []
    if apply and formatted != original:
        p.write_text(formatted, encoding="utf-8", newline="\n")
        modified = True
        fixed = list(issues)
        # Idempotency check
        second_pass, second_issues = _format_text_content(p.read_text(encoding="utf-8"), lang)
        idempotent = second_pass == formatted and not second_issues
    else:
        second_pass, _ = _format_text_content(formatted, lang)
        idempotent = second_pass == formatted

    return FormattingResult(
        file_path=rel_path,
        checked=True,
        modified=modified,
        issues_detected=issues,
        issues_fixed=fixed,
        idempotent=idempotent,
        excluded=False,
    )


# --------------------------------------------------------------------------- M29.09.04
def lint_python_file(
    rel_path: str,
    root: Path = REPO_ROOT,
    line_length: int = 120,
) -> list[LintFinding]:
    """Detect Python lint findings with M29.09 classifications."""
    p = root / rel_path
    if not p.is_file():
        return []
    src = p.read_text(encoding="utf-8", errors="replace")
    lines = src.splitlines()
    findings: list[LintFinding] = []

    try:
        tree = ast.parse(src)
    except SyntaxError as exc:
        return [LintFinding(rel_path, exc.lineno or 1, "E999", MANUAL_CORRECTION, str(exc), False, "HIGH")]

    # Line-level checks (trailing whitespace, tabs, line length)
    for idx, line in enumerate(lines, start=1):
        if line != line.rstrip(" \t"):
            findings.append(LintFinding(rel_path, idx, "W291", FORMATTING_ISSUE, "Trailing whitespace", True, "LOW"))
        if "\t" in line and line.lstrip("\t") != line:
            findings.append(LintFinding(rel_path, idx, "W191", FORMATTING_ISSUE, "Tab indentation", False, "MEDIUM"))
        if len(line) > line_length:
            findings.append(
                LintFinding(
                    rel_path, idx, "E501", FORMATTING_ISSUE,
                    f"Line length {len(line)} exceeds {line_length}", False, "LOW",
                )
            )
    if src and not src.endswith("\n"):
        findings.append(LintFinding(rel_path, len(lines), "W292", FORMATTING_ISSUE, "No newline at end of file", True))

    # AST checks: mutable defaults, bare except, silent except:pass, duplicate dict keys
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for default in list(node.args.defaults) + [d for d in node.args.kw_defaults if d is not None]:
                if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                    findings.append(
                        LintFinding(
                            rel_path, node.lineno, "B006", MANUAL_CORRECTION,
                            f"Mutable default argument in {node.name}()", False, "MEDIUM",
                        )
                    )
        elif isinstance(node, ast.ExceptHandler):
            if node.type is None:
                findings.append(
                    LintFinding(rel_path, node.lineno, "E722", MANUAL_CORRECTION, "Bare except clause", False, "MEDIUM")
                )
            elif len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                findings.append(
                    LintFinding(
                        rel_path, node.lineno, "S110", MANUAL_CORRECTION,
                        "Silent except-pass block without comment/logging", False, "LOW",
                    )
                )
        elif isinstance(node, ast.Dict):
            seen_keys: set[str] = set()
            for k in node.keys:
                if isinstance(k, ast.Constant) and isinstance(k.value, str):
                    if k.value in seen_keys:
                        findings.append(
                            LintFinding(
                                rel_path, k.lineno, "F601", MANUAL_CORRECTION,
                                f"Duplicate dictionary key '{k.value}'", False, "MEDIUM",
                            )
                        )
                    seen_keys.add(k.value)

    # Import order check (M29.09.07): top-level stdlib/third-party should precede internal backend.*
    seen_internal = False
    for stmt in tree.body:
        if isinstance(stmt, (ast.Import, ast.ImportFrom)):
            mod = stmt.module if isinstance(stmt, ast.ImportFrom) else stmt.names[0].name
            if mod and mod.startswith("backend."):
                seen_internal = True
            elif seen_internal and mod and mod != "__future__":
                findings.append(
                    LintFinding(
                        rel_path, stmt.lineno, "I001", IMPORT_ORGANIZATION,
                        f"Non-internal import '{mod}' appears after internal backend import", False, "LOW",
                    )
                )

    return findings


def lint_typescript_file(rel_path: str, root: Path = REPO_ROOT) -> list[LintFinding]:
    """Detect formatting, type-safety (`any`), and debug `console.log` issues in TS/TSX."""
    p = root / rel_path
    if not p.is_file():
        return []
    src = p.read_text(encoding="utf-8", errors="replace")
    findings: list[LintFinding] = []
    lines = src.splitlines()
    for idx, line in enumerate(lines, start=1):
        if line != line.rstrip(" \t"):
            findings.append(LintFinding(rel_path, idx, "TS-WS", FORMATTING_ISSUE, "Trailing whitespace", True))
        if re.search(r"(:\s*any\b|\bas\s+any\b)", line):
            findings.append(
                LintFinding(
                    rel_path, idx, "TS-ANY", TYPE_SAFETY_ISSUE,
                    "Explicit 'any' reduces type safety", False, "LOW",
                )
            )
        if "console.log(" in line and rel_path.startswith("frontend/src/"):
            findings.append(
                LintFinding(
                    rel_path, idx, "TS-CONSOLE", MANUAL_CORRECTION,
                    "Debug console.log in production source", False, "LOW",
                )
            )
    if src and not src.endswith("\n"):
        findings.append(LintFinding(rel_path, len(lines), "TS-NL", FORMATTING_ISSUE, "Missing final newline", True))
    return findings


def lint_files(
    requested_files: Iterable[str],
    root: Path = REPO_ROOT,
    line_length: int = 120,
) -> list[LintFinding]:
    """Run language-appropriate lint rules strictly on requested non-protected files."""
    findings: list[LintFinding] = []
    for entry in identify_file_scope(requested_files, root):
        if entry.protected or not entry.exists:
            continue
        if entry.language == "python":
            findings.extend(lint_python_file(entry.path, root, line_length=line_length))
        elif entry.language in {"typescript", "javascript"}:
            findings.extend(lint_typescript_file(entry.path, root))
    return findings


# --------------------------------------------------------------------------- M29.09.08-13
def run_type_checks(root: Path = REPO_ROOT, execute_tsc: bool = False) -> dict[str, Any]:
    """Run TypeScript type check (`tsc --noEmit`) when explicitly requested."""
    if not execute_tsc:
        return {"tsc": {"status": "Not Run", "reason": "execute_tsc=False"}}
    npx = "npx.cmd" if sys.platform == "win32" else "npx"
    try:
        proc = subprocess.run(
            [npx, "tsc", "--noEmit"],
            cwd=root / "frontend",
            capture_output=True,
            text=True,
            timeout=120,
        )
        return {
            "tsc": {
                "status": "Passed" if proc.returncode == 0 else "Failed",
                "exit_code": proc.returncode,
                "output": (proc.stdout + proc.stderr)[:4000],
            }
        }
    except Exception as exc:  # noqa: BLE001
        return {"tsc": {"status": "Blocked", "reason": str(exc)}}


def verify_diff_scope(
    requested_files: Iterable[str],
    modified_files: Iterable[str],
) -> dict[str, Any]:
    """M29.09.10 — Ensure only requested non-protected files were modified."""
    req = {f.replace("\\", "/").lstrip("./") for f in requested_files}
    mod = {f.replace("\\", "/").lstrip("./") for f in modified_files}
    out_of_scope = sorted(mod - req)
    protected_touched = sorted(f for f in mod if is_protected_file(f)[0])
    return {
        "requested_count": len(req),
        "modified_count": len(mod),
        "out_of_scope_files": out_of_scope,
        "protected_files_modified": protected_touched,
        "scope_valid": len(out_of_scope) == 0 and len(protected_touched) == 0,
    }


def run_file_level_cleanup(
    requested_files: Iterable[str],
    root: Path = REPO_ROOT,
    apply: bool = False,
    execute_tsc: bool = False,
) -> dict[str, Any]:
    """Execute full M29.09 workflow on an explicit list of files."""
    req_list = list(dict.fromkeys(requested_files))
    scope = identify_file_scope(req_list, root)
    tooling = detect_tooling_and_config(root)
    config_check = validate_formatting_config(root)
    line_len = config_check["line_length"]

    pre_findings = lint_files(req_list, root, line_length=line_len)
    fmt_results = [format_file_safe(e.path, root, apply=apply) for e in scope]
    post_findings = lint_files(req_list, root, line_length=line_len)

    modified = [r.file_path for r in fmt_results if r.modified]
    diff_scope = verify_diff_scope(req_list, modified)
    type_checks = run_type_checks(root, execute_tsc=execute_tsc)

    return {
        "schema_version": REPORT_SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "apply_mode": apply,
        "requested_files": [asdict(s) for s in scope],
        "tooling": tooling,
        "config_validation": config_check,
        "formatting_results": [asdict(r) for r in fmt_results],
        "lint_summary": {
            "before_count": len(pre_findings),
            "after_count": len(post_findings),
            "resolved_count": max(0, len(pre_findings) - len(post_findings)),
            "remaining_findings": [asdict(f) for f in post_findings],
        },
        "diff_scope_verification": diff_scope,
        "type_checks": type_checks,
    }


def write_lint_audit_report(report: dict[str, Any], output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    return output_path
