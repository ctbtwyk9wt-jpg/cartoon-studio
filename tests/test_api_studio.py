"""Studio REST API: CRUD, validation, uploads, error cases, and mocked render."""

from __future__ import annotations

from io import BytesIO
from pathlib import Path


def test_character_crud_and_not_found(client):
    created = client.post(
        "/api/characters",
        json={"name": "Mira", "visual_prompt": "orange fox in a teal scarf", "style_tag": "3d"},
    )
    assert created.status_code == 200
    char = created.json()
    assert char["name"] == "Mira"

    listed = client.get("/api/characters")
    assert listed.status_code == 200
    assert any(item["id"] == char["id"] for item in listed.json())

    missing = client.delete("/api/characters/does-not-exist")
    assert missing.status_code == 404
    assert missing.json()["detail"] == "Character not found"
    assert missing.json()["error"]["code"] == "not_found"

    deleted = client.delete(f"/api/characters/{char['id']}")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True


def test_character_validation_error(client):
    response = client.post("/api/characters", json={"name": "", "visual_prompt": "x"})
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_project_scene_upload_and_reorder_flow(client, tmp_path: Path):
    project = client.post("/api/projects", json={"title": "Pilot", "idea": "Fox flies", "format": "shorts"}).json()
    project_id = project["id"]

    scene_a = client.post(
        f"/api/projects/{project_id}/scenes",
        json={"character_name": "Mira", "dialogue": "Hello"},
    ).json()
    scene_b = client.post(
        f"/api/projects/{project_id}/scenes",
        json={"character_name": "Mira", "dialogue": "Bye"},
    ).json()

    patched = client.patch(f"/api/scenes/{scene_a['id']}", json={"trim_start": 0.2, "dialogue": "Hi"})
    assert patched.status_code == 200
    assert patched.json()["dialogue"] == "Hi"

    video = client.post(
        f"/api/scenes/{scene_a['id']}/upload-video",
        files={"file": ("clip.mp4", BytesIO(b"fake-video"), "video/mp4")},
    )
    assert video.status_code == 200
    assert video.json()["video_path"]

    audio = client.post(
        f"/api/scenes/{scene_a['id']}/upload-audio",
        files={"file": ("voice.wav", BytesIO(b"fake-audio"), "audio/wav")},
    )
    assert audio.status_code == 200

    sfx = client.post(
        f"/api/scenes/{scene_a['id']}/upload-sfx",
        files={"file": ("pop.mp3", BytesIO(b"fake-sfx"), "audio/mpeg")},
    )
    assert sfx.status_code == 200
    cleared = client.delete(f"/api/scenes/{scene_a['id']}/sfx")
    assert cleared.status_code == 200
    assert cleared.json()["sfx_path"] is None

    music = client.post(
        f"/api/projects/{project_id}/upload-asset/music",
        files={"file": ("bgm.mp3", BytesIO(b"fake-music"), "audio/mpeg")},
    )
    assert music.status_code == 200
    assert music.json()["music_path"]

    unknown = client.post(
        f"/api/projects/{project_id}/upload-asset/spaceship",
        files={"file": ("x.bin", BytesIO(b"x"), "application/octet-stream")},
    )
    assert unknown.status_code == 400

    reordered = client.post(
        f"/api/projects/{project_id}/reorder",
        json={"scene_ids": [scene_b["id"], scene_a["id"]]},
    )
    assert reordered.status_code == 200
    assert [s["id"] for s in reordered.json()["scenes"]] == [scene_b["id"], scene_a["id"]]

    update = client.patch(f"/api/projects/{project_id}", json={"music_volume": 0.3, "transition_type": "dissolve"})
    assert update.status_code == 200
    assert update.json()["music_volume"] == 0.3

    listed = client.get("/api/projects")
    assert any(item["id"] == project_id and item["scene_count"] == 2 for item in listed.json())

    missing_project = client.get("/api/projects/missing")
    assert missing_project.status_code == 404

    deleted = client.delete(f"/api/projects/{project_id}")
    assert deleted.status_code == 200


