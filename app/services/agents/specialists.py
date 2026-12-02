"""Specialized AI crew agents for Cartoon Studio production & distribution."""

from __future__ import annotations

import json
from typing import Any

from app.services.agents.llm_client import LLMClient
from app.services.agents.schemas import (
    DirectorOutput,
    MusicianOutput,
    ScriptOutput,
    SocialPackageOutput,
    SubtitlePlanOutput,
    VideoCreatorOutput,
    VideoEditorOutput,
    VisualDesignerOutput,
)


class StoryArchitectAgent:
    agent_id = "story_architect"
    agent_name = "Story Architect"

    def run(
        self,
        llm: LLMClient,
        goal: str,
        num_scenes: int,
        characters: list[dict[str, Any]],
        feedback: str = "",
    ) -> ScriptOutput:
        char_summary = json.dumps(
            [
                {
                    "name": c.get("name", ""),
                    "style_tag": c.get("style_tag", ""),
                    "voice_note": c.get("voice_note", ""),
                }
                for c in characters
            ],
            ensure_ascii=False,
        )
        system_prompt = (
            "You are the Story Architect for an animated studio. "
            "Write a tight, engaging episode script broken into numbered beats with clear dialogue."
        )
        user_prompt = (
            f"Episode goal: {goal}\n"
            f"Target scene count: {num_scenes}\n"
            f"Available characters: {char_summary}\n"
        )
        if feedback:
            user_prompt += f"Revision feedback from producer: {feedback}\n"
        return llm.generate_structured(system_prompt, user_prompt, ScriptOutput)


class StoryboardLeadAgent:
    agent_id = "storyboard_lead"
    agent_name = "Storyboard Lead"

    def run(
        self,
        llm: LLMClient,
        script: ScriptOutput,
        style_note: str,
        feedback: str = "",
    ) -> DirectorOutput:
        system_prompt = (
            "You are the Storyboard Lead. Convert script beats into an executable storyboard "
            "with global visual style, camera framing, setting, lighting, and shot duration."
        )
        user_prompt = (
            f"Style direction: {style_note}\n"
            f"Script JSON:\n{script.model_dump_json(indent=2)}\n"
        )
        if feedback:
            user_prompt += f"Director revision feedback: {feedback}\n"
        return llm.generate_structured(system_prompt, user_prompt, DirectorOutput)


class ArtStylistAgent:
    agent_id = "art_stylist"
    agent_name = "Art & Keyframe Stylist"

    def run(
        self,
        llm: LLMClient,
        storyboard: DirectorOutput,
        characters: list[dict[str, Any]],
        feedback: str = "",
    ) -> VisualDesignerOutput:
        char_visuals = json.dumps(
            [
                {
                    "name": c.get("name", ""),
                    "visual_prompt": c.get("visual_prompt", ""),
                    "style_tag": c.get("style_tag", ""),
                }
                for c in characters
            ],
            ensure_ascii=False,
        )
        system_prompt = (
            "You are the Art & Keyframe Stylist. Generate consistent keyframe image prompts "
            "for every shot in the storyboard while keeping character appearance locked across scenes."
        )
        user_prompt = (
            f"Character visual specs: {char_visuals}\n"
            f"Storyboard JSON:\n{storyboard.model_dump_json(indent=2)}\n"
        )
        if feedback:
            user_prompt += f"Art stylist revision feedback: {feedback}\n"
        return llm.generate_structured(system_prompt, user_prompt, VisualDesignerOutput)


