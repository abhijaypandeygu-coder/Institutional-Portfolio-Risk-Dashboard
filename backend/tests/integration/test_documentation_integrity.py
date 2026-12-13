import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DOCS_DIR = ROOT / "docs"

FRAMEWORK_DIRS = [
    "architecture",
    "data-dictionary",
    "api",
    "methodology",
    "deployment",
    "operations",
    "security",
    "limitations",
    "support",
    "templates",
]

LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#]+)(?:#[^)]*)?\)")


def test_docs_index_and_pillars_exist():
    index = DOCS_DIR / "README.md"
    assert index.exists(), "docs/README.md is missing"
    content = index.read_text(encoding="utf-8")
    for pillar in [
        "Architecture",
        "Data Dictionary",
        "API & Schemas",
        "Methodology Guide",
        "Deployment Guide",
        "Operations Runbook",
        "Security & Threat Model",
        "Known Limitations",
        "Support & Ownership",
    ]:
        assert pillar in content, f"Missing pillar {pillar} in docs/README.md"


def test_all_thirty_modules_documented():
    mod_doc = DOCS_DIR / "architecture" / "module-architecture.md"
    assert mod_doc.exists()
    content = mod_doc.read_text(encoding="utf-8")
    for i in range(1, 31):
        code = f"M{i:02d}"
        assert code in content, f"Module {code} missing from module-architecture.md"


def test_openapi_spec_valid_and_populated():
    spec_path = DOCS_DIR / "api" / "openapi.json"
    assert spec_path.exists(), "docs/api/openapi.json is missing"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    assert str(spec.get("openapi", "")).startswith("3.")
    assert len(spec.get("paths", {})) > 1000
    assert len(spec.get("components", {}).get("schemas", {})) > 1000


def test_data_dictionary_populated_from_schema():
    overview = DOCS_DIR / "data-dictionary" / "database-overview.md"
    assert overview.exists()
    text = overview.read_text(encoding="utf-8")
    table_rows = [ln for ln in text.splitlines() if ln.startswith("| `")]
    assert len(table_rows) > 800, f"Expected >800 tables, found {len(table_rows)}"


def test_framework_markdown_links_resolve():
    md_files = [DOCS_DIR / "README.md"]
    for sub in FRAMEWORK_DIRS:
        sub_path = DOCS_DIR / sub
        if sub_path.exists():
            md_files.extend(sub_path.rglob("*.md"))

    broken = []
    for md_file in md_files:
        text = md_file.read_text(encoding="utf-8")
        for match in LINK_RE.finditer(text):
            target = match.group(1).strip()
            if not target or target.startswith(("http://", "https://", "mailto:")):
                continue
            resolved = (md_file.parent / target).resolve()
            if not resolved.exists():
                broken.append(f"{md_file.relative_to(ROOT)} -> {target}")

    assert not broken, f"Broken documentation links found: {broken}"
