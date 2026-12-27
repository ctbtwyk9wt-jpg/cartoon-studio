"""Studio REST API: characters, projects, scenes, uploads, and rendering."""

from __future__ import annotations

import logging
import re
import shutil
import uuid
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field, field_validator

from app import db
from app.config import STATIC_DIR, get_settings
from app.services.ollama_writer import generate_script
from app.services.renderer import render_project

logger = logging.getLogger("cartoon_studio.studio")
router = APIRouter()

ProjectFormat = Literal["shorts", "landscape", "square"]
SubtitleMode = Literal["auto", "whisper", "dialogue"]
TransitionType = Literal["none", "fade", "dissolve", "wipeleft", "wiperight", "slideleft", "smoothleft"]
ColorPreset = Literal["none", "warm_cartoon", "cinematic", "vibrant", "soft_pastel"]
LogoPosition = Literal["top_right", "top_left", "bottom_right", "bottom_left"]

_SAFE_SUFFIX = re.compile(r"^\.[A-Za-z0-9]{1,8}$")
_MEDIA_TYPES = {
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
    ".mkv": "video/x-matroska",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".aac": "audio/aac",
    ".ogg": "audio/ogg",
}
_SCENE_MEDIA_FIELDS = {
    "video": "video_path",
    "audio": "audio_path",
    "sfx": "sfx_path",
}


class CharacterCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    visual_prompt: str = Field(..., min_length=1, max_length=2000)
    style_tag: str = Field(default="", max_length=400)
    voice_note: str = Field(default="", max_length=300)


class CharacterUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    visual_prompt: str | None = Field(default=None, min_length=1, max_length=2000)
    style_tag: str | None = Field(default=None, max_length=400)
    voice_note: str | None = Field(default=None, max_length=300)


class ProjectCreate(BaseModel):
    title: str = Field(default="Новая серия", max_length=200)
    idea: str = Field(default="", max_length=4000)
    format: ProjectFormat = "shorts"


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    idea: str | None = Field(default=None, max_length=4000)
    format: ProjectFormat | None = None
    music_volume: float | None = Field(default=None, ge=0.0, le=1.0)
    music_ducking: bool | None = None
    subtitles_enabled: bool | None = None
    subtitle_mode: SubtitleMode | None = None
    keep_video_length: bool | None = None
    transition_type: TransitionType | None = None
    transition_duration: float | None = Field(default=None, ge=0.0, le=2.0)
    color_preset: ColorPreset | None = None
    logo_position: LogoPosition | None = None
    logo_opacity: float | None = Field(default=None, ge=0.1, le=1.0)


class ScriptGenerateRequest(BaseModel):
    idea: str = Field(..., min_length=3, max_length=4000)
    character_ids: list[str] = Field(default_factory=list)
    num_scenes: int = Field(default=6, ge=2, le=20)


class SceneCreate(BaseModel):
    character_name: str = Field(default="", max_length=120)
    image_prompt: str = Field(default="", max_length=4000)
    motion_prompt: str = Field(default="", max_length=2000)
    dialogue: str = Field(default="", max_length=2000)


class SceneUpdate(BaseModel):
    character_name: str | None = Field(default=None, max_length=120)
    image_prompt: str | None = Field(default=None, max_length=4000)
    motion_prompt: str | None = Field(default=None, max_length=2000)
    dialogue: str | None = Field(default=None, max_length=2000)
    trim_start: float | None = Field(default=None, ge=0.0)
    trim_end: float | None = Field(default=None, ge=0.0)
    sfx_volume: float | None = Field(default=None, ge=0.0, le=2.0)


class ReorderRequest(BaseModel):
    scene_ids: list[str] = Field(..., min_length=1)

    @field_validator("scene_ids")
    @classmethod
    def _unique_ids(cls, value: list[str]) -> list[str]:
        if len(value) != len(set(value)):
            raise ValueError("scene_ids must be unique")
        return value


def _projects_dir() -> Path:
    return Path(get_settings().projects_dir)


def _project_dir(project_id: str) -> Path:
    directory = _projects_dir() / project_id
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _safe_suffix(filename: str | None) -> str:
    suffix = Path(filename or "file.bin").suffix.lower()
    if _SAFE_SUFFIX.match(suffix):
        return suffix
    return ".bin"


def _save_upload(project_id: str, subdir: str, upload: UploadFile) -> Path:
    folder = _project_dir(project_id) / subdir
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / f"{uuid.uuid4().hex[:10]}{_safe_suffix(upload.filename)}"
    max_bytes = get_settings().max_upload_bytes
    written = 0
    try:
        with dest.open("wb") as handle:
            while True:
                chunk = upload.file.read(1024 * 1024)
                if not chunk:
                    break
                written += len(chunk)
                if written > max_bytes:
                    raise HTTPException(status_code=413, detail="Uploaded file exceeds the configured size limit")
                handle.write(chunk)
    except Exception:
        dest.unlink(missing_ok=True)
        raise
    if written == 0:
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    return dest


def _allowed_media_roots() -> list[Path]:
    settings = get_settings()
    return [Path(settings.projects_dir).resolve(), Path(settings.studio_data_dir).resolve()]


