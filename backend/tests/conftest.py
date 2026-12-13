"""Global pytest configuration for isolated test database and clean environment."""
import asyncio
import os
import shutil
import sys
import tempfile
from pathlib import Path
import pytest

_TEST_TMP_DIR = Path(tempfile.mkdtemp(prefix="iprd_pytest_"))
_TEST_DB_FILE = _TEST_TMP_DIR / "test_suite.db"

# Force isolated test database and environment before any backend.app modules import settings/engine
os.environ.setdefault("ENVIRONMENT", "test")
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_TEST_DB_FILE.as_posix()}"
os.environ["SYNC_DATABASE_URL"] = f"sqlite:///{_TEST_DB_FILE.as_posix()}"


@pytest.fixture(autouse=True)
def _clear_fastapi_dependency_overrides():
    """Ensure no test leaks FastAPI dependency_overrides into subsequent tests."""
    yield
    main_mod = sys.modules.get("backend.app.main")
    if main_mod is not None and hasattr(main_mod, "app"):
        main_mod.app.dependency_overrides.clear()


def pytest_sessionfinish(session, exitstatus):
    """Dispose async engine connections cleanly and remove temporary test database."""
    db_mod = sys.modules.get("backend.app.core.database")
    if db_mod is not None and hasattr(db_mod, "engine"):
        try:
            asyncio.run(db_mod.engine.dispose())
        except Exception:
            pass
    shutil.rmtree(_TEST_TMP_DIR, ignore_errors=True)
