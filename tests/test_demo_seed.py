"""Demo workspace seeding for empty studio databases."""

from __future__ import annotations

from pathlib import Path

from app import db
from app.demo_seed import DEMO_SCENES, seed_demo_workspace


def test_seed_demo_workspace_creates_project_and_cast(tmp_path: Path):
    db_path = tmp_path / "demo.db"
    db.init_db(db_path)

    created = seed_demo_workspace(db_path=db_path)
    assert created is True

    projects = db.list_projects(db_path=db_path)
    characters = db.list_characters(db_path=db_path)
    assert len(projects) == 1
    assert projects[0]["title"] == "Midnight Bakery"
    assert projects[0]["scene_count"] == len(DEMO_SCENES)
    assert {character["name"] for character in characters} >= {"Mira", "Pip", "Baker Owl"}

    again = seed_demo_workspace(db_path=db_path)
    assert again is False
    assert len(db.list_projects(db_path=db_path)) == 1


def test_production_start_allows_sqlite_fallback(monkeypatch):
    from app.config import Settings

    settings = Settings(app_env="production", database_url="")
    assert settings.app_env == "production"
    assert settings.database_url == ""
    assert settings.resolved_database_url.startswith("sqlite://")
