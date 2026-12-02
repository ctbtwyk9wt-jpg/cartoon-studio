"""Точка входа Cartoon Studio v2 (FastAPI + локальный веб-интерфейс)."""

from __future__ import annotations

import shutil
import threading
import uuid
import webbrowser
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from app import db
from app.config import OLLAMA_MODEL, PROJECTS_DIR, STATIC_DIR, find_binary
from app.services.ollama_writer import check_ollama_status, generate_script
from app.services.renderer import render_project
from app.services.subtitles import is_whisper_available

db.init_db()

app = FastAPI(title="Cartoon Studio", version="2.0.0")


# ---------- Pydantic-схемы ----------

class CharacterCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    visual_prompt: str = Field(..., min_length=1, max_length=2000)
    style_tag: str = Field(default="", max_length=400)
    voice_note: str = Field(default="", max_length=300)


class ProjectCreate(BaseModel):
    title: str = Field(default="Новая серия", max_length=200)
    idea: str = Field(default="", max_length=4000)
    format: str = Field(default="shorts")


class ProjectUpdate(BaseModel):
    title: str | None = None
    idea: str | None = None
    format: str | None = None
    music_volume: float | None = None
    music_ducking: bool | None = None
    subtitles_enabled: bool | None = None
    subtitle_mode: str | None = None
    keep_video_length: bool | None = None
    transition_type: str | None = None
    transition_duration: float | None = None
    color_preset: str | None = None
    logo_position: str | None = None
    logo_opacity: float | None = None


class ScriptGenerateRequest(BaseModel):
    idea: str = Field(..., min_length=3, max_length=4000)
    character_ids: list[str] = Field(default_factory=list)
    num_scenes: int = Field(default=6, ge=2, le=20)


class SceneCreate(BaseModel):
    character_name: str = ""
    image_prompt: str = ""
    motion_prompt: str = ""
    dialogue: str = ""


class SceneUpdate(BaseModel):
    character_name: str | None = None
    image_prompt: str | None = None
    motion_prompt: str | None = None
    dialogue: str | None = None
    trim_start: float | None = None
    trim_end: float | None = None
    sfx_volume: float | None = None


class ReorderRequest(BaseModel):
    scene_ids: list[str]


# ---------- Вспомогательные функции ----------

def _project_dir(project_id: str) -> Path:
    d = PROJECTS_DIR / project_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def _save_upload(project_id: str, subdir: str, upload: UploadFile) -> Path:
    folder = _project_dir(project_id) / subdir
    folder.mkdir(parents=True, exist_ok=True)
    ext = Path(upload.filename or "file.bin").suffix or ".bin"
    dest = folder / f"{uuid.uuid4().hex[:10]}{ext}"
    with dest.open("wb") as f:
        shutil.copyfileobj(upload.file, f)
    return dest


# ---------- UI и статус ----------

@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    html_file = STATIC_DIR / "index.html"
    return HTMLResponse(html_file.read_text(encoding="utf-8"))


@app.get("/api/health")
def health() -> dict[str, Any]:
    ollama = check_ollama_status()
    return {
        "ffmpeg": bool(find_binary("ffmpeg") and find_binary("ffprobe")),
        "ollama_running": ollama["running"],
        "ollama_model_ready": ollama["model_ready"],
        "ollama_model": OLLAMA_MODEL,
        "whisper_available": is_whisper_available(),
    }


# ---------- Библиотека героев ----------

@app.get("/api/characters")
def api_list_characters() -> list[dict[str, Any]]:
    return db.list_characters()


@app.post("/api/characters")
def api_create_character(payload: CharacterCreate) -> dict[str, Any]:
    return db.create_character(
        name=payload.name,
        visual_prompt=payload.visual_prompt,
        style_tag=payload.style_tag,
        voice_note=payload.voice_note,
    )


@app.delete("/api/characters/{char_id}")
def api_delete_character(char_id: str) -> dict[str, bool]:
    if not db.delete_character(char_id):
        raise HTTPException(status_code=404, detail="Персонаж не найден")
    return {"deleted": True}


# ---------- Проекты ----------

@app.get("/api/projects")
def api_list_projects() -> list[dict[str, Any]]:
    return db.list_projects()


@app.post("/api/projects")
def api_create_project(payload: ProjectCreate) -> dict[str, Any]:
    return db.create_project(title=payload.title, idea=payload.idea, fmt=payload.format)


@app.get("/api/projects/{project_id}")
def api_get_project(project_id: str) -> dict[str, Any]:
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Проект не найден")
    return proj


@app.patch("/api/projects/{project_id}")
def api_update_project(project_id: str, payload: ProjectUpdate) -> dict[str, Any]:
    data = payload.model_dump(exclude_none=True)
    for bool_col in ("subtitles_enabled", "keep_video_length", "music_ducking"):
        if bool_col in data:
            data[bool_col] = int(bool(data[bool_col]))
    proj = db.update_project(project_id, data)
    if not proj:
        raise HTTPException(status_code=404, detail="Проект не найден")
    return proj


@app.delete("/api/projects/{project_id}")
def api_delete_project(project_id: str) -> dict[str, bool]:
    if not db.delete_project(project_id):
        raise HTTPException(status_code=404, detail="Проект не найден")
    shutil.rmtree(PROJECTS_DIR / project_id, ignore_errors=True)
    return {"deleted": True}


# ---------- Генерация сценария через Ollama ----------

@app.post("/api/projects/{project_id}/generate-script")
def api_generate_script(project_id: str, payload: ScriptGenerateRequest) -> dict[str, Any]:
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Проект не найден")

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
    return db.get_project(project_id)


# ---------- Сцены и загрузка файлов ----------

