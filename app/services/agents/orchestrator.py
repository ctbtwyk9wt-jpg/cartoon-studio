"""Showrunner Orchestrator coordinating pipeline stages, checkpoints, customize, slash-commands, and chat."""

from __future__ import annotations

import threading
import uuid
from datetime import datetime, timezone
from typing import Any

from app import db
from app.services.agents.llm_client import LLMClient, build_llm_client
from app.services.agents.schemas import (
    AGENT_MAP,
    AGENT_TEAM_CATALOG,
    SLASH_COMMANDS,
    AgentChatReply,
    AgentChatRequest,
    AgentChatResponse,
    AgentCustomizeRequest,
    AgentLogEntry,
    AgentProfile,
    AgentRunRequest,
    AgentRunState,
    AgentStage,
    CheckpointApprovalRequest,
)
from app.services.agents.specialists import (
    ArtStylistAgent,
    CaptionStylistAgent,
    DistributionPackAgent,
    MotionEngineerAgent,
    SoundDesignerAgent,
    StoryArchitectAgent,
    StoryboardLeadAgent,
    TimelineAssemblerAgent,
)

CORE_STAGES: list[AgentStage] = [
    "story_architect",
    "storyboard_lead",
    "art_stylist",
    "motion_engineer",
    "timeline_assembler",
]

