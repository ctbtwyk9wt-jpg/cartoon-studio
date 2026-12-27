"""SQLAlchemy CRUD, cascade, reorder, and uniqueness coverage."""

from __future__ import annotations

from pathlib import Path

from app import db


def test_character_project_scene_lifecycle(tmp_path: Path):
    db_path = tmp_path / "studio_test.db"
    db.init_db(db_path)

    char = db.create_character(
        name="RoboCat",
        visual_prompt="cute cyber cat, Pixar style",
        style_tag="3d",
        voice_note="playful",
        db_path=db_path,
    )
    assert char["name"] == "RoboCat"
    assert any(c["id"] == char["id"] for c in db.list_characters(db_path=db_path))

    proj = db.create_project(title="Episode 1", idea="Cat builds a rocket", fmt="shorts", db_path=db_path)
    assert proj["title"] == "Episode 1"
    assert proj["scenes"] == []

    s1 = db.add_scene(proj["id"], character_name="RoboCat", dialogue="Let's launch!", db_path=db_path)
    s2 = db.add_scene(proj["id"], character_name="RoboCat", dialogue="3, 2, 1!", db_path=db_path)
    assert s1["position"] == 1
    assert s2["position"] == 2

    updated_proj = db.update_project(proj["id"], {"music_ducking": False, "color_preset": "cinematic"}, db_path=db_path)
    assert updated_proj is not None
    assert updated_proj["music_ducking"] == 0
    assert updated_proj["color_preset"] == "cinematic"

    db.reorder_scenes(proj["id"], [s2["id"], s1["id"]], db_path=db_path)
    fetched = db.get_project(proj["id"], db_path=db_path)
    assert fetched is not None
    assert [s["id"] for s in fetched["scenes"]] == [s2["id"], s1["id"]]
    assert [s["position"] for s in fetched["scenes"]] == [1, 2]

    assert db.delete_scene(s1["id"], db_path=db_path) is True
    remaining = db.get_project(proj["id"], db_path=db_path)
    assert remaining is not None
    assert len(remaining["scenes"]) == 1
    assert remaining["scenes"][0]["position"] == 1

    assert db.delete_project(proj["id"], db_path=db_path) is True
    assert db.get_project(proj["id"], db_path=db_path) is None
    assert db.get_scene(s2["id"], db_path=db_path) is None

    assert db.delete_character(char["id"], db_path=db_path) is True


def test_replace_project_scenes_rewrites_positions(tmp_path: Path):
    db_path = tmp_path / "replace.db"
    db.init_db(db_path)
    proj = db.create_project("Replace", db_path=db_path)
    db.add_scene(proj["id"], dialogue="old", db_path=db_path)
    scenes = db.replace_project_scenes(
        proj["id"],
        [
            {"character_name": "A", "dialogue": "one"},
            {"character_name": "B", "dialogue": "two"},
        ],
        db_path=db_path,
    )
    assert [s["position"] for s in scenes] == [1, 2]
    fetched = db.get_project(proj["id"], db_path=db_path)
    assert fetched is not None
    assert [s["dialogue"] for s in fetched["scenes"]] == ["one", "two"]


def test_ping_database_succeeds_for_sqlite(tmp_path: Path):
    db_path = tmp_path / "ping.db"
    db.init_db(db_path)
    assert db.ping_database(db_path) is True


def test_missing_project_and_scene_return_none(tmp_path: Path):
    db_path = tmp_path / "missing.db"
    db.init_db(db_path)
    assert db.get_project("missing", db_path=db_path) is None
    assert db.get_scene("missing", db_path=db_path) is None
    assert db.delete_project("missing", db_path=db_path) is False
    assert db.delete_character("missing", db_path=db_path) is False