@app.post("/api/projects/{project_id}/scenes")
def api_add_scene(project_id: str, payload: SceneCreate) -> dict[str, Any]:
    if not db.get_project(project_id):
        raise HTTPException(status_code=404, detail="Проект не найден")
    return db.add_scene(
        project_id=project_id,
        character_name=payload.character_name,
        image_prompt=payload.image_prompt,
        motion_prompt=payload.motion_prompt,
        dialogue=payload.dialogue,
    )


@app.patch("/api/scenes/{scene_id}")
def api_update_scene(scene_id: str, payload: SceneUpdate) -> dict[str, Any]:
    scene = db.update_scene(scene_id, payload.model_dump(exclude_none=True))
    if not scene:
        raise HTTPException(status_code=404, detail="Сцена не найдена")
    return scene


@app.delete("/api/scenes/{scene_id}")
def api_delete_scene(scene_id: str) -> dict[str, bool]:
    if not db.delete_scene(scene_id):
        raise HTTPException(status_code=404, detail="Сцена не найдена")
    return {"deleted": True}


@app.post("/api/projects/{project_id}/reorder")
def api_reorder(project_id: str, payload: ReorderRequest) -> dict[str, Any]:
    if not db.get_project(project_id):
        raise HTTPException(status_code=404, detail="Проект не найден")
    db.reorder_scenes(project_id, payload.scene_ids)
    return db.get_project(project_id)


@app.post("/api/scenes/{scene_id}/upload-video")
def api_upload_video(scene_id: str, file: UploadFile = File(...)) -> dict[str, Any]:
    scene = db.get_scene(scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Сцена не найдена")
    saved = _save_upload(scene["project_id"], "videos", file)
    return db.update_scene(scene_id, {"video_path": str(saved)})


@app.post("/api/scenes/{scene_id}/upload-audio")
def api_upload_audio(scene_id: str, file: UploadFile = File(...)) -> dict[str, Any]:
    scene = db.get_scene(scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Сцена не найдена")
    saved = _save_upload(scene["project_id"], "audio", file)
    return db.update_scene(scene_id, {"audio_path": str(saved)})


@app.post("/api/scenes/{scene_id}/upload-sfx")
def api_upload_sfx(scene_id: str, file: UploadFile = File(...)) -> dict[str, Any]:
    scene = db.get_scene(scene_id)
    if not scene:
        raise HTTPException(status_code=404, detail="Сцена не найдена")
    saved = _save_upload(scene["project_id"], "sfx", file)
    return db.update_scene(scene_id, {"sfx_path": str(saved)})


@app.delete("/api/scenes/{scene_id}/sfx")
def api_clear_sfx(scene_id: str) -> dict[str, Any]:
    scene = db.update_scene(scene_id, {"sfx_path": None})
    if not scene:
        raise HTTPException(status_code=404, detail="Сцена не найдена")
    return scene


@app.post("/api/projects/{project_id}/upload-asset/{asset_type}")
def api_upload_project_asset(project_id: str, asset_type: str, file: UploadFile = File(...)) -> dict[str, Any]:
    col_map = {
        "music": ("music", "music_path"),
        "logo": ("brand", "logo_path"),
        "intro": ("brand", "intro_path"),
        "outro": ("brand", "outro_path"),
        "lut": ("brand", "lut_path"),
    }
    if asset_type not in col_map:
        raise HTTPException(status_code=400, detail="Неизвестный тип ассета")
    if not db.get_project(project_id):
        raise HTTPException(status_code=404, detail="Проект не найден")
    subdir, col = col_map[asset_type]
    saved = _save_upload(project_id, subdir, file)
    return db.update_project(project_id, {col: str(saved)})


@app.delete("/api/projects/{project_id}/asset/{asset_type}")
def api_clear_project_asset(project_id: str, asset_type: str) -> dict[str, Any]:
    col_map = {
        "music": "music_path",
        "logo": "logo_path",
        "intro": "intro_path",
        "outro": "outro_path",
        "lut": "lut_path",
    }
    if asset_type not in col_map:
        raise HTTPException(status_code=400, detail="Неизвестный тип ассета")
    proj = db.update_project(project_id, {col_map[asset_type]: None})
    if not proj:
        raise HTTPException(status_code=404, detail="Проект не найден")
    return proj


# ---------- Рендер и выдача готового MP4 ----------

@app.post("/api/projects/{project_id}/render")
def api_render(project_id: str) -> dict[str, Any]:
    proj = db.get_project(project_id)
    if not proj:
        raise HTTPException(status_code=404, detail="Проект не найден")
    out_file = _project_dir(project_id) / "final_episode.mp4"
    try:
        info = render_project(proj, out_file)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.update_project(project_id, {"output_path": str(out_file)})
    return {
        **info,
        "download_url": f"/api/projects/{project_id}/output",
    }


@app.get("/api/projects/{project_id}/output")
def api_download_output(project_id: str) -> FileResponse:
    proj = db.get_project(project_id)
    if not proj or not proj.get("output_path"):
        raise HTTPException(status_code=404, detail="Готовое видео еще не собрано")
    path = Path(proj["output_path"])
    if not path.exists():
        raise HTTPException(status_code=404, detail="Файл видео не найден на диске")
    return FileResponse(path, media_type="video/mp4", filename=f"{project_id}_cartoon.mp4")


def run_server(host: str = "127.0.0.1", port: int = 8765, open_browser: bool = True) -> None:
    import uvicorn

    url = f"http://{host}:{port}"
    print(f"Cartoon Studio v2 запущена: {url}")
    print("Не закрывайте это окно, пока работаете в браузере.")
    if open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    uvicorn.run(app, host=host, port=port, log_level="warning")


if __name__ == "__main__":
    run_server()

from app.routes_agents import router as agents_router  # noqa: E402

app.include_router(agents_router)
