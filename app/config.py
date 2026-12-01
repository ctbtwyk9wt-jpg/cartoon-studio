"""Конфигурация путей, проверка FFmpeg и настройки Ollama."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    # Режим собранного PyInstaller .exe
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    APP_ROOT = Path(sys.executable).resolve().parent
else:
    BUNDLE_DIR = Path(__file__).resolve().parent.parent
    APP_ROOT = BUNDLE_DIR

STATIC_DIR = BUNDLE_DIR / "app" / "static"
DATA_DIR = APP_ROOT / "studio_data"
PROJECTS_DIR = DATA_DIR / "projects"
DB_PATH = DATA_DIR / "studio.db"
BIN_DIR = APP_ROOT / "bin"

OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:7b")

PRESETS: dict[str, tuple[int, int]] = {
    "shorts": (1080, 1920),
    "landscape": (1920, 1080),
    "square": (1080, 1080),
}

DATA_DIR.mkdir(parents=True, exist_ok=True)
PROJECTS_DIR.mkdir(parents=True, exist_ok=True)


def find_binary(name: str) -> str | None:
    """Ищет ffmpeg/ffprobe сначала в локальной папке bin/, затем в системном PATH."""
    candidates = [
        BIN_DIR / f"{name}.exe",
        BIN_DIR / name,
    ]
    for path in candidates:
        if path.is_file():
            return str(path)
    return shutil.which(name)


def get_ffmpeg_path() -> str:
    path = find_binary("ffmpeg")
    if not path:
        raise RuntimeError(
            "FFmpeg не найден. Положите ffmpeg.exe в папку bin/ или установите его в PATH."
        )
    return path


def get_ffprobe_path() -> str:
    path = find_binary("ffprobe")
    if not path:
        raise RuntimeError(
            "FFprobe не найден. Положите ffprobe.exe в папку bin/ или установите его в PATH."
        )
    return path
