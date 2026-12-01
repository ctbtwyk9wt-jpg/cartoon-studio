"""CRUD integration tests for SQLAlchemy 2.0 layer (runs on PostgreSQL in CI and SQLite locally)."""

from app import db


def test_character_project_scene_lifecycle():
    db.init_db()

    char = db.create_character(
        name="RoboCat",
        visual_prompt="cute cyber cat, Pixar style",
        style_tag="3d",
        voice_note="playful",
    )
    assert char["name"] == "RoboCat"
    assert any(c["id"] == char["id"] for c in db.list_characters())

    proj = db.create_project(title="Episode 1", idea="Cat builds a rocket", fmt="shorts")
    assert proj["title"] == "Episode 1"
    assert proj["scenes"] == []

    s1 = db.add_scene(proj["id"], character_name="RoboCat", dialogue="Let's launch!")
    s2 = db.add_scene(proj["id"], character_name="RoboCat", dialogue="3, 2, 1!")
    assert s1["position"] == 1
    assert s2["position"] == 2

    updated_proj = db.update_project(proj["id"], {"music_ducking": False, "color_preset": "warm"})
    assert updated_proj is not None
    assert updated_proj["music_ducking"] == 0
    assert updated_proj["color_preset"] == "warm"

    db.reorder_scenes(proj["id"], [s2["id"], s1["id"]])
    fetched = db.get_project(proj["id"])
    assert fetched is not None
    assert [s["id"] for s in fetched["scenes"]] == [s2["id"], s1["id"]]

    assert db.delete_project(proj["id"]) is True
    assert db.get_project(proj["id"]) is None
    assert db.get_scene(s1["id"]) is None

    assert db.delete_character(char["id"]) is True
