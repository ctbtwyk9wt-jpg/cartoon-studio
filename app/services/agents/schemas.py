"""Pydantic v2 schemas & full Talent Pool catalog for Cartoon Studio AI Agents."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

AgentStage = Literal[
    "script_writer",
    "director",
    "visual_designer",
    "video_creator",
    "video_editor",
    "subtitle_expert",
    "musician",
    "social_packager",
]

RunStatus = Literal[
    "pending",
    "running",
    "awaiting_approval",
    "completed",
    "failed",
]


class AgentProfile(BaseModel):
    id: str
    name: str
    role: str
    badge: str
    color: str
    category: Literal["core", "audio_subtitles", "growth_social"]
    default_selected: bool = True
    description: str


AGENT_TEAM_CATALOG: list[AgentProfile] = [
    AgentProfile(
        id="pmo",
        name="PMO",
        role="Orchestrator",
        badge="PMO",
        color="#2563eb",
        category="core",
        default_selected=True,
        description="Coordinates the episode pipeline, assembles specialists from the talent pool, and manages review checkpoints.",
    ),
    AgentProfile(
        id="script_writer",
        name="Drama script writer",
        role="Screenwriter",
        badge="Screenwriter",
        color="#ea580c",
        category="core",
        default_selected=True,
        description="Starting point for short-film projects. Turns project goals and characters into a complete script.",
    ),
    AgentProfile(
        id="director",
        name="Drama director",
        role="Director",
        badge="Director",
        color="#0284c7",
        category="core",
        default_selected=True,
        description="Breaks the script into an executable storyboard list (global visual specs, camera framing, pacing).",
    ),
    AgentProfile(
        id="visual_designer",
        name="Drama visual designer",
        role="Visuals",
        badge="Visuals",
        color="#65a30d",
        category="core",
        default_selected=True,
        description="Generates consistent keyframe image prompts from the director's storyboard using the Character Library.",
    ),
    AgentProfile(
        id="video_creator",
        name="Drama video creator",
        role="Visuals",
        badge="Visuals",
        color="#0284c7",
        category="core",
        default_selected=True,
        description="Generates dynamic video prompts for R2V (reference-to-video) from the director's storyboard.",
    ),
    AgentProfile(
        id="video_editor",
        name="Video editor",
        role="Visuals",
        badge="Visuals",
        color="#9333ea",
        category="core",
        default_selected=True,
        description="Creates an editable FFmpeg timeline base project from video clips, supporting join, trim, transitions, and LUTs.",
    ),
    AgentProfile(
        id="subtitle_expert",
        name="Subtitle Expert",
        role="Subtitles",
        badge="Subtitles",
        color="#0d9488",
        category="audio_subtitles",
        default_selected=True,
        description="Generates styled ASS subtitle plans and hook captions synced with faster-whisper audio timestamps.",
    ),
    AgentProfile(
        id="musician",
        name="Musician",
        role="Voiceover",
        badge="Voiceover",
        color="#eab308",
        category="audio_subtitles",
        default_selected=True,
        description="Short-video BGM, sound mood, audio ducking, and SFX cue designer for cartoon episodes.",
    ),
    AgentProfile(
        id="youtube_expert",
        name="Youtube Expert",
        role="Social Platform Expert",
        badge="Social Platform Expert",
        color="#dc2626",
        category="growth_social",
        default_selected=True,
        description="YouTube & Shorts specialist. Scores content fit and crafts titles, descriptions, hooks, and tags.",
    ),
    AgentProfile(
        id="instagram_expert",
        name="Instagram Expert",
        role="Social Platform Expert",
        badge="Social Platform Expert",
        color="#ca8a04",
        category="growth_social",
        default_selected=False,
        description="Instagram Reels specialist. Scores content fit and adapts opening hooks, captions, and hashtags.",
    ),
    AgentProfile(
        id="tiktok_expert",
        name="Tiktok Expert",
        role="Social Platform Expert",
        badge="Social Platform Expert",
        color="#16a34a",
        category="growth_social",
        default_selected=False,
        description="TikTok specialist. Scores viral retention hooks and adapts pacing and captions for For You feed.",
    ),
    AgentProfile(
        id="growth_expert",
        name="Growth expert",
        role="Growth Expert",
        badge="Growth Expert",
        color="#2563eb",
        category="growth_social",
        default_selected=False,
        description="Audience growth & publishing strategist. Recommends publish timing, channel mix, and A/B hook tests.",
    ),
]


# ---------- Structured Agent Outputs ----------


class ScriptBeat(BaseModel):
    scene_number: int = Field(ge=1)
    character_name: str = ""
    action: str
    dialogue: str = ""
    emotion: str = "neutral"


class ScriptOutput(BaseModel):
    logline: str
    tone: str = "energetic"
    beats: list[ScriptBeat] = Field(min_length=1)


class StoryboardShot(BaseModel):
    scene_number: int = Field(ge=1)
    character_name: str = ""
    camera_shot: str = "medium shot"
    setting: str = ""
    lighting: str = "cinematic soft light"
    dialogue: str = ""
    duration_sec: float = Field(default=4.0, ge=1.0, le=30.0)


class DirectorOutput(BaseModel):
    global_visual_style: str
    shots: list[StoryboardShot] = Field(min_length=1)


class VisualPromptItem(BaseModel):
    scene_number: int = Field(ge=1)
    image_prompt: str


class VisualDesignerOutput(BaseModel):
    style_anchor: str
    prompts: list[VisualPromptItem] = Field(min_length=1)


class MotionPromptItem(BaseModel):
    scene_number: int = Field(ge=1)
    motion_prompt: str


class VideoCreatorOutput(BaseModel):
    prompts: list[MotionPromptItem] = Field(min_length=1)


class SceneEditSpec(BaseModel):
    scene_number: int = Field(ge=1)
    trim_start: float = Field(default=0.0, ge=0.0)
    trim_end: float = Field(default=0.0, ge=0.0)
    sfx_note: str = ""


class VideoEditorOutput(BaseModel):
    transition_type: str = "fade"
    transition_duration: float = Field(default=0.4, ge=0.0, le=2.0)
    color_preset: str = "none"
    music_ducking: bool = True
    subtitles_enabled: bool = True
    summary: str = ""
    scene_edits: list[SceneEditSpec] = Field(default_factory=list)


class SubtitlePlanOutput(BaseModel):
    subtitle_mode: str = "auto"
    font_style: str = "bold_centered"
    highlight_keywords: list[str] = Field(default_factory=list)
    opening_hook_caption: str = ""


class MusicianOutput(BaseModel):
    bgm_genre: str = "upbeat playful synth"
    bpm: int = Field(default=115, ge=50, le=200)
    music_volume: float = Field(default=0.18, ge=0.0, le=1.0)
    music_ducking: bool = True
    sfx_cues: list[str] = Field(default_factory=list)


class SocialPackItem(BaseModel):
    platform: str
    fit_score: int = Field(default=85, ge=1, le=100)
    title: str
    hook: str
    caption: str
    hashtags: list[str] = Field(default_factory=list)


class SocialPackageOutput(BaseModel):
    platforms: list[SocialPackItem] = Field(default_factory=list)
    publish_recommendation: str = ""


# ---------- Pipeline Run & API Contracts ----------


class AgentLogEntry(BaseModel):
    agent_id: str
    agent_name: str
    stage: str
    message: str
    timestamp: str


class AgentRunRequest(BaseModel):
    goal: str = Field(default="", description="Episode goal or idea override")
    num_scenes: int = Field(default=4, ge=1, le=20)
    style_note: str = Field(default="3D animated cartoon, expressive lighting")
    character_ids: list[str] = Field(default_factory=list)
    selected_agents: list[str] = Field(
        default_factory=lambda: [
            "script_writer",
            "director",
            "visual_designer",
            "video_creator",
            "video_editor",
            "subtitle_expert",
            "musician",
            "youtube_expert",
        ],
        description="Specialist IDs chosen from the talent pool.",
    )
    pause_at_checkpoints: bool = Field(
        default=False,
        description="Pause after script and storyboard stages for human-in-the-loop approval.",
    )
    apply_to_project: bool = Field(
        default=True,
        description="Write generated scenes and Video Editor settings back into the project DB.",
    )


class CheckpointApprovalRequest(BaseModel):
    approved: bool = True
    feedback: str = Field(
        default="",
        description="Optional revision notes if approved=False, or guidance for the next specialist.",
    )


class AgentRunState(BaseModel):
    run_id: str
    project_id: str
    status: RunStatus = "pending"
    current_stage: AgentStage | None = None
    next_stage: AgentStage | None = None
    pause_at_checkpoints: bool = False
    apply_to_project: bool = True
    goal: str = ""
    num_scenes: int = 4
    style_note: str = ""
    selected_agents: list[str] = Field(default_factory=list)
    selected_characters: list[dict] = Field(default_factory=list)
    active_stages: list[AgentStage] = Field(default_factory=list)
    completed_stages: list[AgentStage] = Field(default_factory=list)
    logs: list[AgentLogEntry] = Field(default_factory=list)
    script: ScriptOutput | None = None
    storyboard: DirectorOutput | None = None
    visuals: VisualDesignerOutput | None = None
    motions: VideoCreatorOutput | None = None
    editor_plan: VideoEditorOutput | None = None
    subtitle_plan: SubtitlePlanOutput | None = None
    music_plan: MusicianOutput | None = None
    social_package: SocialPackageOutput | None = None
    synced_scene_count: int = 0
    error: str | None = None
