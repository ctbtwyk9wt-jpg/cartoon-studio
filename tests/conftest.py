"""Shared pytest fixtures. Environment is configured before the app is imported."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("OPEN_BROWSER", "false")
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("LOG_JSON", "false")
os.environ.setdefault("LLM_PROVIDER", "ollama")
os.environ.setdefault("CLOUD_LLM_API_KEY", "")
os.environ.setdefault("STUDIO_WRITE_TOKEN", "test-write-token")

_TMP_ROOT = Path(tempfile.mkdtemp(prefix="cs_pytest_"))
os.environ.setdefault("STUDIO_DATA_DIR", str(_TMP_ROOT / "studio_data"))
os.environ.setdefault("PROJECTS_DIR", str(_TMP_ROOT / "projects"))

if not os.environ.get("DATABASE_URL"):
    os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP_ROOT / 'studio_test.db').as_posix()}"


@pytest.fixture(scope="session")
def tmp_root() -> Path:
    return _TMP_ROOT


@pytest.fixture
def client() -> Iterator[TestClient]:
    from app.main import app

    with TestClient(app) as test_client:
        test_client.headers["Authorization"] = "Bearer test-write-token"
        yield test_client


@pytest.fixture
def anon_client() -> Iterator[TestClient]:
    from app.main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def db_session_ready() -> None:
    from app import db

    db.init_db()
