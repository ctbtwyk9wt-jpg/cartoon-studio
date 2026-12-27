"""Configuration validation and path resolution."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import Settings, find_binary, get_settings


def test_settings_reject_invalid_database_url():
    with pytest.raises(ValidationError):
        Settings(database_url="mysql://localhost/db")


def test_settings_reject_invalid_log_level():
    with pytest.raises(ValidationError):
        Settings(log_level="VERBOSE")


def test_settings_accept_sqlite_and_postgres_urls():
    sqlite = Settings(database_url="sqlite:///./studio_data/studio.db")
    postgres = Settings(database_url="postgresql+psycopg://cartoon:pw@localhost:5432/cartoon_studio")
    hosted = Settings(database_url="postgres://cartoon:pw@localhost:5432/cartoon_studio")
    assert sqlite.database_url.startswith("sqlite://")
    assert postgres.database_url.startswith("postgresql+psycopg://")
    assert hosted.database_url.startswith("postgresql+psycopg://")


def test_settings_accept_hosted_app_env_alias():
    settings = Settings(app_env="prod")
    assert settings.app_env == "production"


def test_legacy_ollama_url_alias(monkeypatch):
    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
    monkeypatch.setenv("OLLAMA_URL", "http://ollama.internal:11434")
    settings = Settings()
    assert settings.ollama_base_url == "http://ollama.internal:11434"


def test_runtime_settings_honor_projects_dir():
    settings = get_settings()
    assert settings.projects_dir is not None
    assert settings.projects_dir.exists()


def test_unwritable_data_dir_falls_back_to_tmp(monkeypatch, tmp_path):
    blocked = tmp_path / "blocked"
    blocked.mkdir()
    blocked.chmod(0o555)
    monkeypatch.setenv("STUDIO_DATA_DIR", str(blocked))
    monkeypatch.delenv("PROJECTS_DIR", raising=False)
    from app.config import reload_settings

    try:
        settings = reload_settings()
        assert settings.studio_data_dir == Path("/tmp/cartoon-studio")
        assert settings.projects_dir == Path("/tmp/cartoon-studio/projects")
        assert settings.studio_data_dir.exists()
    finally:
        blocked.chmod(0o755)
        monkeypatch.delenv("STUDIO_DATA_DIR", raising=False)
        reload_settings()


def test_find_binary_uses_configured_ffmpeg(monkeypatch, tmp_path):
    fake = tmp_path / "ffmpeg-custom"
    fake.write_text("#!/bin/sh\n", encoding="utf-8")
    fake.chmod(0o755)
    monkeypatch.setenv("FFMPEG_BIN", str(fake))
    from app.config import reload_settings

    reload_settings()
    try:
        assert find_binary("ffmpeg") == str(fake)
    finally:
        monkeypatch.delenv("FFMPEG_BIN", raising=False)
        reload_settings()
