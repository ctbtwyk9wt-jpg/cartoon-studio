"""Liveness, readiness, and dependency health endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Response

from app import db
from app.config import find_binary, get_settings
from app.services.ollama_writer import check_ollama_status
from app.services.subtitles import is_whisper_available

router = APIRouter(tags=["health"])


@router.get("/health")
def liveness() -> dict[str, str]:
    """Process liveness probe. Does not check downstream dependencies."""
    return {"status": "ok"}


@router.get("/ready")
def readiness(response: Response) -> dict[str, Any]:
    """Readiness probe. Fails when the database cannot be reached."""
    db_ok = db.ping_database()
    payload = {
        "status": "ready" if db_ok else "not_ready",
        "database": db_ok,
    }
    if not db_ok:
        response.status_code = 503
    return payload


@router.get("/api/health")
def api_health() -> dict[str, Any]:
    """Studio UI health payload covering FFmpeg, LLM, Whisper, and database."""
    settings = get_settings()
    ollama = check_ollama_status()
    return {
        "ffmpeg": bool(find_binary("ffmpeg") and find_binary("ffprobe")),
        "ollama_running": ollama["running"],
        "ollama_model_ready": ollama["model_ready"],
        "ollama_model": settings.ollama_model,
        "whisper_available": is_whisper_available(),
        "database": db.ping_database(),
    }