DISTRIBUTION_IDS = {"shorts_packager", "reels_specialist", "retention_coach", "launch_strategist"}
CHECKPOINT_STAGES: set[AgentStage] = {"story_architect", "storyboard_lead"}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class ShowrunnerOrchestrator:
    """Coordinates multi-agent episode generation, checkpoints, persona customization, and chat."""

    def __init__(self, llm: LLMClient | None = None) -> None:
        self.llm: LLMClient = llm or build_llm_client()
        self._runs: dict[str, AgentRunState] = {}
        self._custom_profiles: dict[str, AgentProfile] = {}
        self._lock = threading.RLock()
        self._story_architect = StoryArchitectAgent()
        self._storyboard_lead = StoryboardLeadAgent()
        self._art_stylist = ArtStylistAgent()
        self._motion_engineer = MotionEngineerAgent()
        self._timeline_assembler = TimelineAssemblerAgent()
        self._caption_stylist = CaptionStylistAgent()
        self._sound_designer = SoundDesignerAgent()
        self._distribution_pack = DistributionPackAgent()

    # ---------- Roster & Customization ----------

    def get_profile(self, agent_id: str) -> AgentProfile | None:
        if agent_id in self._custom_profiles:
            return self._custom_profiles[agent_id]
        return AGENT_MAP.get(agent_id)

    def list_profiles(self) -> list[AgentProfile]:
        return [self.get_profile(a.id) or a for a in AGENT_TEAM_CATALOG]

    def customize_profile(self, agent_id: str, req: AgentCustomizeRequest) -> AgentProfile:
        base = self.get_profile(agent_id)
        if not base:
            raise KeyError(f"Unknown agent id: {agent_id}")
        updated = base.model_copy(update={k: v for k, v in req.model_dump(exclude_none=True).items()})
        self._custom_profiles[agent_id] = updated
        return updated

    def reset_profile(self, agent_id: str) -> AgentProfile:
        if agent_id not in AGENT_MAP:
            raise KeyError(f"Unknown agent id: {agent_id}")
        self._custom_profiles.pop(agent_id, None)
        return AGENT_MAP[agent_id]

    def _log(self, state: AgentRunState, agent_id: str, agent_name: str, stage: str, message: str) -> None:
        state.logs.append(
            AgentLogEntry(
                agent_id=agent_id,
                agent_name=agent_name,
                stage=stage,
                message=message,
                timestamp=_utc_now(),
            )
        )

    def get_run(self, run_id: str) -> AgentRunState | None:
        with self._lock:
            return self._runs.get(run_id)

    def list_runs(self, project_id: str | None = None) -> list[AgentRunState]:
        with self._lock:
            runs = list(self._runs.values())
        if project_id:
            return [r for r in runs if r.project_id == project_id]
        return runs

    # ---------- 1-on-1 & Group Chat + Slash Commands ----------

    def _build_project_context(self, project_id: str | None) -> str:
        parts: list[str] = []
        if project_id:
            proj = db.get_project(project_id)
            if proj:
                parts.append(
                    f"Active project: '{proj['title']}' (format={proj['format']}, idea='{proj['idea']}', "
                    f"scenes={len(proj.get('scenes', []))})."
                )
        chars = db.list_characters()
        if chars:
            names = ", ".join(c["name"] for c in chars[:8])
            parts.append(f"Character Library: {names}.")
        return " ".join(parts)

    def _expand_slash_command(self, message: str) -> tuple[str | None, str]:
        stripped = message.strip()
        for cmd, instruction in SLASH_COMMANDS.items():
            if stripped == cmd or stripped.startswith(f"{cmd} "):
                rest = stripped[len(cmd) :].strip()
                expanded = f"[Workflow Command {cmd}] {instruction}"
                if rest:
                    expanded += f"\nUser details: {rest}"
                return cmd, expanded
        return None, stripped

    def chat_with_agents(self, req: AgentChatRequest) -> AgentChatResponse:
        profiles = []
        for aid in req.agent_ids:
            profile = self.get_profile(aid)
            if not profile:
                raise KeyError(f"Unknown agent id: {aid}")
            profiles.append(profile)

        mode = "group" if len(profiles) > 1 else "direct"
        context_note = self._build_project_context(req.project_id)
        team_names = ", ".join(p.name for p in profiles)
        cmd_used, final_user_message = self._expand_slash_command(req.message)

        base_messages: list[dict[str, str]] = []
        for item in req.history[-10:]:
            prefix = f"[{item.agent_name}]: " if item.role == "assistant" and item.agent_name else ""
            base_messages.append({"role": item.role, "content": f"{prefix}{item.content}"})
        base_messages.append({"role": "user", "content": final_user_message})

        replies: list[AgentChatReply] = []
        running_thread = list(base_messages)

        for profile in profiles:
            group_hint = (
                f"You are in a group chat with: {team_names}. "
                "Keep your reply focused on your own specialty (2-4 concise sentences or bullet points) "
                "and build on what teammates already said without repeating them."
                if mode == "group"
                else "Answer concisely and practically in your specialist role."
            )
            system_prompt = (
                f"{profile.system_persona}\n{group_hint}\nRespond in the same language as the user's message."
            )
            if context_note:
                system_prompt += f"\nStudio context: {context_note}"

            content = self.llm.generate_chat(system_prompt, running_thread)
            reply = AgentChatReply(
                agent_id=profile.id,
                agent_name=profile.name,
                badge=profile.badge,
                color=profile.color,
                content=content,
                timestamp=_utc_now(),
            )
            replies.append(reply)
            running_thread.append({"role": "assistant", "content": f"[{profile.name}]: {content}"})

        return AgentChatResponse(mode=mode, command_used=cmd_used, replies=replies)

    # ---------- Structured Multi-Agent Pipeline ----------

    def _build_stage_plan(self, selected_agents: list[str]) -> list[AgentStage]:
        selected = set(selected_agents)
        plan: list[AgentStage] = list(CORE_STAGES)
        if "caption_stylist" in selected:
            plan.append("caption_stylist")
        if "sound_designer" in selected:
            plan.append("sound_designer")
        if selected.intersection(DISTRIBUTION_IDS):
            plan.append("distribution_pack")
        return plan

    def start_run(self, project_id: str, req: AgentRunRequest) -> AgentRunState:
        project = db.get_project(project_id)
        if not project:
            raise KeyError(f"Project not found: {project_id}")

        all_chars = db.list_characters()
        if req.character_ids:
            selected_chars = [c for c in all_chars if c["id"] in set(req.character_ids)]
        else:
            selected_chars = all_chars

        goal = req.goal.strip() or project.get("idea") or project.get("title") or "Animated episode"
        active_stages = self._build_stage_plan(req.selected_agents)

        state = AgentRunState(
            run_id=uuid.uuid4().hex[:12],
            project_id=project_id,
            status="running",
            next_stage=active_stages[0],
            pause_at_checkpoints=req.pause_at_checkpoints,
            apply_to_project=req.apply_to_project,
            goal=goal,
            num_scenes=req.num_scenes,
            style_note=req.style_note,
            selected_agents=req.selected_agents,
            selected_characters=selected_chars,
            active_stages=active_stages,
        )
        with self._lock:
            self._runs[state.run_id] = state
        self._log(
            state,
            "showrunner",
            "Showrunner",
            "init",
            f"Locked in: {req.num_scenes}-scene episode for '{project['title']}' with "
            f"{len(active_stages)} active stages. Crew assembled.",
        )

        return self._advance(state)

    def handle_checkpoint(self, run_id: str, req: CheckpointApprovalRequest) -> AgentRunState:
        with self._lock:
            state = self._runs.get(run_id)
        if not state:
            raise KeyError(f"Run not found: {run_id}")
        if state.status != "awaiting_approval":
            raise ValueError(f"Run {run_id} is not awaiting approval (status={state.status}).")

        if req.approved:
            self._log(
                state,
                "showrunner",
                "Showrunner",
                "checkpoint",
                f"Checkpoint approved. Handing off to '{state.next_stage}'.",
            )
            state.status = "running"
            return self._advance(state, feedback=req.feedback.strip())

        last_stage = state.completed_stages.pop() if state.completed_stages else state.active_stages[0]
        state.next_stage = last_stage
        state.status = "running"
        self._log(
            state,
            "showrunner",
            "Showrunner",
            "checkpoint",
            f"Revision requested for '{last_stage}': {req.feedback.strip() or 'refine output'}.",
        )
        return self._advance(state, feedback=req.feedback.strip())

    def _advance(self, state: AgentRunState, feedback: str = "") -> AgentRunState:
        try:
            while state.next_stage is not None:
                stage = state.next_stage
                state.current_stage = stage
                self._execute_stage(state, stage, feedback=feedback)
                feedback = ""

                if stage not in state.completed_stages:
                    state.completed_stages.append(stage)

                idx = state.active_stages.index(stage)
                state.next_stage = state.active_stages[idx + 1] if idx + 1 < len(state.active_stages) else None

                if state.pause_at_checkpoints and stage in CHECKPOINT_STAGES and state.next_stage is not None:
                    state.status = "awaiting_approval"
                    self._log(
                        state,
                        "showrunner",
                        "Showrunner",
                        "checkpoint",
                        f"Paused at checkpoint after '{stage}'. Review output and approve to continue.",
                    )
                    return state

            if state.apply_to_project:
                self._sync_to_project(state)

            state.current_stage = None
            state.status = "completed"
            self._log(
                state,
                "showrunner",
                "Showrunner",
                "complete",
                f"Pipeline complete. Synced {state.synced_scene_count} scenes and timeline settings to project.",
            )
            return state
        except Exception as exc:
            state.status = "failed"
            state.error = str(exc)
            self._log(state, "showrunner", "Showrunner", "error", f"Pipeline failed: {exc}")
            return state

    def _execute_stage(self, state: AgentRunState, stage: AgentStage, feedback: str = "") -> None:
        if stage == "story_architect":
            out = self._story_architect.run(
                self.llm,
                goal=state.goal,
                num_scenes=state.num_scenes,
                characters=state.selected_characters,
                feedback=feedback,
            )
            state.script = out
            self._log(
                state,
                self._story_architect.agent_id,
                self._story_architect.agent_name,
                stage,
                f"Drafted script ({len(out.beats)} beats): {out.logline}",
            )
        elif stage == "storyboard_lead":
            assert state.script is not None
            out = self._storyboard_lead.run(self.llm, state.script, state.style_note, feedback=feedback)
            state.storyboard = out
            self._log(
                state,
                self._storyboard_lead.agent_id,
                self._storyboard_lead.agent_name,
                stage,
                f"Created storyboard ({len(out.shots)} shots). Style: {out.global_visual_style}",
            )
        elif stage == "art_stylist":
            assert state.storyboard is not None
            out = self._art_stylist.run(self.llm, state.storyboard, state.selected_characters, feedback=feedback)
            state.visuals = out
            self._log(
                state,
                self._art_stylist.agent_id,
                self._art_stylist.agent_name,
                stage,
                f"Generated {len(out.prompts)} consistent keyframe prompts.",
            )
        elif stage == "motion_engineer":
            assert state.storyboard is not None and state.visuals is not None
            out = self._motion_engineer.run(self.llm, state.storyboard, state.visuals, feedback=feedback)
            state.motions = out
            self._log(
                state,
                self._motion_engineer.agent_id,
                self._motion_engineer.agent_name,
                stage,
                f"Generated {len(out.prompts)} R2V motion prompts.",
            )
        elif stage == "timeline_assembler":
            assert state.storyboard is not None
            out = self._timeline_assembler.run(self.llm, state.storyboard, feedback=feedback)
            state.editor_plan = out
            self._log(
                state,
                self._timeline_assembler.agent_id,
                self._timeline_assembler.agent_name,
                stage,
                f"Prepared FFmpeg timeline: transition={out.transition_type}, "
                f"color={out.color_preset}, ducking={out.music_ducking}.",
            )
        elif stage == "caption_stylist":
            assert state.script is not None
            out = self._caption_stylist.run(self.llm, state.script, feedback=feedback)
            state.subtitle_plan = out
            self._log(
                state,
                self._caption_stylist.agent_id,
                self._caption_stylist.agent_name,
                stage,
                f"Configured captions (mode={out.subtitle_mode}, hook='{out.opening_hook_caption}').",
            )
        elif stage == "sound_designer":
            assert state.script is not None
            out = self._sound_designer.run(self.llm, state.script, feedback=feedback)
            state.music_plan = out
            self._log(
                state,
                self._sound_designer.agent_id,
                self._sound_designer.agent_name,
                stage,
                f"Designed audio brief: {out.bgm_genre} ({out.bpm} BPM, volume={out.music_volume}).",
            )
        elif stage == "distribution_pack":
            assert state.script is not None
            selected = set(state.selected_agents)
            platforms = []
            if "shorts_packager" in selected:
                platforms.append("YouTube Shorts")
            if "reels_specialist" in selected:
                platforms.append("Instagram Reels")
            if "retention_coach" in selected:
                platforms.append("Vertical Feed")
            if not platforms:
                platforms = ["YouTube Shorts"]
            out = self._distribution_pack.run(
                self.llm,
                state.script,
                platforms=platforms,
                include_strategy="launch_strategist" in selected,
                feedback=feedback,
            )
            state.social_package = out
            self._log(
                state,
                "shorts_packager",
                "Distribution & Strategy Crew",
                stage,
                f"Packaged metadata & hooks for {len(out.platforms)} platform(s).",
            )

    def _sync_to_project(self, state: AgentRunState) -> None:
        if not state.storyboard:
            return

        image_map = {p.scene_number: p.image_prompt for p in (state.visuals.prompts if state.visuals else [])}
        motion_map = {p.scene_number: p.motion_prompt for p in (state.motions.prompts if state.motions else [])}

        scenes_payload: list[dict[str, Any]] = []
        for shot in state.storyboard.shots:
            scenes_payload.append(
                {
                    "character_name": shot.character_name,
                    "image_prompt": image_map.get(shot.scene_number, f"{shot.camera_shot}, {shot.setting}"),
                    "motion_prompt": motion_map.get(shot.scene_number, f"Smooth {shot.camera_shot} movement"),
                    "dialogue": shot.dialogue,
                }
            )

        saved_scenes = db.replace_project_scenes(state.project_id, scenes_payload)
        state.synced_scene_count = len(saved_scenes)

        project_updates: dict[str, Any] = {}
        if state.editor_plan:
            edit_map = {e.scene_number: e for e in state.editor_plan.scene_edits}
            for idx, saved in enumerate(saved_scenes, start=1):
                spec = edit_map.get(idx)
                if spec and (spec.trim_start > 0 or spec.trim_end > 0):
                    db.update_scene(
                        saved["id"],
                        {"trim_start": spec.trim_start, "trim_end": spec.trim_end},
                    )
            project_updates.update(
                {
                    "transition_type": state.editor_plan.transition_type,
                    "transition_duration": state.editor_plan.transition_duration,
                    "color_preset": state.editor_plan.color_preset,
                    "music_ducking": int(state.editor_plan.music_ducking),
                    "subtitles_enabled": int(state.editor_plan.subtitles_enabled),
                }
            )

        if state.subtitle_plan:
            project_updates["subtitle_mode"] = state.subtitle_plan.subtitle_mode
        if state.music_plan:
            project_updates["music_volume"] = state.music_plan.music_volume
            project_updates["music_ducking"] = int(state.music_plan.music_ducking)

        if project_updates:
            db.update_project(state.project_id, project_updates)


PMOOrchestrator = ShowrunnerOrchestrator
default_orchestrator = ShowrunnerOrchestrator()
