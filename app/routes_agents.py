"""FastAPI endpoints & dark-mode Agent Team Studio UI for Cartoon Studio."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse

from app.services.agents.orchestrator import default_orchestrator
from app.services.agents.schemas import (
    AGENT_TEAM_CATALOG,
    AgentProfile,
    AgentRunRequest,
    AgentRunState,
    CheckpointApprovalRequest,
)

router = APIRouter(tags=["AI Agents"])

AGENTS_HTML_PATH = Path(__file__).resolve().parent / "static" / "agents.html"


@router.get("/agents", response_class=HTMLResponse, include_in_schema=False)
def agents_studio_page() -> HTMLResponse:
    """Serve the dark-mode AI Agent Team Talent Pool UI."""
    if not AGENTS_HTML_PATH.exists():
        raise HTTPException(status_code=404, detail="agents.html UI not found")
    return HTMLResponse(AGENTS_HTML_PATH.read_text(encoding="utf-8"))


@router.get("/api/agents/team", response_model=list[AgentProfile])
def get_agent_team() -> list[AgentProfile]:
    """Return the PMO orchestrator and full specialist talent pool."""
    return AGENT_TEAM_CATALOG


@router.post("/api/agents/projects/{project_id}/run", response_model=AgentRunState)
def run_agent_pipeline(project_id: str, req: AgentRunRequest) -> AgentRunState:
    """Start the multi-agent production pipeline for a project."""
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