class MotionEngineerAgent:
    agent_id = "motion_engineer"
    agent_name = "Motion Prompt Engineer"

    def run(
        self,
        llm: LLMClient,
        storyboard: DirectorOutput,
        visuals: VisualDesignerOutput,
        feedback: str = "",
    ) -> VideoCreatorOutput:
        system_prompt = (
            "You are the Motion Prompt Engineer. Write concise reference-to-video (R2V) motion prompts "
            "describing camera movement, character gestures, and micro-motion for each scene."
        )
        user_prompt = (
            f"Storyboard JSON:\n{storyboard.model_dump_json(indent=2)}\n"
            f"Keyframe visuals JSON:\n{visuals.model_dump_json(indent=2)}\n"
        )
        if feedback:
            user_prompt += f"Motion revision feedback: {feedback}\n"
        return llm.generate_structured(system_prompt, user_prompt, VideoCreatorOutput)


class TimelineAssemblerAgent:
    agent_id = "timeline_assembler"
    agent_name = "Timeline Assembler"

    def run(
        self,
        llm: LLMClient,
        storyboard: DirectorOutput,
        feedback: str = "",
    ) -> VideoEditorOutput:
        system_prompt = (
            "You are the Timeline Assembler for an FFmpeg-based cartoon studio. "
            "Recommend timeline settings: transition_type (fade, wipeleft, dissolve, none), "
            "transition_duration, color_preset (none, warm, cool, vibrant, cinematic), "
            "music_ducking, subtitles_enabled, and optional per-scene trims."
        )
        user_prompt = f"Storyboard JSON:\n{storyboard.model_dump_json(indent=2)}\n"
        if feedback:
            user_prompt += f"Editor revision feedback: {feedback}\n"
        return llm.generate_structured(system_prompt, user_prompt, VideoEditorOutput)


class CaptionStylistAgent:
    agent_id = "caption_stylist"
    agent_name = "Caption Stylist"

    def run(
        self,
        llm: LLMClient,
        script: ScriptOutput,
        feedback: str = "",
    ) -> SubtitlePlanOutput:
        system_prompt = (
            "You are the Caption Stylist for animated shorts using faster-whisper and ASS styling. "
            "Return subtitle_mode ('auto' or 'script'), font_style, highlight_keywords, and opening_hook_caption."
        )
        user_prompt = f"Script JSON:\n{script.model_dump_json(indent=2)}\n"
        if feedback:
            user_prompt += f"Caption feedback: {feedback}\n"
        return llm.generate_structured(system_prompt, user_prompt, SubtitlePlanOutput)


class SoundDesignerAgent:
    agent_id = "sound_designer"
    agent_name = "Sound & BGM Designer"

    def run(
        self,
        llm: LLMClient,
        script: ScriptOutput,
        feedback: str = "",
    ) -> MusicianOutput:
        system_prompt = (
            "You are the Sound & BGM Designer for cartoon shorts. "
            "Recommend BGM genre, BPM, music_volume (0.10 to 0.30), music_ducking, and SFX cues."
        )
        user_prompt = f"Script JSON:\n{script.model_dump_json(indent=2)}\n"
        if feedback:
            user_prompt += f"Sound feedback: {feedback}\n"
        return llm.generate_structured(system_prompt, user_prompt, MusicianOutput)


class DistributionPackAgent:
    agent_id = "distribution_pack"
    agent_name = "Distribution & Strategy Crew"

    def run(
        self,
        llm: LLMClient,
        script: ScriptOutput,
        platforms: list[str],
        include_strategy: bool = False,
        feedback: str = "",
    ) -> SocialPackageOutput:
        system_prompt = (
            "You are the Distribution & Strategy Crew (YouTube Shorts, Instagram Reels, Vertical Feeds, Launch Strategy). "
            "Score how well the episode fits each requested platform and generate tailored titles, hooks, captions, and hashtags."
        )
        user_prompt = (
            f"Requested platforms: {', '.join(platforms)}\n"
            f"Include release strategy: {include_strategy}\n"
            f"Script JSON:\n{script.model_dump_json(indent=2)}\n"
        )
        if feedback:
            user_prompt += f"Distribution feedback: {feedback}\n"
        return llm.generate_structured(system_prompt, user_prompt, SocialPackageOutput)
