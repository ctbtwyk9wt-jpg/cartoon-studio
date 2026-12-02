"""Unit & integration tests for the multi-agent PMO talent pool pipeline with a mocked Ollama client."""

from __future__ import annotations

import os
from typing import TypeVar

from fastapi.testclient import TestClient
from pydantic import BaseModel

os.environ["OPEN_BROWSER"] = "false"

from app import db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.agents.orchestrator import default_orchestrator  # noqa: E402
from app.services.agents.schemas import (  # noqa: E402
    DirectorOutput,
    MotionPromptItem,
    MusicianOutput,
    SceneEditSpec,
    ScriptBeat,
    ScriptOutput,
    SocialPackageOutput,
    SocialPackItem,
    StoryboardShot,
    SubtitlePlanOutput,
    VideoCreatorOutput,
    VideoEditorOutput,
    VisualDesignerOutput,
    VisualPromptItem,
)

T = TypeVar("T", bound=BaseModel)


class FakeOllamaClient:
    """Deterministic mock LLM returning valid Pydantic schemas for every specialist."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
    ) -> T:
        self.calls.append(response_model.__name__)

        if response_model is ScriptOutput:
            revised = "funny" if "funny" in user_prompt.lower() else "energetic"
            return ScriptOutput(
                logline="RoboCat builds a cardboard rocket to reach the moon.",
                tone=revised,
                beats=[
                    ScriptBeat(
                        scene_number=1,
                        character_name="RoboCat",
                        action="Sketches rocket blueprint in workshop",
                        dialogue="Tonight we fly to the moon!",
                        emotion="excited",
                    ),
                    ScriptBeat(
                        scene_number=2,
                        character_name="RoboCat",
                        action="Presses big red launch button",
                        dialogue="Three, two, one... blast off!",
                        emotion="determined",
                    ),
                ],
            )  # type: ignore[return-value]

        if response_model is DirectorOutput:
            return DirectorOutput(
                global_visual_style="3D Pixar-inspired cozy neon workshop",
                shots=[
                    StoryboardShot(
                        scene_number=1,
                        character_name="RoboCat",
                        camera_shot="medium close-up",
                        setting="cluttered workshop",
                        lighting="warm desk lamp",
                        dialogue="Tonight we fly to the moon!",
                        duration_sec=4.0,
                    ),
                    StoryboardShot(
                        scene_number=2,
                        character_name="RoboCat",
                        camera_shot="wide low-angle",
                        setting="backyard launchpad",
                        lighting="moonlit blue glow",
                        dialogue="Three, two, one... blast off!",
                        duration_sec=5.0,
                    ),
                ],
            )  # type: ignore[return-value]

        if response_model is VisualDesignerOutput:
            return VisualDesignerOutput(
                style_anchor="3D Pixar-inspired, RoboCat wearing blue goggles",
                prompts=[
                    VisualPromptItem(scene_number=1, image_prompt="RoboCat in blue goggles drawing blueprint, warm lamp"),
                    VisualPromptItem(scene_number=2, image_prompt="RoboCat pressing red button next to cardboard rocket"),
                ],
            )  # type: ignore[return-value]

        if response_model is VideoCreatorOutput:
            return VideoCreatorOutput(
                prompts=[
                    MotionPromptItem(scene_number=1, motion_prompt="Slow push-in as RoboCat points at blueprint"),
                    MotionPromptItem(scene_number=2, motion_prompt="Dramatic low-angle tilt up as sparks fly"),
                ],
            )  # type: ignore[return-value]

        if response_model is VideoEditorOutput:
            return VideoEditorOutput(
                transition_type="dissolve",
                transition_duration=0.5,
                color_preset="cinematic",
                music_ducking=True,
                subtitles_enabled=True,
                summary="Fast-paced Shorts assembly with dissolve transitions and cinematic color.",
                scene_edits=[SceneEditSpec(scene_number=1, trim_start=0.2, trim_end=0.1)],
            )  # type: ignore[return-value]

        if response_model is SubtitlePlanOutput:
            return SubtitlePlanOutput(
                subtitle_mode="auto",
                font_style="bold_yellow_outline",
                highlight_keywords=["moon", "blast off"],
                opening_hook_caption="Can a cardboard rocket reach the moon?",
            )  # type: ignore[return-value]

        if response_model is MusicianOutput:
            return MusicianOutput(
                bgm_genre="playful retro chiptune",
                bpm=124,
                music_volume=0.22,
                music_ducking=True,
                sfx_cues=["pencil scratch", "rocket ignition whoosh"],
            )  # type: ignore[return-value]

        if response_model is SocialPackageOutput:
            return SocialPackageOutput(
                platforms=[
                    SocialPackItem(
                        platform="YouTube Shorts",
                        fit_score=94,
                        title="RoboCat Builds a Cardboard Rocket!",
                        hook="Watch what happens when a cat engineers a moon mission",
                        caption="Full cartoon generated in Cartoon Studio.",
                        hashtags=["#shorts", "#animation", "#aivideo"],
                    )
                ],
                publish_recommendation="Post at 18:00 local time with A/B thumbnail test.",
            )  # type: ignore[return-value]

        raise AssertionError(f"Unexpected model: {response_model}")


def test_agent_team_catalog_and_ui_page():
    client = TestClient(app)
    resp = client.get("/api/agents/team")
    assert resp.status_code == 200
    team = resp.json()
    assert len(team) == 12
    ids = {a["id"] for a in team}
    assert {"pmo", "script_writer", "director", "visual_designer", "video_creator", "video_editor"}.issubset(ids)
    assert {"subtitle_expert", "musician", "youtube_expert", "instagram_expert", "tiktok_expert", "growth_expert"}.issubset(ids)

    ui = client.get("/agents")
    assert ui.status_code == 200
    assert "AI Agent Team" in ui.text


def test_full_multi_agent_pipeline_syncs_db():
    db.init_db()
    fake_llm = FakeOllamaClient()
    original_llm = default_orchestrator.llm
    default_orchestrator.llm = fake_llm
    client = TestClient(app)

    proj = db.create_project(title="Moon Cat", idea="Cat flies to the moon")
    char = db.create_character(name="RoboCat", visual_prompt="cute cyber cat in blue goggles")

    try:
        resp = client.post(
            f"/api/agents/projects/{proj['id']}/run",
            json={
                "num_scenes": 2,
                "character_ids": [char["id"]],
                "selected_agents": [
                    "script_writer",
                    "director",
                    "visual_designer",
                    "video_creator",
                    "video_editor",
                    "subtitle_expert",
                    "musician",
                    "youtube_expert",
                    "growth_expert",
                ],
                "pause_at_checkpoints": False,
                "apply_to_project": True,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "completed"
        assert data["synced_scene_count"] == 2
        assert fake_llm.calls == [
            "ScriptOutput",
            "DirectorOutput",
            "VisualDesignerOutput",
            "VideoCreatorOutput",
            "VideoEditorOutput",
            "SubtitlePlanOutput",
            "MusicianOutput",
            "SocialPackageOutput",
        ]

        updated = db.get_project(proj["id"])
        assert updated is not None
        assert updated["transition_type"] == "dissolve"
        assert updated["color_preset"] == "cinematic"
        assert updated["music_volume"] == 0.22
        assert len(updated["scenes"]) == 2
        assert "blue goggles" in updated["scenes"][0]["image_prompt"]
        assert updated["scenes"][0]["trim_start"] == 0.2
    finally:
        default_orchestrator.llm = original_llm
        db.delete_project(proj["id"])
        db.delete_character(char["id"])


def test_checkpoint_pause_revise_and_resume():
    db.init_db()
    fake_llm = FakeOllamaClient()
    original_llm = default_orchestrator.llm
    default_orchestrator.llm = fake_llm
    client = TestClient(app)

    proj = db.create_project(title="Checkpoint Test", idea="Test checkpoints")
    try:
        r1 = client.post(
            f"/api/agents/projects/{proj['id']}/run",
            json={
                "num_scenes": 2,
                "selected_agents": ["script_writer", "director", "visual_designer", "video_creator", "video_editor"],
                "pause_at_checkpoints": True,
                "apply_to_project": True,
            },
        )
        assert r1.status_code == 200
        run = r1.json()
        assert run["status"] == "awaiting_approval"
        assert run["completed_stages"] == ["script_writer"]
        assert run["next_stage"] == "director"

        r2 = client.post(
            f"/api/agents/runs/{run['run_id']}/approve",
            json={"approved": False, "feedback": "Make it funny"},
        )
        assert r2.status_code == 200
        assert r2.json()["script"]["tone"] == "funny"

        r3 = client.post(
            f"/api/agents/runs/{run['run_id']}/approve",
            json={"approved": True},
        )
        assert r3.status_code == 200
        assert r3.json()["completed_stages"] == ["script_writer", "director"]

        r4 = client.post(
            f"/api/agents/runs/{run['run_id']}/approve",
            json={"approved": True},
        )
        assert r4.status_code == 200
        assert r4.json()["status"] == "completed"
        assert r4.json()["synced_scene_count"] == 2
    finally:
        default_orchestrator.llm = original_llm
        db.delete_project(proj["id"])
