"""PMO Orchestrator coordinating the talent pool, checkpoints, and DB sync."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from app import db
from app.services.agents.llm_client import LLMClient, OllamaJSONClient
from app.services.agents.schemas import (
    AgentLogEntry,
    AgentRunRequest,
    AgentRunState,
    AgentStage,
    CheckpointApprovalRequest,
)
from app.services.agents.specialists import (
    DirectorAgent,
    MusicianAgent,
    ScriptWriterAgent,
    SocialPackagerAgent,
    SubtitleExpertAgent,
    VideoCreatorAgent,
    VideoEditorAgent,
    VisualDesignerAgent,
)

CORE_STAGES: list[AgentStage] = [
    "script_writer",
    "director",
    "visual_designer",
    "video_creator",
    "video_editor",
]

SOCIAL_IDS = {"youtube_expert", "instagram_expert", "tiktok_expert", "growth_expert"}
CHECKPOINT_STAGES: set[AgentStage] = {"script_writer", "director"}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class PMOOrchestrator:
    """Coordinates multi-agent episode generation with talent pool selection and checkpoints."""

    def __init__(self, llm: LLMClient | None = None) -> None:
        self.llm: LLMClient = llm or OllamaJSONClient()
        self._runs: dict[str, AgentRunState] = {}
        self._script_writer = ScriptWriterAgent()
        self._director = DirectorAgent()
        self._visual_designer = VisualDesignerAgent()
        self._video_creator = VideoCreatorAgent()
        self._video_editor = VideoEditorAgent()
        self._subtitle_expert = SubtitleExpertAgent()
        self._musician = MusicianAgent()
        self._social_packager = SocialPackagerAgent()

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
        return self._runs.get(run_id)

    def list_runs(self, project_id: str | None = None) -> list[AgentRunState]:
        runs = list(self._runs.values())
        if project_id:
            return [r for r in runs if r.project_id == project_id]
        return runs

    def _build_stage_plan(self, selected_agents: list[str]) -> list[AgentStage]:
        selected = set(selected_agents)
        plan: list[AgentStage] = list(CORE_STAGES)
        if "subtitle_expert" in selected:
            plan.append("subtitle_expert")
        if "musician" in selected:
            plan.append("musician")
        if selected.intersection(SOCIAL_IDS):
            plan.append("social_packager")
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
        self._runs[state.run_id] = state
        self._log(
            state,
            "pmo",
            "PMO",
            "init",
            f"Locked in: {req.num_scenes}-scene episode for '{project['title']}' with "
            f"{len(active_stages)} active stages. Assembling specialists from the talent pool.",
        )

        return self._advance(state)

    def handle_checkpoint(self, run_id: str, req: CheckpointApprovalRequest) -> AgentRunState:
        state = self._runs.get(run_id)
        if not state:
            raise KeyError(f"Run not found: {run_id}")
        if state.status != "awaiting_approval":
            raise ValueError(f"Run {run_id} is not awaiting approval (status={state.status}).")

        if req.approved:
            self._log(
                state,
                "pmo",
                "PMO",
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
            "pmo",
            "PMO",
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
                        "pmo",
                        "PMO",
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
                "pmo",
                "PMO",
                "complete",
                f"Pipeline complete. Synced {state.synced_scene_count} scenes and timeline settings to project.",
            )
            return state
        except Exception as exc:
            state.status = "failed"
            state.error = str(exc)
            self._log(state, "pmo", "PMO", "error", f"Pipeline failed: {exc}")
            return state

    def _execute_stage(self, state: AgentRunState, stage: AgentStage, feedback: str = "") -> None:
        if stage == "script_writer":
            out = self._script_writer.run(
                self.llm,
                goal=state.goal,
                num_scenes=state.num_scenes,
                characters=state.selected_characters,
                feedback=feedback,
            )
            state.script = out
            self._log(
                state,
                self._script_writer.agent_id,
                self._script_writer.agent_name,
                stage,
                f"Drafted script ({len(out.beats)} beats): {out.logline}",
            )
        elif stage == "director":
            assert state.script is not None
            out = self._director.run(self.llm, state.script, state.style_note, feedback=feedback)
            state.storyboard = out
            self._log(
                state,
                self._director.agent_id,
                self._director.agent_name,
                stage,
                f"Created storyboard ({len(out.shots)} shots). Style: {out.global_visual_style}",
            )
        elif stage == "visual_designer":
            assert state.storyboard is not None
            out = self._visual_designer.run(
                self.llm, state.storyboard, state.selected_characters, feedback=feedback
            )
            state.visuals = out
            self._log(
                state,
                self._visual_designer.agent_id,
                self._visual_designer.agent_name,
                stage,
                f"Generated {len(out.prompts)} consistent keyframe image prompts.",
            )
        elif stage == "video_creator":
            assert state.storyboard is not None and state.visuals is not None
            out = self._video_creator.run(self.llm, state.storyboard, state.visuals, feedback=feedback)
            state.motions = out
            self._log(
                state,
                self._video_creator.agent_id,
                self._video_creator.agent_name,
                stage,
                f"Generated {len(out.prompts)} R2V motion prompts.",
            )
        elif stage == "video_editor":
            assert state.storyboard is not None
            out = self._video_editor.run(self.llm, state.storyboard, feedback=feedback)
            state.editor_plan = out
            self._log(
                state,
                self._video_editor.agent_id,
                self._video_editor.agent_name,
                stage,
                f"Prepared FFmpeg timeline: transition={out.transition_type}, "
                f"color={out.color_preset}, ducking={out.music_ducking}.",
            )
        elif stage == "subtitle_expert":
            assert state.script is not None
            out = self._subtitle_expert.run(self.llm, state.script, feedback=feedback)
            state.subtitle_plan = out
            self._log(
                state,
                self._subtitle_expert.agent_id,
                self._subtitle_expert.agent_name,
                stage,
                f"Configured subtitles (mode={out.subtitle_mode}, hook='{out.opening_hook_caption}').",
            )
        elif stage == "musician":
            assert state.script is not None
            out = self._musician.run(self.llm, state.script, feedback=feedback)
            state.music_plan = out
            self._log(
                state,
                self._musician.agent_id,
                self._musician.agent_name,
                stage,
                f"Designed audio brief: {out.bgm_genre} ({out.bpm} BPM, volume={out.music_volume}).",
            )
        elif stage == "social_packager":
            assert state.script is not None
            selected = set(state.selected_agents)
            platforms = []
            if "youtube_expert" in selected:
                platforms.append("YouTube Shorts")
            if "instagram_expert" in selected:
                platforms.append("Instagram Reels")
            if "tiktok_expert" in selected:
                platforms.append("TikTok")
            if not platforms:
                platforms = ["YouTube Shorts"]
            out = self._social_packager.run(
                self.llm,
                state.script,
                platforms=platforms,
                include_growth="growth_expert" in selected,
                feedback=feedback,
            )
            state.social_package = out
            self._log(
                state,
                "youtube_expert" if "youtube_expert" in selected else "growth_expert",
                "Social & Growth Experts",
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


default_orchestrator = PMOOrchestrator()
