"""Offline integration tests for Auto-Animatic (FFmpeg fallback frames + Ken Burns MP4 + API)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app import db
from app.main import app


def test_auto_assets_generates_real_mp4_clips_offline(tmp_path, monkeypatch):
    monkeypatch.setenv("PROJECTS_DIR", str(tmp_path / "projects"))
    db.init_db()
    client = TestClient(app)

    proj = db.create_project(title="Animatic Test", idea="Test auto clips", fmt="shorts")
    db.add_scene(
        proj["id"],
        character_name="RoboCat",
        image_prompt="cute cyber cat in workshop",
        dialogue="Hello cartoon world!",
    )

    try:
        resp = client.post(
            f"/api/agents/projects/{proj['id']}/auto-assets",
            json={"voice": "auto", "overwrite": True, "use_ai_images": False, "use_tts": False},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["generated_clips"] == 1
        assert data["fallback_frames"] == 1

        updated = db.get_project(proj["id"])
        assert updated is not None
        clip_path = updated["scenes"][0]["video_path"]
        assert clip_path is not None
        assert Path(clip_path).exists()
        assert Path(clip_path).stat().st_size > 1024
    finally:
        db.delete_project(proj["id"])
