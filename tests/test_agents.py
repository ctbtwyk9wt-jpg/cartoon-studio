"""Multi-agent workspace: crew, chat, checkpoints, provider metadata, and PWA manifest."""

from __future__ import annotations

from app import db
from app.services.agents.orchestrator import default_orchestrator
from tests.fakes import FakeLLMClient


def test_agent_crew_automations_and_ui(client):
    resp = client.get("/api/agents/team")
    assert resp.status_code == 200
    team = resp.json()
    assert len(team) == 12
    assert all(a["default_selected"] is True for a in team)

    autos = client.get("/api/agents/automations")
    assert autos.status_code == 200
    assert len(autos.json()) == 3

    ui = client.get("/agents")
    assert ui.status_code == 200
    assert "Automations" in ui.text
    assert "/hook" in ui.text
    assert "function escapeHtml" in ui.text


def test_customize_and_reset_agent_persona(client):
    patch = client.patch(
        "/api/agents/team/story_architect",
        json={"system_persona": "Write comedy scripts in dry deadpan cartoon style."},
    )
    assert patch.status_code == 200
    assert "deadpan" in patch.json()["system_persona"]

    reset = client.post("/api/agents/team/story_architect/reset")
    assert reset.status_code == 200
    assert "deadpan" not in reset.json()["system_persona"]


def test_unknown_agent_returns_404(client):
    response = client.patch("/api/agents/team/not-an-agent", json={"name": "Nope"})
    assert response.status_code == 404


def test_direct_group_chat_and_slash_commands(client):
    fake_llm = FakeLLMClient()
    original_llm = default_orchestrator.llm
    default_orchestrator.llm = fake_llm
    try:
        r_slash = client.post(
            "/api/agents/chat",
            json={"agent_ids": ["story_architect"], "message": "/hook cat builds rocket"},
        )
        assert r_slash.status_code == 200
        d1 = r_slash.json()
        assert d1["mode"] == "direct"
        assert d1["command_used"] == "/hook"
        assert "[Workflow Command /hook]" in fake_llm.last_chat_user

        r_group = client.post(
            "/api/agents/chat",
            json={
                "agent_ids": ["showrunner", "story_architect", "sound_designer"],
                "message": "/plan 60-second episode",
            },
        )
        assert r_group.status_code == 200
        d2 = r_group.json()
        assert d2["mode"] == "group"
        assert d2["command_used"] == "/plan"
        assert len(d2["replies"]) == 3
    finally:
        default_orchestrator.llm = original_llm


def test_chat_unknown_agent_returns_404(client):
    fake_llm = FakeLLMClient()
    original_llm = default_orchestrator.llm
    default_orchestrator.llm = fake_llm
    try:
        response = client.post("/api/agents/chat", json={"agent_ids": ["ghost"], "message": "hello"})
        assert response.status_code == 404
    finally:
        default_orchestrator.llm = original_llm


def test_full_multi_agent_pipeline_and_checkpoints(client):
    db.init_db()
    fake_llm = FakeLLMClient()
    original_llm = default_orchestrator.llm
    default_orchestrator.llm = fake_llm

    proj = db.create_project(title="Moon Cat", idea="Cat flies to the moon")
    char = db.create_character(name="RoboCat", visual_prompt="cute cyber cat in blue goggles")

    try:
        r1 = client.post(
            f"/api/agents/projects/{proj['id']}/run",
            json={
                "num_scenes": 2,
                "character_ids": [char["id"]],
                "selected_agents": [
                    "story_architect",
                    "storyboard_lead",
                    "art_stylist",
                    "motion_engineer",
                    "timeline_assembler",
                    "caption_stylist",
                    "sound_designer",
                    "shorts_packager",
                ],
                "pause_at_checkpoints": True,
                "apply_to_project": True,
            },
        )
        assert r1.status_code == 200
        run = r1.json()
        assert run["status"] == "awaiting_approval"

        r2 = client.post(
            f"/api/agents/runs/{run['run_id']}/approve", json={"approved": False, "feedback": "Make it funny"}
        )
        assert r2.status_code == 200
        assert r2.json()["script"]["tone"] == "funny"

        r3 = client.post(f"/api/agents/runs/{run['run_id']}/approve", json={"approved": True})
        assert r3.status_code == 200

        r4 = client.post(f"/api/agents/runs/{run['run_id']}/approve", json={"approved": True})
        assert r4.status_code == 200
        assert r4.json()["status"] == "completed"
        assert r4.json()["synced_scene_count"] == 2
    finally:
        default_orchestrator.llm = original_llm
        db.delete_project(proj["id"])
        db.delete_character(char["id"])


def test_pipeline_missing_project_returns_404(client):
    response = client.post("/api/agents/projects/missing/run", json={"num_scenes": 2})
    assert response.status_code == 404


def test_approve_unknown_run_returns_404(client):
    response = client.post("/api/agents/runs/missing/approve", json={"approved": True})
    assert response.status_code == 404


def test_approve_when_not_waiting_returns_409(client):
    db.init_db()
    fake_llm = FakeLLMClient()
    original_llm = default_orchestrator.llm
    default_orchestrator.llm = fake_llm
    proj = db.create_project(title="No pause", idea="Quick short")
    try:
        run = client.post(
            f"/api/agents/projects/{proj['id']}/run",
            json={"num_scenes": 2, "pause_at_checkpoints": False, "apply_to_project": False},
        ).json()
        assert run["status"] == "completed"
        conflict = client.post(f"/api/agents/runs/{run['run_id']}/approve", json={"approved": True})
        assert conflict.status_code == 409
    finally:
        default_orchestrator.llm = original_llm
        db.delete_project(proj["id"])


def test_provider_status_and_pwa_manifest_endpoints(client):
    prov = client.get("/api/agents/provider")
    assert prov.status_code == 200
    data = prov.json()
    assert "provider" in data and "mode" in data and "model" in data
    assert "api_key" not in data

    manifest = client.get("/manifest.json")
    assert manifest.status_code == 200
    body = manifest.json()
    assert body["start_url"] == "/agents"
    assert body["display"] == "standalone"
