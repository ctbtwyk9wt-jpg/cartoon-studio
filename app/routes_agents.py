"""FastAPI endpoints & dark-mode Creative Crew Workspace (/agents) for Cartoon Studio."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from fastapi.responses import HTMLResponse, JSONResponse

from app.services.agents.llm_client import get_llm_status
from app.services.agents.orchestrator import default_orchestrator
from app.services.animatic import generate_animatic_assets_for_project
from app.services.agents.schemas import (
    AUTOMATION_PRESETS,
    AgentChatRequest,
    AgentChatResponse,
    AgentCustomizeRequest,
    AgentProfile,
    AgentRunRequest,
    AgentRunState,
    AutomationPreset,
    CheckpointApprovalRequest,
)

router = APIRouter(tags=["AI Agents"])

AGENTS_HTML_PATH = Path(__file__).resolve().parent / "static" / "agents.html"


@router.get("/agents", response_class=HTMLResponse, include_in_schema=False)
def agents_studio_page() -> HTMLResponse:
    """Serve the dark-mode AI Creative Crew Workspace UI."""
    if not AGENTS_HTML_PATH.exists():
        raise HTTPException(status_code=404, detail="agents.html UI not found")
    return HTMLResponse(AGENTS_HTML_PATH.read_text(encoding="utf-8"))


@router.get("/api/agents/team", response_model=list[AgentProfile])
def get_agent_team() -> list[AgentProfile]:
    """Return the Showrunner orchestrator and full specialist crew (with any custom edits)."""
    return default_orchestrator.list_profiles()


@router.patch("/api/agents/team/{agent_id}", response_model=AgentProfile)
def customize_agent(agent_id: str, req: AgentCustomizeRequest) -> AgentProfile:
    """Customize a specialist's name, description, or system persona."""
    try:
        return default_orchestrator.customize_profile(agent_id, req)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/agents/team/{agent_id}/reset", response_model=AgentProfile)
def reset_agent(agent_id: str) -> AgentProfile:
    """Restore a specialist to its default persona."""
    try:
        return default_orchestrator.reset_profile(agent_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/api/agents/automations", response_model=list[AutomationPreset])
def list_automations() -> list[AutomationPreset]:
    """Return 1-click multi-agent automation presets."""
    return AUTOMATION_PRESETS


@router.post("/api/agents/chat", response_model=AgentChatResponse)
def chat_with_agents(req: AgentChatRequest) -> AgentChatResponse:
    """Chat 1-on-1 or in a group chat with specialists (supports /plan, /hook, /fix-prompts, /edit-preset)."""
    try:
        return default_orchestrator.chat_with_agents(req)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Ollama chat failed: {exc}") from exc


@router.post("/api/agents/projects/{project_id}/run", response_model=AgentRunState)
def run_agent_pipeline(project_id: str, req: AgentRunRequest) -> AgentRunState:
    """Start the structured multi-agent production pipeline for a project."""
    try:
        return default_orchestrator.start_run(project_id, req)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/api/agents/runs/{run_id}", response_model=AgentRunState)
def get_agent_run(run_id: str) -> AgentRunState:
    """Inspect current pipeline status, agent logs, and generated artifacts."""
    state = default_orchestrator.get_run(run_id)
    if not state:
        raise HTTPException(status_code=404, detail=f"Run not found: {run_id}")
    return state


@router.post("/api/agents/runs/{run_id}/approve", response_model=AgentRunState)
def approve_or_revise_checkpoint(run_id: str, req: CheckpointApprovalRequest) -> AgentRunState:
    """Approve a paused checkpoint or request a specialist revision with feedback."""
    try:
        return default_orchestrator.handle_checkpoint(run_id, req)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/manifest.json", include_in_schema=False)
def pwa_manifest() -> JSONResponse:
    """PWA manifest so Cartoon Studio AI Workspace can be installed on mobile phones."""
    return JSONResponse(
        {
            "name": "Cartoon Studio AI",
            "short_name": "CartoonAI",
            "start_url": "/agents",
            "display": "standalone",
            "background_color": "#0f0f11",
            "theme_color": "#0f0f11",
            "description": "Multi-agent AI cartoon production workspace.",
        }
    )


@router.get("/api/agents/provider")
def get_active_llm_provider() -> dict[str, str]:
    """Return active LLM backend mode (cloud vs local) and model name without exposing secrets."""
    return get_llm_status(default_orchestrator.llm)


class AutoAssetsRequest(BaseModel):
    voice: str = "auto"
    overwrite: bool = False
    use_ai_images: bool = True
    use_tts: bool = True


@router.post("/api/agents/projects/{project_id}/auto-assets")
def generate_project_auto_assets(project_id: str, req: AutoAssetsRequest) -> dict:
    """Auto-generate illustrated Ken Burns MP4 clips + free edge-tts voiceovers for all scenes."""
    try:
        return generate_animatic_assets_for_project(
            project_id=project_id,
            voice=req.voice,
            overwrite=req.overwrite,
            use_ai_images=req.use_ai_images,
            use_tts=req.use_tts,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Auto-animatic failed: {exc}") from exc
