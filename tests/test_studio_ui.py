"""Flow-style studio UI entrypoints, character edits, and scene media preview."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path


def test_studio_static_assets_are_served(client):
    css = client.get("/static/studio.css")
    assert css.status_code == 200
    assert "text/css" in css.headers["content-type"]
    assert "--bg:" in css.text

    js = client.get("/static/studio.js")
    assert js.status_code == 200
    assert "SceneBuilder" in js.text
    assert "/api/health" in js.text
    assert "/health" in js.text
    assert "/ready" in js.text

    css_alias = client.get("/studio.css")
    js_alias = client.get("/studio.js")
    assert css_alias.status_code == 200
    assert js_alias.status_code == 200


def test_studio_page_wires_health_and_render_controls(client):
    response = client.get("/")
    assert response.status_code == 200
    html = response.text
    assert 'id="demoPill"' in html
    assert "Demo mode (read-only)" in html
    assert 'id="healthPill"' in html
    assert 'id="readyPill"' in html
    assert 'id="renderBtn"' in html
    assert 'id="projectSelect"' in html
    assert "/static/studio.css" in html
    assert "/static/studio.js" in html
    assert 'rel="icon"' in html
    assert 'property="og:title"' in html
    preview = client.get("/og.jpg")
    assert preview.status_code == 200
    assert preview.headers["content-type"].startswith("image/jpeg")


def test_character_update_and_missing_character(client):
    created = client.post(
        "/api/characters",
        json={"name": "Nia", "visual_prompt": "silver robot with amber eyes", "style_tag": "3d"},
    )
    assert created.status_code == 200
    char_id = created.json()["id"]

    updated = client.patch(
        f"/api/characters/{char_id}",
        json={"voice_note": "calm narrator", "style_tag": "cinematic 3d"},
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["voice_note"] == "calm narrator"
    assert body["style_tag"] == "cinematic 3d"
    assert body["name"] == "Nia"

    missing = client.patch("/api/characters/missing", json={"name": "Nope"})
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Character not found"
    client.delete(f"/api/characters/{char_id}")


def test_scene_media_preview_and_missing_media(client):
    project = client.post("/api/projects", json={"title": "Preview", "format": "landscape"}).json()
    scene = client.post(f"/api/projects/{project['id']}/scenes", json={"dialogue": "Look"}).json()

    missing = client.get(f"/api/scenes/{scene['id']}/media/video")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Media not found"

    unknown = client.get(f"/api/scenes/{scene['id']}/media/frames")
    assert unknown.status_code == 400
    assert unknown.json()["detail"] == "Unknown media kind"

    uploaded = client.post(
        f"/api/scenes/{scene['id']}/upload-video",
        files={"file": ("clip.mp4", BytesIO(b"fake-video-bytes"), "video/mp4")},
    )
    assert uploaded.status_code == 200

    preview = client.get(f"/api/scenes/{scene['id']}/media/video")
    assert preview.status_code == 200
    assert preview.content == b"fake-video-bytes"
    client.delete(f"/api/projects/{project['id']}")


def test_scene_media_rejects_paths_outside_storage(client, tmp_path: Path):
    from app import db

    project = client.post("/api/projects", json={"title": "Unsafe"}).json()
    scene = client.post(f"/api/projects/{project['id']}/scenes", json={}).json()
    outsider = tmp_path / "secret.mp4"
    outsider.write_bytes(b"nope")
    db.update_scene(scene["id"], {"video_path": str(outsider)})

    response = client.get(f"/api/scenes/{scene['id']}/media/video")
    assert response.status_code == 404
    assert response.json()["detail"] == "Media not found"
    client.delete(f"/api/projects/{project['id']}")