def _resolve_stored_media(raw_path: str | None) -> Path:
    if not raw_path:
        raise HTTPException(status_code=404, detail="Media not found")
    path = Path(raw_path).resolve()
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Media file was not found on disk")
    for root in _allowed_media_roots():
        try:
            path.relative_to(root)
            return path
        except ValueError:
            continue
    raise HTTPException(status_code=404, detail="Media not found")


def _media_type_for(path: Path) -> str:
    return _MEDIA_TYPES.get(path.suffix.lower(), "application/octet-stream")


def _static_file(name: str) -> Path | None:
    candidates = [
        STATIC_DIR / name,
        Path(__file__).resolve().parent / "static" / name,
        Path.cwd() / "app" / "static" / name,
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


@router.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    html_file = _static_file("index.html")
    if html_file is None:
        return HTMLResponse(
            '<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8" />'
            "<title>Cartoon Studio</title></head><body>"
            "<h1>Cartoon Studio</h1><p>The studio is starting. Refresh in a moment.</p>"
            "</body></html>"
        )
    return HTMLResponse(html_file.read_text(encoding="utf-8"))


@router.get("/studio.css", include_in_schema=False)
def studio_css() -> FileResponse:
    css_file = _static_file("studio.css")
    if css_file is None:
        raise HTTPException(status_code=404, detail="studio.css not found")
    return FileResponse(css_file, media_type="text/css")


@router.get("/studio.js", include_in_schema=False)
def studio_js() -> FileResponse:
    js_file = _static_file("studio.js")
    if js_file is None:
        raise HTTPException(status_code=404, detail="studio.js not found")
    return FileResponse(js_file, media_type="text/javascript")


@router.get("/og.jpg", include_in_schema=False)
def studio_og_image() -> FileResponse:
    image_file = _static_file("og.jpg")
    if image_file is None:
        raise HTTPException(status_code=404, detail="og.jpg not found")
    return FileResponse(image_file, media_type="image/jpeg")


@router.get("/api/characters")
def api_list_characters() -> list[dict[str, Any]]:
    return db.list_characters()


@router.post("/api/characters")
def api_create_character(payload: CharacterCreate) -> dict[str, Any]:
    return db.create_character(
        name=payload.name,
        visual_prompt=payload.visual_prompt,
        style_tag=payload.style_tag,
        voice_note=payload.voice_note,
    )


@router.patch("/api/characters/{char_id}")
def api_update_character(char_id: str, payload: CharacterUpdate) -> dict[str, Any]:
    char = db.update_character(char_id, payload.model_dump(exclude_none=True))
    if not char:
        raise HTTPException(status_code=404, detail="Character not found")
    return char


@router.delete("/api/characters/{char_id}")
def api_delete_character(char_id: str) -> dict[str, bool]:
    if not db.delete_character(char_id):
        raise HTTPException(status_code=404, detail="Character not found")
    return {"deleted": True}


@router.get("/api/projects")
def api_list_projects() -> list[dict[str, Any]]:
    return db.list_projects()


@router.post("/api/projects")
def api_create_project(payload: ProjectCreate) -> dict[str, Any]:
    return db.create_project(title=payload.title, idea=payload.idea, fmt=payload.format)


@router.get("/api/projects/{project_id}")
def api_get_project(project_id: str) -> dict[str, Any]:
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    return proj


@router.patch("/api/projects/{project_id}")
def api_update_project(project_id: str, payload: ProjectUpdate) -> dict[str, Any]:
    data = payload.model_dump(exclude_none=True)
    for bool_col in ("subtitles_enabled", "keep_video_length", "music_ducking"):
        if bool_col in data:
            data[bool_col] = int(bool(data[bool_col]))
    proj = db.update_project(project_id, data)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    return proj


@router.delete("/api/projects/{project_id}")
def api_delete_project(project_id: str) -> dict[str, bool]:
    if not db.delete_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    shutil.rmtree(_projects_dir() / project_id, ignore_errors=True)
    return {"deleted": True}


@router.post("/api/projects/{project_id}/generate-script")
def api_generate_script(project_id: str, payload: ScriptGenerateRequest) -> dict[str, Any]:
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")

    all_chars = {c["id"]: c for c in db.list_characters()}
    selected_chars = [all_chars[cid] for cid in payload.character_ids if cid in all_chars]

    try:
        result = generate_script(
            idea=payload.idea,
            characters=selected_chars,
            num_scenes=payload.num_scenes,
            fmt=proj.get("format", "shorts"),
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    db.update_project(project_id, {"title": result["title"], "idea": payload.idea})
    db.replace_project_scenes(project_id, result["scenes"])
    updated = db.get_project(project_id)
    if updated is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return updated


@router.post("/api/projects/{project_id}/scenes")
def api_add_scene(project_id: str, payload: SceneCreate) -> dict[str, Any]:
    if not db.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    return db.add_scene(
        project_id=project_id,
        character_name=payload.character_name,
        image_prompt=payload.image_prompt,
        motion_prompt=payload.motion_prompt,
        dialogue=payload.dialogue,
    )


@router.patch("/api/scenes/{scene_id}")
def api_update_scene(scene_id: str, payload: SceneUpdate) -> dict[str, Any]:
    scene = db.update_scene(scene_id, payload.model_dump(exclude_none=True))
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")
    return scene


@router.delete("/api/scenes/{scene_id}")
def api_delete_scene(scene_id: str) -> dict[str, bool]:
    if not db.delete_scene(scene_id):
        raise HTTPException(status_code=404, detail="Scene not found")
    return {"deleted": True}


@router.post("/api/projects/{project_id}/reorder")
def api_reorder(project_id: str, payload: ReorderRequest) -> dict[str, Any]:
    if not db.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    db.reorder_scenes(project_id, payload.scene_ids)
    proj = db.get_project(project_id)
    if proj is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return proj


@router.get("/api/scenes/{scene_id}/media/{kind}")
def api_scene_media(scene_id: str, kind: str) -> FileResponse:
    field = _SCENE_MEDIA_FIELDS.get(kind)
    if not field:
        raise HTTPException(status_code=400, detail="Unknown media kind")
    scene = db.get_scene(scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")
    path = _resolve_stored_media(scene.get(field))
    return FileResponse(path, media_type=_media_type_for(path), filename=path.name)


@router.post("/api/scenes/{scene_id}/upload-video")
def api_upload_video(scene_id: str, file: UploadFile = File(...)) -> dict[str, Any]:
    scene = db.get_scene(scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")
    saved = _save_upload(scene["project_id"], "videos", file)
    updated = db.update_scene(scene_id, {"video_path": str(saved)})
    if updated is None:
        raise HTTPException(status_code=404, detail="Scene not found")
    return updated


@router.post("/api/scenes/{scene_id}/upload-audio")
def api_upload_audio(scene_id: str, file: UploadFile = File(...)) -> dict[str, Any]:
    scene = db.get_scene(scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")
    saved = _save_upload(scene["project_id"], "audio", file)
    updated = db.update_scene(scene_id, {"audio_path": str(saved)})
    if updated is None:
        raise HTTPException(status_code=404, detail="Scene not found")
    return updated


@router.post("/api/scenes/{scene_id}/upload-sfx")
def api_upload_sfx(scene_id: str, file: UploadFile = File(...)) -> dict[str, Any]:
    scene = db.get_scene(scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")
    saved = _save_upload(scene["project_id"], "sfx", file)
    updated = db.update_scene(scene_id, {"sfx_path": str(saved)})
    if updated is None:
        raise HTTPException(status_code=404, detail="Scene not found")
    return updated


@router.delete("/api/scenes/{scene_id}/sfx")
def api_clear_sfx(scene_id: str) -> dict[str, Any]:
    scene = db.update_scene(scene_id, {"sfx_path": None})
    if not scene:
        raise HTTPException(status_code=404, detail="Scene not found")
    return scene


@router.post("/api/projects/{project_id}/upload-asset/{asset_type}")
def api_upload_project_asset(project_id: str, asset_type: str, file: UploadFile = File(...)) -> dict[str, Any]:
    col_map = {
        "music": ("music", "music_path"),
        "logo": ("brand", "logo_path"),
        "intro": ("brand", "intro_path"),
        "outro": ("brand", "outro_path"),
        "lut": ("brand", "lut_path"),
    }
    if asset_type not in col_map:
        raise HTTPException(status_code=400, detail="Unknown asset type")
    if not db.get_project(project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    subdir, col = col_map[asset_type]
    saved = _save_upload(project_id, subdir, file)
    proj = db.update_project(project_id, {col: str(saved)})
    if proj is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return proj


@router.delete("/api/projects/{project_id}/asset/{asset_type}")
def api_clear_project_asset(project_id: str, asset_type: str) -> dict[str, Any]:
    col_map = {
        "music": "music_path",
        "logo": "logo_path",
        "intro": "intro_path",
        "outro": "outro_path",
        "lut": "lut_path",
    }
    if asset_type not in col_map:
        raise HTTPException(status_code=400, detail="Unknown asset type")
    proj = db.update_project(project_id, {col_map[asset_type]: None})
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    return proj


@router.post("/api/projects/{project_id}/render")
def api_render(project_id: str) -> dict[str, Any]:
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    out_file = _project_dir(project_id) / "final_episode.mp4"
    try:
        info = render_project(proj, out_file)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Render failed for project %s", project_id)
        raise HTTPException(status_code=500, detail="Render failed") from exc
    db.update_project(project_id, {"output_path": str(out_file)})
    return {
        **info,
        "download_url": f"/api/projects/{project_id}/output",
    }


@router.get("/api/projects/{project_id}/output")
def api_download_output(project_id: str) -> FileResponse:
    proj = db.get_project(project_id)
    if not proj or not proj.get("output_path"):
        raise HTTPException(status_code=404, detail="Rendered video is not available yet")
    path = _resolve_stored_media(proj.get("output_path"))
    return FileResponse(path, media_type="video/mp4", filename=f"{project_id}_cartoon.mp4")
