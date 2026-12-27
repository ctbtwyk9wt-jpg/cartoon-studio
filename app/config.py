"""Validated runtime configuration for Cartoon Studio."""

from __future__ import annotations

import os
import shutil
import sys
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

if getattr(sys, "frozen", False):
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    APP_ROOT = Path(sys.executable).resolve().parent
else:
    BUNDLE_DIR = Path(__file__).resolve().parent.parent
    APP_ROOT = BUNDLE_DIR

STATIC_DIR = BUNDLE_DIR / "app" / "static"
BIN_DIR = APP_ROOT / "bin"
TMP_DATA_DIR = Path("/tmp/cartoon-studio")


def _ensure_writable_dir(path: Path) -> bool:
    """Return True when the process can create and write files in path."""
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write_probe"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def _default_data_dir() -> Path:
    preferred = APP_ROOT / "studio_data"
    if _ensure_writable_dir(preferred):
        return preferred
    _ensure_writable_dir(TMP_DATA_DIR)
    return TMP_DATA_DIR


PRESETS: dict[str, tuple[int, int]] = {
    "shorts": (1080, 1920),
    "landscape": (1920, 1080),
    "square": (1080, 1080),
}

LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]
LLMProvider = Literal["auto", "cloud", "ollama"]
AppEnv = Literal["development", "test", "production"]


class Settings(BaseSettings):
    """Environment-backed settings. Invalid values fail fast at process start."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: AppEnv = "development"
    app_host: str = "0.0.0.0"
    app_port: int = Field(default=8000, ge=1, le=65535)
    log_level: LogLevel = "INFO"
    log_json: bool = True
    open_browser: bool = False

    database_url: str = ""
    studio_data_dir: Path | None = None
    projects_dir: Path | None = None

    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_url: str | None = None
    ollama_model: str = "qwen2.5:7b"
    ollama_timeout: float = Field(default=120.0, gt=0)

    llm_provider: LLMProvider = "auto"
    cloud_llm_base_url: str = "https://api.groq.com/openai/v1"
    cloud_llm_api_key: str = ""
    cloud_llm_model: str = "openai/gpt-oss-120b"
    cloud_llm_timeout: float = Field(default=60.0, gt=0)

    whisper_model: str = "small"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"

    ffmpeg_bin: str = "ffmpeg"
    ffprobe_bin: str = "ffprobe"
    ffmpeg_timeout_sec: int = Field(default=600, ge=5, le=7200)
    max_upload_bytes: int = Field(default=512 * 1024 * 1024, ge=1024)

    @field_validator("log_level", mode="before")
    @classmethod
    def _normalize_log_level(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("llm_provider", mode="before")
    @classmethod
    def _normalize_lower(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("app_env", mode="before")
    @classmethod
    def _normalize_app_env(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        normalized = value.strip().lower()
        aliases = {
            "prod": "production",
            "production": "production",
            "dev": "development",
            "development": "development",
            "test": "test",
        }
        return aliases.get(normalized, "development")

    @field_validator("database_url")
    @classmethod
    def _validate_database_url(cls, value: str) -> str:
        url = (value or "").strip()
        if not url:
            return ""
        if url.startswith("postgres://"):
            url = "postgresql+psycopg://" + url[len("postgres://") :]
        elif url.startswith("postgresql://"):
            url = "postgresql+psycopg://" + url[len("postgresql://") :]
        if url.startswith(("sqlite://", "postgresql+psycopg://")):
            return url
        raise ValueError("DATABASE_URL must start with sqlite:// or postgresql")

    @field_validator("ollama_base_url", "cloud_llm_base_url")
    @classmethod
    def _strip_url(cls, value: str) -> str:
        return value.strip().rstrip("/")

    @model_validator(mode="after")
    def _resolve_paths_and_aliases(self) -> Settings:
        data_dir = Path(self.studio_data_dir) if self.studio_data_dir else _default_data_dir()
        if not _ensure_writable_dir(data_dir):
            data_dir = TMP_DATA_DIR
            _ensure_writable_dir(data_dir)
        projects = Path(self.projects_dir) if self.projects_dir else (data_dir / "projects")
        if not _ensure_writable_dir(projects):
            projects = data_dir / "projects"
            _ensure_writable_dir(projects)
        self.studio_data_dir = data_dir
        self.projects_dir = projects

        # Legacy OLLAMA_URL is still accepted when OLLAMA_BASE_URL is unset.
        env_base = os.getenv("OLLAMA_BASE_URL", "").strip()
        env_legacy = (self.ollama_url or os.getenv("OLLAMA_URL", "")).strip()
        if not env_base and env_legacy:
            self.ollama_base_url = env_legacy.rstrip("/")
        return self

    @property
    def db_path(self) -> Path:
        return Path(self.studio_data_dir) / "studio.db"

    @property
    def is_sqlite(self) -> bool:
        url = self.resolved_database_url
        return url.startswith("sqlite:")

    @property
    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        target = self.db_path.resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{target.as_posix()}"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    Path(settings.studio_data_dir).mkdir(parents=True, exist_ok=True)
    Path(settings.projects_dir).mkdir(parents=True, exist_ok=True)
    return settings


def reload_settings() -> Settings:
    """Clear cached settings. Used by tests that mutate process environment."""
    get_settings.cache_clear()
    return get_settings()


_SETTINGS = get_settings()
DATA_DIR = Path(_SETTINGS.studio_data_dir)
PROJECTS_DIR = Path(_SETTINGS.projects_dir)
DB_PATH = _SETTINGS.db_path
OLLAMA_URL = _SETTINGS.ollama_base_url
OLLAMA_MODEL = _SETTINGS.ollama_model


def find_binary(name: str) -> str | None:
    """Locate ffmpeg/ffprobe from configured path, local bin/, then PATH."""
    settings = get_settings()
    configured = {
        "ffmpeg": settings.ffmpeg_bin,
        "ffprobe": settings.ffprobe_bin,
    }.get(name, name)

    configured_path = Path(configured)
    if configured_path.is_file():
        return str(configured_path)

    which_configured = shutil.which(configured)
    if which_configured:
        return which_configured

    for candidate in (BIN_DIR / f"{name}.exe", BIN_DIR / name):
        if candidate.is_file():
            return str(candidate)
    return shutil.which(name)


def get_ffmpeg_path() -> str:
    path = find_binary("ffmpeg")
    if not path:
        raise RuntimeError("FFmpeg was not found. Install FFmpeg or set FFMPEG_BIN.")
    return path


def get_ffprobe_path() -> str:
    path = find_binary("ffprobe")
    if not path:
        raise RuntimeError("FFprobe was not found. Install FFmpeg or set FFPROBE_BIN.")
    return path
