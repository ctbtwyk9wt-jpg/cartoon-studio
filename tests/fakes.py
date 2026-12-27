"""Deterministic fakes for LLM-backed tests."""

from __future__ import annotations

from typing import TypeVar

from pydantic import BaseModel

from app.services.agents.schemas import (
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


class FakeLLMClient:
    """Deterministic mock LLM supporting structured JSON and conversational chat."""

    provider_name = "fake"
    mode = "local"
    model = "fake-model"
    base_url = "in-memory"

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.chat_calls: int = 0
        self.last_chat_user: str = ""

    def generate_chat(self, system_prompt: str, messages: list[dict[str, str]]) -> str:
        self.chat_calls += 1
        self.last_chat_user = messages[-1]["content"] if messages else ""
        return f"Mock specialist advice on: {self.last_chat_user[:45]}"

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
                    VisualPromptItem(
                        scene_number=1, image_prompt="RoboCat in blue goggles drawing blueprint, warm lamp"
                    ),
                    VisualPromptItem(
                        scene_number=2, image_prompt="RoboCat pressing red button next to cardboard rocket"
                    ),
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