def test_empty_upload_is_rejected(client):
    project = client.post("/api/projects", json={"title": "Empty upload"}).json()
    scene = client.post(f"/api/projects/{project['id']}/scenes", json={}).json()
    response = client.post(
        f"/api/scenes/{scene['id']}/upload-video",
        files={"file": ("clip.mp4", BytesIO(b""), "video/mp4")},
    )
    assert response.status_code == 400
    client.delete(f"/api/projects/{project['id']}")


def test_generate_script_uses_mocked_llm(client, monkeypatch):
    project = client.post("/api/projects", json={"title": "Draft", "idea": "A fox learns to fly"}).json()

    def fake_generate_script(**kwargs):
        return {
            "title": "Fox Flight",
            "scenes": [
                {
                    "character_name": "Mira",
                    "image_prompt": "fox",
                    "motion_prompt": "takeoff",
                    "dialogue": "Up we go",
                }
            ],
        }

    monkeypatch.setattr("app.routes_studio.generate_script", fake_generate_script)
    response = client.post(
        f"/api/projects/{project['id']}/generate-script",
        json={"idea": "A fox learns to fly", "num_scenes": 2},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Fox Flight"
    assert len(body["scenes"]) == 1
    client.delete(f"/api/projects/{project['id']}")


def test_generate_script_maps_runtime_error(client, monkeypatch):
    project = client.post("/api/projects", json={"title": "Draft"}).json()

    def boom(**kwargs):
        raise RuntimeError("Ollama is offline")

    monkeypatch.setattr("app.routes_studio.generate_script", boom)
    response = client.post(
        f"/api/projects/{project['id']}/generate-script",
        json={"idea": "A fox learns to fly", "num_scenes": 2},
    )
    assert response.status_code == 400
    assert "Ollama is offline" in response.json()["detail"]
    client.delete(f"/api/projects/{project['id']}")


def test_render_without_video_returns_400(client):
    project = client.post("/api/projects", json={"title": "No media"}).json()
    client.post(f"/api/projects/{project['id']}/scenes", json={"dialogue": "silent"})
    response = client.post(f"/api/projects/{project['id']}/render")
    assert response.status_code == 400
    assert "video" in response.json()["detail"].lower()
    client.delete(f"/api/projects/{project['id']}")


def test_render_success_with_mocked_renderer(client, monkeypatch, tmp_path: Path):
    project = client.post("/api/projects", json={"title": "Render me"}).json()
    scene = client.post(f"/api/projects/{project['id']}/scenes", json={"dialogue": "Hi"}).json()
    video_path = tmp_path / "clip.mp4"
    video_path.write_bytes(b"fake")
    client.post(
        f"/api/scenes/{scene['id']}/upload-video",
        files={"file": ("clip.mp4", BytesIO(b"fake-video"), "video/mp4")},
    )

    def fake_render(proj, out_file: Path):
        out_file.write_bytes(b"mp4")
        return {
            "duration": 2.0,
            "scenes_count": 1,
            "subtitle_source": "dialogue",
            "transition": "none",
            "ducking": False,
            "output_path": str(out_file),
        }

    monkeypatch.setattr("app.routes_studio.render_project", fake_render)
    rendered = client.post(f"/api/projects/{project['id']}/render")
    assert rendered.status_code == 200
    assert rendered.json()["download_url"].endswith("/output")

    download = client.get(f"/api/projects/{project['id']}/output")
    assert download.status_code == 200
    client.delete(f"/api/projects/{project['id']}")


def test_download_missing_output_returns_404(client):
    project = client.post("/api/projects", json={"title": "No output"}).json()
    response = client.get(f"/api/projects/{project['id']}/output")
    assert response.status_code == 404
    client.delete(f"/api/projects/{project['id']}")


def test_download_rejects_output_outside_storage(client, tmp_path):
    from app import db

    project = client.post("/api/projects", json={"title": "Unsafe output"}).json()
    outsider = tmp_path / "secret.mp4"
    outsider.write_bytes(b"nope")
    db.update_project(project["id"], {"output_path": str(outsider)})
    response = client.get(f"/api/projects/{project['id']}/output")
    assert response.status_code == 404
    client.delete(f"/api/projects/{project['id']}")


def test_index_page_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Cartoon Studio" in response.text
    assert "SceneBuilder" in response.text
    assert "Storyboard" in response.text
    assert "Cast &amp; Assets" in response.text
