"""Specialized AI agents for Cartoon Studio production & social packaging."""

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


class ScriptWriterAgent:
    agent_id = "script_writer"
    agent_name = "Drama script writer"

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
            "You are a Drama Script Writer for animated short films. "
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


class DirectorAgent:
    agent_id = "director"
    agent_name = "Drama director"

    def run(
        self,
        llm: LLMClient,
        script: ScriptOutput,
        style_note: str,
        feedback: str = "",
    ) -> DirectorOutput:
        system_prompt = (
            "You are a Drama Director. Convert the script beats into an executable storyboard "
            "with global visual style, camera framing, setting, lighting, and shot duration."
        )
        user_prompt = (
            f"Style direction: {style_note}\n"
            f"Script JSON:\n{script.model_dump_json(indent=2)}\n"
        )
        if feedback:
            user_prompt += f"Director revision feedback: {feedback}\n"
        return llm.generate_structured(system_prompt, user_prompt, DirectorOutput)


class VisualDesignerAgent:
    agent_id = "visual_designer"
    agent_name = "Drama visual designer"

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
            "You are a Drama Visual Designer. Generate consistent keyframe image prompts "
            "for every shot in the storyboard while keeping character appearance locked across scenes."
        )
        user_prompt = (
            f"Character visual specs: {char_visuals}\n"
            f"Storyboard JSON:\n{storyboard.model_dump_json(indent=2)}\n"
        )
        if feedback:
            user_prompt += f"Visual designer revision feedback: {feedback}\n"
        return llm.generate_structured(system_prompt, user_prompt, VisualDesignerOutput)


class VideoCreatorAgent:
    agent_id = "video_creator"
    agent_name = "Drama video creator"

    def run(
        self,
        llm: LLMClient,
        storyboard: DirectorOutput,
        visuals: VisualDesignerOutput,
        feedback: str = "",
    ) -> VideoCreatorOutput:
        system_prompt = (
            "You are a Drama Video Creator. Write concise reference-to-video (R2V) motion prompts "
            "describing camera movement, character gestures, and micro-motion for each scene."
        )
        user_prompt = (
            f"Storyboard JSON:\n{storyboard.model_dump_json(indent=2)}\n"
            f"Keyframe visuals JSON:\n{visuals.model_dump_json(indent=2)}\n"
        )
        if feedback:
            user_prompt += f"Motion revision feedback: {feedback}\n"
        return llm.generate_structured(system_prompt, user_prompt, VideoCreatorOutput)


class VideoEditorAgent:
    agent_id = "video_editor"
    agent_name = "Video editor"

    def run(
        self,
        llm: LLMClient,
        storyboard: DirectorOutput,
        feedback: str = "",
    ) -> VideoEditorOutput:
        system_prompt = (
            "You are a Video Editor for an FFmpeg-based cartoon studio. "
            "Recommend timeline settings: transition_type (fade, wipeleft, dissolve, none), "
            "transition_duration, color_preset (none, warm, cool, vibrant, cinematic), "
            "music_ducking, subtitles_enabled, and optional per-scene trims."
        )
        user_prompt = f"Storyboard JSON:\n{storyboard.model_dump_json(indent=2)}\n"
        if feedback:
            user_prompt += f"Editor revision feedback: {feedback}\n"
        return llm.generate_structured(system_prompt, user_prompt, VideoEditorOutput)


class SubtitleExpertAgent:
    agent_id = "subtitle_expert"
    agent_name = "Subtitle Expert"

    def run(
        self,
        llm: LLMClient,
        script: ScriptOutput,
        feedback: str = "",
    ) -> SubtitlePlanOutput:
        system_prompt = (
            "You are a Subtitle Expert for short-form animated videos using faster-whisper and ASS styling. "
            "Return subtitle_mode ('auto' or 'script'), font_style, highlight_keywords, and opening_hook_caption."
        )
        user_prompt = f"Script JSON:\n{script.model_dump_json(indent=2)}\n"
        if feedback:
            user_prompt += f"Subtitle feedback: {feedback}\n"
        return llm.generate_structured(system_prompt, user_prompt, SubtitlePlanOutput)


class MusicianAgent:
    agent_id = "musician"
    agent_name = "Musician"

    def run(
        self,
        llm: LLMClient,
        script: ScriptOutput,
        feedback: str = "",
    ) -> MusicianOutput:
        system_prompt = (
            "You are a Musician & Sound Designer for cartoon shorts. "
            "Recommend BGM genre, BPM, music_volume (0.10 to 0.30), music_ducking, and SFX cues."
        )
        user_prompt = f"Script JSON:\n{script.model_dump_json(indent=2)}\n"
        if feedback:
            user_prompt += f"Music feedback: {feedback}\n"
        return llm.generate_structured(system_prompt, user_prompt, MusicianOutput)


class SocialPackagerAgent:
    agent_id = "social_packager"
    agent_name = "Social & Growth Experts"

    def run(
        self,
        llm: LLMClient,
        script: ScriptOutput,
        platforms: list[str],
        include_growth: bool = False,
        feedback: str = "",
    ) -> SocialPackageOutput:
        system_prompt = (
            "You are a team of Social Platform & Growth Experts (YouTube, Instagram, TikTok, Growth). "
            "Score how well the episode fits each requested platform and generate tailored titles, hooks, captions, and hashtags."
        )
        user_prompt = (
            f"Requested platforms: {', '.join(platforms)}\n"
            f"Include publishing/growth strategy: {include_growth}\n"
            f"Script JSON:\n{script.model_dump_json(indent=2)}\n"
        )
        if feedback:
            user_prompt += f"Social feedback: {feedback}\n"
        return llm.generate_structured(system_prompt, user_prompt, SocialPackageOutput)
