"""Pydantic v2 schemas & original Cartoon Studio AI crew catalog (pipeline, chat, automations, customize)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

AgentStage = Literal[
    "story_architect",
    "storyboard_lead",
    "art_stylist",
    "motion_engineer",
    "timeline_assembler",
    "caption_stylist",
    "sound_designer",
    "distribution_pack",
]

RunStatus = Literal[
    "pending",
    "running",
    "awaiting_approval",
    "completed",
    "failed",
]

AgentCategory = Literal[
    "story_direction",
    "visual_craft",
    "audio_captions",
    "distribution",
    "strategy",
]


class AgentProfile(BaseModel):
    id: str
    name: str
    role: str
    badge: str
    color: str
    icon: str
    category: AgentCategory
    is_core: bool = False
    default_selected: bool = True
    system_persona: str
    description: str


AGENT_TEAM_CATALOG: list[AgentProfile] = [
    AgentProfile(
        id="showrunner",
        name="Showrunner",
        role="Lead Producer",
        badge="Producer",
        color="#2563eb",
        icon="clapper",
        category="story_direction",
        is_core=True,
        default_selected=True,
        system_persona=(
            "You are the Showrunner of Cartoon Studio. You coordinate creative direction, "
            "keep episode pacing tight, and synthesize advice across specialists."
        ),
        description="Leads episode production, coordinates the creative crew, and manages review checkpoints.",
    ),
    AgentProfile(
        id="story_architect",
        name="Story Architect",
        role="Script & Plot",
        badge="Writing",
        color="#ea580c",
        icon="quill",
        category="story_direction",
        is_core=True,
        default_selected=True,
        system_persona=(
            "You are the Story Architect in Cartoon Studio. You craft punchy animated episode scripts, "
            "comedic timing, character arcs, and natural dialogue."
        ),
        description="Turns raw episode ideas and library characters into structured beats, arcs, and sharp dialogue.",
    ),
    AgentProfile(
        id="storyboard_lead",
        name="Storyboard Lead",
        role="Shot Direction",
        badge="Direction",
        color="#0284c7",
        icon="camera",
        category="story_direction",
        is_core=True,
        default_selected=True,
        system_persona=(
            "You are the Storyboard Lead in Cartoon Studio. You translate scripts into concrete shots: "
            "camera angles, framing, lighting, transitions, and beat durations."
        ),
        description="Breaks scripts into shot-by-shot storyboards with framing, lighting mood, and scene timing.",
    ),
    AgentProfile(
        id="art_stylist",
        name="Art & Keyframe Stylist",
        role="Visual Consistency",
        badge="Visual Craft",
        color="#65a30d",
        icon="palette",
        category="visual_craft",
        is_core=True,
        default_selected=True,
        system_persona=(
            "You are the Art & Keyframe Stylist in Cartoon Studio. You write rich, consistent image prompts "
            "that preserve character outfits, proportions, and palette across every frame."
        ),
        description="Crafts consistent keyframe prompts anchored to your Character Library visual specs.",
    ),
    AgentProfile(
        id="motion_engineer",
        name="Motion Prompt Engineer",
        role="I2V / R2V Motion",
        badge="Animation",
        color="#0891b2",
        icon="motion",
        category="visual_craft",
        is_core=True,
        default_selected=True,
        system_persona=(
            "You are the Motion Prompt Engineer in Cartoon Studio. You write clean camera and character "
            "movement prompts for reference-to-video models like Syntx AI, Kling, or Runway."
        ),
        description="Designs camera movement, character gestures, and dynamic motion prompts for video generation.",
    ),
    AgentProfile(
        id="timeline_assembler",
        name="Timeline Assembler",
        role="FFmpeg Editing",
        badge="Editing",
        color="#9333ea",
        icon="scissors",
        category="visual_craft",
        is_core=True,
        default_selected=True,
        system_persona=(
            "You are the Timeline Assembler in Cartoon Studio. You advise on FFmpeg cuts, trim timing, "
            "xfade transitions, LUT color presets, and pacing."
        ),
        description="Configures FFmpeg timeline presets: clip trims, xfade transitions, color LUTs, and assembly.",
    ),
    AgentProfile(
        id="caption_stylist",
        name="Caption Stylist",
        role="ASS Subtitles",
        badge="Captions",
        color="#0d9488",
        icon="captions",
        category="audio_captions",
        is_core=False,
        default_selected=True,
        system_persona=(
            "You are the Caption Stylist in Cartoon Studio. You optimize faster-whisper subtitles, "
            "ASS styling, keyword emphasis, and readable on-screen hooks."
        ),
        description="Plans kinetic ASS subtitles, keyword highlights, and opening hooks synced with faster-whisper.",
    ),
    AgentProfile(
        id="sound_designer",
        name="Sound & BGM Designer",
        role="Audio & SFX",
        badge="Audio",
        color="#eab308",
        icon="music",
        category="audio_captions",
        is_core=False,
        default_selected=True,
        system_persona=(
            "You are the Sound & BGM Designer in Cartoon Studio. You design background music moods, "
            "BPM, sidechain ducking levels, and cartoon SFX placement."
        ),
        description="Designs background music mood, BPM, voice ducking balance, and punchy cartoon SFX cues.",
    ),
    AgentProfile(
        id="shorts_packager",
        name="Shorts Packaging Lead",
        role="YouTube Format",
        badge="Distribution",
        color="#dc2626",
        icon="play",
        category="distribution",
        is_core=False,
        default_selected=True,
        system_persona=(
            "You are the Shorts Packaging Lead in Cartoon Studio. You score episode fit for YouTube Shorts "
            "and write high-CTR titles, hooks, descriptions, and tags."
        ),
        description="Adapts titles, first-3-second hooks, and metadata specifically for YouTube Shorts & long-form.",
    ),
    AgentProfile(
        id="reels_specialist",
        name="Reels Hook Specialist",
        role="Instagram Format",
        badge="Distribution",
        color="#d97706",
        icon="spark",
        category="distribution",
        is_core=False,
        default_selected=True,
        system_persona=(
            "You are the Reels Hook Specialist in Cartoon Studio. You optimize visual hooks, "
            "loopable endings, captions, and hashtags for Instagram Reels."
        ),
        description="Polishes visual opening hooks, loopable endings, and shareable captions for Instagram Reels.",
    ),
    AgentProfile(
        id="retention_coach",
        name="Feed Retention Coach",
        role="Short-Feed Pacing",
        badge="Distribution",
        color="#16a34a",
        icon="bolt",
        category="distribution",
        is_core=False,
        default_selected=True,
        system_persona=(
            "You are the Feed Retention Coach in Cartoon Studio. You tighten 1-second pattern interrupts, "
            "comment triggers, and fast pacing for vertical social feeds."
        ),
        description="Sharpens pattern interrupts, pacing rhythm, and comment triggers for vertical video feeds.",
    ),
    AgentProfile(
        id="launch_strategist",
        name="Launch Strategist",
        role="Channel Growth",
        badge="Strategy",
        color="#3b82f6",
        icon="chart",
        category="strategy",
        is_core=False,
        default_selected=True,
        system_persona=(
            "You are the Launch Strategist in Cartoon Studio. You plan episode series cadence, "
            "cross-posting schedules, and A/B hook experiments."
        ),
        description="Builds release schedules, cross-channel rollout plans, and A/B hook testing ideas.",
    ),
]

AGENT_MAP: dict[str, AgentProfile] = {a.id: a for a in AGENT_TEAM_CATALOG}


class AutomationPreset(BaseModel):
    id: str
    title: str
    subtitle: str
    num_scenes: int
    pause_at_checkpoints: bool
    selected_agents: list[str]


AUTOMATION_PRESETS: list[AutomationPreset] = [
    AutomationPreset(
        id="shorts_express",
        title="Shorts Express (1-Click)",
        subtitle="Fast 4-scene vertical episode with Story, Visuals, FFmpeg timeline, Captions, BGM, and Shorts metadata.",
        num_scenes=4,
        pause_at_checkpoints=False,
        selected_agents=[
            "story_architect",
            "storyboard_lead",
            "art_stylist",
            "motion_engineer",
            "timeline_assembler",
            "caption_stylist",
            "sound_designer",
            "shorts_packager",
        ],
    ),
    AutomationPreset(
        id="director_cut_review",
        title="Director's Cut with Checkpoints",
        subtitle="6-scene episode pausing after Script and Storyboard so you can approve or request revisions.",
        num_scenes=6,
        pause_at_checkpoints=True,
        selected_agents=[
            "story_architect",
            "storyboard_lead",
            "art_stylist",
            "motion_engineer",
            "timeline_assembler",
        ],
    ),
    AutomationPreset(
        id="multi_platform_launch",
        title="Multi-Platform Viral Pack",
        subtitle="Full crew run packaging hooks and captions simultaneously for Shorts, Reels, Vertical Feed, and Strategy.",
        num_scenes=5,
        pause_at_checkpoints=False,
        selected_agents=[a.id for a in AGENT_TEAM_CATALOG if a.id != "showrunner"],
    ),
]


SLASH_COMMANDS: dict[str, str] = {
    "/plan": "First propose a concise, numbered episode plan (beats, pacing, visual tone) before writing detailed prompts.",
    "/hook": "Generate 5 scroll-stopping opening hooks for the first 3 seconds of the episode, ranked by retention impact.",
    "/fix-prompts": "Audit our character visual specs and rewrite scene prompts so outfits, colors, and proportions stay 100% consistent.",
    "/edit-preset": "Recommend concrete FFmpeg assembly settings: xfade transition, transition_duration, color_preset, music_ducking, and trim cues.",
}


class AgentCustomizeRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=60)
    system_persona: str | None = Field(default=None, min_length=10, max_length=2000)
    description: str | None = Field(default=None, min_length=5, max_length=300)


# ---------- Structured Pipeline Outputs ----------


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


# ---------- Pipeline Run & Chat Contracts ----------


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
        default_factory=lambda: [a.id for a in AGENT_TEAM_CATALOG if a.id != "showrunner"],
        description="Specialist IDs chosen from the crew.",
    )
    pause_at_checkpoints: bool = Field(
        default=False,
        description="Pause after story and storyboard stages for human-in-the-loop approval.",
    )
    apply_to_project: bool = Field(
        default=True,
        description="Write generated scenes and timeline settings back into the project DB.",
    )


class CheckpointApprovalRequest(BaseModel):
    approved: bool = True
    feedback: str = Field(default="", description="Optional revision notes or guidance.")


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


class ChatHistoryItem(BaseModel):
    role: Literal["user", "assistant"]
    agent_id: str | None = None
    agent_name: str | None = None
    content: str


class AgentChatRequest(BaseModel):
    agent_ids: list[str] = Field(min_length=1, max_length=6)
    message: str = Field(min_length=1, max_length=4000)
    project_id: str | None = None
    history: list[ChatHistoryItem] = Field(default_factory=list)


class AgentChatReply(BaseModel):
    agent_id: str
    agent_name: str
    badge: str
    color: str
    content: str
    timestamp: str


class AgentChatResponse(BaseModel):
    mode: Literal["direct", "group"]
    command_used: str | None = None
    replies: list[AgentChatReply]
