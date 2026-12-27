"""Public demo reads stay open; mutating studio routes require authentication."""

from __future__ import annotations


def test_readonly_demo_routes_are_public(anon_client):
    assert anon_client.get("/").status_code == 200
    assert anon_client.get("/health").status_code == 200
    assert anon_client.get("/ready").status_code == 200
    assert anon_client.get("/api/health").status_code == 200
    assert anon_client.get("/api/projects").status_code == 200
    assert anon_client.get("/api/characters").status_code == 200
    assert anon_client.get("/api/agents/team").status_code == 200
    status = anon_client.get("/api/auth/status")
    assert status.status_code == 200
    assert status.json()["demo_mode"] is True
    assert status.json()["can_write"] is False


def test_unauthenticated_writes_are_rejected(anon_client):
    created = anon_client.post("/api/projects", json={"title": "Nope"})
    assert created.status_code == 401
    assert created.json()["detail"] == "Sign in to edit this demo."

    character = anon_client.post("/api/characters", json={"name": "Nope", "visual_prompt": "x"})
    assert character.status_code == 401

    render = anon_client.post("/api/projects/missing/render")
    assert render.status_code == 401

    chat = anon_client.post("/api/agents/chat", json={"agent_ids": ["story_architect"], "message": "hello"})
    assert chat.status_code == 401

    run = anon_client.post("/api/agents/projects/missing/run", json={"num_scenes": 2})
    assert run.status_code == 401


def test_authenticated_write_succeeds(client):
    created = client.post("/api/projects", json={"title": "Owner edit"})
    assert created.status_code == 200
    project_id = created.json()["id"]
    status = client.get("/api/auth/status")
    assert status.json()["can_write"] is True
    deleted = client.delete(f"/api/projects/{project_id}")
    assert deleted.status_code == 200
