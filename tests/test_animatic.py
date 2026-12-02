"""Offline integration & unit tests for Auto-Animatic (retry/backoff, camera motions, FFmpeg CFR clips)."""

from __future__ import annotations

from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from app import db
from app.main import app
from app.services import animatic


def test_pick_camera_motion_alternates():
    motions = [animatic.pick_camera_motion(i) for i in range(1, 6)]
    assert motions == ["zoom_in", "pan_right", "zoom_out", "pan_left", "zoom_in"]


def test_generate_scene_image_retries_on_429_and_succeeds(tmp_path, monkeypatch):
    calls = {"n": 0}
    sleeps: list[float] = []
    fake_png = b"\x89PNG\r\n\x1a\n" + b"0" * 5000

    class DummyResp:
        def __init__(self, status_code: int, content: bytes, headers: dict[str, str]):
            self.status_code = status_code
            self.content = content
            self.headers = headers

    class DummyClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, url: str):
            calls["n"] += 1
            if calls["n"] < 3:
                return DummyResp(429, b"rate limit", {"content-type": "text/plain", "retry-after": "2"})
            return DummyResp(200, fake_png, {"content-type": "image/png"})

    monkeypatch.setattr(httpx, "Client", DummyClient)
    monkeypatch.setattr(animatic.time, "sleep", lambda s: sleeps.append(s))

    out_png = tmp_path / "scene_01.png"
    path, used_fallback = animatic.generate_scene_image(
        prompt="colorful 3d cartoon robot in sunny park",
        output_png=out_png,
        scene_number=1,
        use_ai_images=True,
        max_retries=4,
        retry_backoff_sec=1.5,
    )

    assert used_fallback is False
    assert path == out_png
    assert out_png.read_bytes() == fake_png
    assert calls["n"] == 3
    assert sleeps == [2.0, 2.0]


def test_auto_assets_generates_real_mp4_clips_with_varied_motions(tmp_path, monkeypatch):
    monkeypatch.setenv("PROJECTS_DIR", str(tmp_path / "projects"))
    db.init_db()
    client = TestClient(app)

    proj = db.create_project(title="Animatic Motion Test", idea="Test varied camera motions", fmt="shorts")
    for i in range(1, 5):
        db.add_scene(
            proj["id"],
            character_name="RoboCat",
            image_prompt=f"scene {i} cyber cat in workshop",
            dialogue=f"Line {i}",
        )

    try:
        resp = client.post(
            f"/api/agents/projects/{proj['id']}/auto-assets",
            json={"voice": "auto", "overwrite": True, "use_ai_images": False, "use_tts": False},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["generated_clips"] == 4
        assert data["fallback_frames"] == 4
        assert data["camera_motions"] == ["zoom_in", "pan_right", "zoom_out", "pan_left"]

        updated = db.get_project(proj["id"])
        assert updated is not None
        for scene in updated["scenes"]:
            clip_path = scene["video_path"]
            assert clip_path is not None
            assert Path(clip_path).exists()
            assert Path(clip_path).stat().st_size > 1024
    finally:
        db.delete_project(proj["id"])
