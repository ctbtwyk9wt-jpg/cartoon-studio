"""Pydantic request validation for studio and agent APIs."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.routes_studio import CharacterCreate, ProjectCreate, ProjectUpdate, ReorderRequest, SceneUpdate
from app.services.agents.schemas import AgentChatRequest, AgentRunRequest, ScriptBeat


def test_character_create_requires_name_and_prompt():
    with pytest.raises(ValidationError):
        CharacterCreate(name="", visual_prompt="fox")
    with pytest.raises(ValidationError):
        CharacterCreate(name="Fox", visual_prompt="")


def test_project_format_is_restricted():
    ProjectCreate(title="Ok", format="shorts")
    with pytest.raises(ValidationError):
        ProjectCreate(title="Bad", format="imax")


def test_project_update_rejects_out_of_range_volume():
    with pytest.raises(ValidationError):
        ProjectUpdate(music_volume=1.5)


def test_scene_update_rejects_negative_trim():
    with pytest.raises(ValidationError):
        SceneUpdate(trim_start=-0.1)


def test_reorder_rejects_duplicate_ids():
    with pytest.raises(ValidationError):
        ReorderRequest(scene_ids=["a", "a"])


def test_agent_chat_requires_message_and_agents():
    with pytest.raises(ValidationError):
        AgentChatRequest(agent_ids=[], message="hello")
    with pytest.raises(ValidationError):
        AgentChatRequest(agent_ids=["story_architect"], message="")


def test_agent_run_scene_bounds():
    with pytest.raises(ValidationError):
        AgentRunRequest(num_scenes=0)
    with pytest.raises(ValidationError):
        AgentRunRequest(num_scenes=21)


def test_script_beat_requires_positive_scene_number():
    with pytest.raises(ValidationError):
        ScriptBeat(scene_number=0, action="walk")
