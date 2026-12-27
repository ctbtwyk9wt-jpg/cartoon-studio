"""SQLAlchemy 2.0 storage for characters, projects, and scenes (PostgreSQL + SQLite fallback)."""

from __future__ import annotations

import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from sqlalchemy import (
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    delete,
    event,
    func,
    select,
    text,
)
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from app.config import DB_PATH, get_settings


class Base(DeclarativeBase):
    pass


class Character(Base):
    __tablename__ = "characters"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    visual_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    style_tag: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    voice_note: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    created_at: Mapped[str] = mapped_column(Text, nullable=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "visual_prompt": self.visual_prompt,
            "style_tag": self.style_tag,
            "voice_note": self.voice_note,
            "created_at": self.created_at,
        }


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    idea: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    format: Mapped[str] = mapped_column(Text, nullable=False, default="shorts", server_default="shorts")
    music_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    music_volume: Mapped[float] = mapped_column(Float, nullable=False, default=0.18, server_default="0.18")
    music_ducking: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    subtitles_enabled: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    subtitle_mode: Mapped[str] = mapped_column(Text, nullable=False, default="auto", server_default="auto")
    keep_video_length: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    transition_type: Mapped[str] = mapped_column(Text, nullable=False, default="fade", server_default="fade")
    transition_duration: Mapped[float] = mapped_column(Float, nullable=False, default=0.4, server_default="0.4")
    color_preset: Mapped[str] = mapped_column(Text, nullable=False, default="none", server_default="none")
    lut_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    logo_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    logo_position: Mapped[str] = mapped_column(Text, nullable=False, default="top_right", server_default="top_right")
    logo_opacity: Mapped[float] = mapped_column(Float, nullable=False, default=0.85, server_default="0.85")
    intro_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    outro_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    output_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[str] = mapped_column(Text, nullable=False)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "idea": self.idea,
            "format": self.format,
            "music_path": self.music_path,
            "music_volume": self.music_volume,
            "music_ducking": self.music_ducking,
            "subtitles_enabled": self.subtitles_enabled,
            "subtitle_mode": self.subtitle_mode,
            "keep_video_length": self.keep_video_length,
            "transition_type": self.transition_type,
            "transition_duration": self.transition_duration,
            "color_preset": self.color_preset,
            "lut_path": self.lut_path,
            "logo_path": self.logo_path,
            "logo_position": self.logo_position,
            "logo_opacity": self.logo_opacity,
            "intro_path": self.intro_path,
            "outro_path": self.outro_path,
            "output_path": self.output_path,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


class Scene(Base):
    __tablename__ = "scenes"
    __table_args__ = (UniqueConstraint("project_id", "position", name="uq_scenes_project_position"),)

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    project_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    character_name: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    image_prompt: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    motion_prompt: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    dialogue: Mapped[str] = mapped_column(Text, nullable=False, default="", server_default="")
    video_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    audio_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    sfx_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    sfx_volume: Mapped[float] = mapped_column(Float, nullable=False, default=0.65, server_default="0.65")
    trim_start: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, server_default="0.0")
    trim_end: Mapped[float] = mapped_column(Float, nullable=False, default=0.0, server_default="0.0")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "project_id": self.project_id,
            "position": self.position,
            "character_name": self.character_name,
            "image_prompt": self.image_prompt,
            "motion_prompt": self.motion_prompt,
            "dialogue": self.dialogue,
            "video_path": self.video_path,
            "audio_path": self.audio_path,
            "sfx_path": self.sfx_path,
            "sfx_volume": self.sfx_volume,
            "trim_start": self.trim_start,
            "trim_end": self.trim_end,
        }


_ENGINES: dict[str, Engine] = {}
_SESSIONS: dict[str, sessionmaker[Session]] = {}
_ENGINE_LOCK = threading.Lock()
_SCENE_WRITE_LOCK = threading.Lock()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def resolve_database_url(db_path: Path | None = None) -> str:
    """Resolve active SQLAlchemy URL.

    If a custom db_path (different from default DB_PATH) is passed (e.g. in unit tests),
    use SQLite on that path. Otherwise prefer DATABASE_URL and fall back to SQLite.
    """
    settings = get_settings()
    default_path = Path(settings.db_path)
    if db_path is not None and Path(db_path) != default_path:
        target = Path(db_path).resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
        return f"sqlite:///{target.as_posix()}"

    return settings.resolved_database_url


def get_engine(db_path: Path | None = None) -> Engine:
    url = resolve_database_url(db_path)
    with _ENGINE_LOCK:
        engine = _ENGINES.get(url)
        if engine is None:
            if url.startswith("sqlite"):
                engine = create_engine(url, connect_args={"check_same_thread": False, "timeout": 30})

                @event.listens_for(engine, "connect")
                def _enable_sqlite_fk(dbapi_conn: Any, _record: Any) -> None:
                    cursor = dbapi_conn.cursor()
                    cursor.execute("PRAGMA foreign_keys=ON")
                    cursor.close()
            else:
                engine = create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=10)

            _ENGINES[url] = engine
            _SESSIONS[url] = sessionmaker(bind=engine, expire_on_commit=False)
        return engine


@contextmanager
def get_session(db_path: Path | None = None) -> Iterator[Session]:
    url = resolve_database_url(db_path)
    get_engine(db_path)
    factory = _SESSIONS[url]
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_db(db_path: Path = DB_PATH) -> None:
    engine = get_engine(db_path)
    Base.metadata.create_all(bind=engine)


def ping_database(db_path: Path | None = None) -> bool:
    """Return True when the configured database accepts a trivial query."""
    try:
        engine = get_engine(db_path)
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def dispose_engines() -> None:
    """Dispose cached engines on process shutdown."""
    with _ENGINE_LOCK:
        for engine in _ENGINES.values():
            engine.dispose()
        _ENGINES.clear()
        _SESSIONS.clear()


# ---------- Characters ----------


def list_characters(db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    with get_session(db_path) as session:
        rows = session.scalars(select(Character).order_by(Character.created_at.desc())).all()
        return [r.to_dict() for r in rows]


def create_character(
    name: str,
    visual_prompt: str,
    style_tag: str = "",
    voice_note: str = "",
    db_path: Path = DB_PATH,
) -> dict[str, Any]:
    char = Character(
        id=uuid.uuid4().hex[:10],
        name=name.strip(),
        visual_prompt=visual_prompt.strip(),
        style_tag=style_tag.strip(),
        voice_note=voice_note.strip(),
        created_at=_utc_now(),
    )
    with get_session(db_path) as session:
        session.add(char)
        session.flush()
        return char.to_dict()


def delete_character(char_id: str, db_path: Path = DB_PATH) -> bool:
    with get_session(db_path) as session:
        res = session.execute(delete(Character).where(Character.id == char_id))
        return (res.rowcount or 0) > 0


def update_character(char_id: str, fields: dict[str, Any], db_path: Path = DB_PATH) -> dict[str, Any] | None:
    allowed = {"name", "visual_prompt", "style_tag", "voice_note"}
    updates = {
        key: (value.strip() if isinstance(value, str) else value)
        for key, value in fields.items()
        if key in allowed and value is not None
    }
    with get_session(db_path) as session:
        char = session.get(Character, char_id)
        if not char:
            return None
        for key, value in updates.items():
            setattr(char, key, value)
        session.flush()
        return char.to_dict()


# ---------- Projects ----------


def list_projects(db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    with get_session(db_path) as session:
        stmt = (
            select(Project, func.count(Scene.id).label("scene_count"))
            .outerjoin(Scene, Scene.project_id == Project.id)
            .group_by(Project.id)
            .order_by(Project.updated_at.desc())
        )
        rows = session.execute(stmt).all()
        result: list[dict[str, Any]] = []
        for proj, scene_count in rows:
            data = proj.to_dict()
            data["scene_count"] = int(scene_count)
            result.append(data)
        return result


def create_project(
    title: str,
    idea: str = "",
    fmt: str = "shorts",
    db_path: Path = DB_PATH,
) -> dict[str, Any]:
    proj_id = uuid.uuid4().hex[:10]
    now = _utc_now()
    proj = Project(
        id=proj_id,
        title=title.strip() or "New Episode",
        idea=idea.strip(),
        format=fmt,
        created_at=now,
        updated_at=now,
    )
    with get_session(db_path) as session:
        session.add(proj)
    created = get_project(proj_id, db_path=db_path)
    if created is None:
        raise RuntimeError(f"Failed to load project after insert: {proj_id}")
    return created


def get_project(project_id: str, db_path: Path = DB_PATH) -> dict[str, Any] | None:
    with get_session(db_path) as session:
        proj = session.get(Project, project_id)
        if not proj:
            return None
        scenes = session.scalars(
            select(Scene).where(Scene.project_id == project_id).order_by(Scene.position.asc())
        ).all()
        data = proj.to_dict()
        data["scenes"] = [s.to_dict() for s in scenes]
        return data


def update_project(project_id: str, fields: dict[str, Any], db_path: Path = DB_PATH) -> dict[str, Any] | None:
    allowed = {
        "title",
        "idea",
        "format",
        "music_path",
        "music_volume",
        "music_ducking",
        "subtitles_enabled",
        "subtitle_mode",
        "keep_video_length",
        "transition_type",
        "transition_duration",
        "color_preset",
        "lut_path",
        "logo_path",
        "logo_position",
        "logo_opacity",
        "intro_path",
        "outro_path",
        "output_path",
    }
    int_bool_fields = {"music_ducking", "subtitles_enabled", "keep_video_length"}
    updates = {k: (int(bool(v)) if k in int_bool_fields else v) for k, v in fields.items() if k in allowed}
    if not updates:
        return get_project(project_id, db_path=db_path)

    with get_session(db_path) as session:
        proj = session.get(Project, project_id)
        if not proj:
            return None
        for k, v in updates.items():
            setattr(proj, k, v)
        proj.updated_at = _utc_now()

    return get_project(project_id, db_path=db_path)


def delete_project(project_id: str, db_path: Path = DB_PATH) -> bool:
    with get_session(db_path) as session:
        # Explicit scene delete keeps SQLite/PostgreSQL behavior aligned even if
        # a connection failed to enable foreign keys.
        session.execute(delete(Scene).where(Scene.project_id == project_id))
        res = session.execute(delete(Project).where(Project.id == project_id))
        return (res.rowcount or 0) > 0


# ---------- Scenes ----------


def replace_project_scenes(
    project_id: str,
    scenes_data: list[dict[str, Any]],
    db_path: Path = DB_PATH,
) -> list[dict[str, Any]]:
    with _SCENE_WRITE_LOCK:
        with get_session(db_path) as session:
            session.execute(delete(Scene).where(Scene.project_id == project_id))
            created: list[Scene] = []
            for idx, item in enumerate(scenes_data, start=1):
                scene = Scene(
                    id=uuid.uuid4().hex[:10],
                    project_id=project_id,
                    position=idx,
                    character_name=str(item.get("character_name", "")).strip(),
                    image_prompt=str(item.get("image_prompt", "")).strip(),
                    motion_prompt=str(item.get("motion_prompt", "")).strip(),
                    dialogue=str(item.get("dialogue", "")).strip(),
                )
                session.add(scene)
                created.append(scene)
            proj = session.get(Project, project_id)
            if proj:
                proj.updated_at = _utc_now()
            session.flush()
            return [s.to_dict() for s in created]


def add_scene(
    project_id: str,
    character_name: str = "",
    image_prompt: str = "",
    motion_prompt: str = "",
    dialogue: str = "",
    db_path: Path = DB_PATH,
) -> dict[str, Any]:
    last_error: Exception | None = None
    for _ in range(3):
        try:
            with _SCENE_WRITE_LOCK:
                with get_session(db_path) as session:
                    max_pos = session.scalar(
                        select(func.coalesce(func.max(Scene.position), 0)).where(Scene.project_id == project_id)
                    )
                    scene = Scene(
                        id=uuid.uuid4().hex[:10],
                        project_id=project_id,
                        position=int(max_pos or 0) + 1,
                        character_name=character_name,
                        image_prompt=image_prompt,
                        motion_prompt=motion_prompt,
                        dialogue=dialogue,
                    )
                    session.add(scene)
                    proj = session.get(Project, project_id)
                    if proj:
                        proj.updated_at = _utc_now()
                    session.flush()
                    return scene.to_dict()
        except IntegrityError as exc:
            last_error = exc
    raise RuntimeError("Failed to allocate a unique scene position") from last_error


def get_scene(scene_id: str, db_path: Path = DB_PATH) -> dict[str, Any] | None:
    with get_session(db_path) as session:
        scene = session.get(Scene, scene_id)
        return scene.to_dict() if scene else None


def update_scene(scene_id: str, fields: dict[str, Any], db_path: Path = DB_PATH) -> dict[str, Any] | None:
    allowed = {
        "character_name",
        "image_prompt",
        "motion_prompt",
        "dialogue",
        "video_path",
        "audio_path",
        "sfx_path",
        "sfx_volume",
        "trim_start",
        "trim_end",
        "position",
    }
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return get_scene(scene_id, db_path=db_path)

    with get_session(db_path) as session:
        scene = session.get(Scene, scene_id)
        if not scene:
            return None
        for k, v in updates.items():
            setattr(scene, k, v)
        proj = session.get(Project, scene.project_id)
        if proj:
            proj.updated_at = _utc_now()
        session.flush()
        return scene.to_dict()


def delete_scene(scene_id: str, db_path: Path = DB_PATH) -> bool:
    with _SCENE_WRITE_LOCK:
        with get_session(db_path) as session:
            scene = session.get(Scene, scene_id)
            if not scene:
                return False
            project_id = scene.project_id
            session.delete(scene)
            session.flush()
            remaining = session.scalars(
                select(Scene).where(Scene.project_id == project_id).order_by(Scene.position.asc())
            ).all()
            # Two-phase reindex avoids unique collisions on (project_id, position).
            for offset, item in enumerate(remaining, start=1):
                item.position = offset + 1000
            session.flush()
            for idx, item in enumerate(remaining, start=1):
                item.position = idx
            proj = session.get(Project, project_id)
            if proj:
                proj.updated_at = _utc_now()
            return True


def reorder_scenes(project_id: str, scene_ids: list[str], db_path: Path = DB_PATH) -> None:
    with _SCENE_WRITE_LOCK:
        with get_session(db_path) as session:
            scenes = session.scalars(select(Scene).where(Scene.project_id == project_id)).all()
            by_id = {scene.id: scene for scene in scenes}
            for offset, scene in enumerate(scenes, start=1):
                scene.position = offset + 1000
            session.flush()
            for idx, sid in enumerate(scene_ids, start=1):
                scene = by_id.get(sid)
                if scene is not None:
                    scene.position = idx
            leftover = [scene for scene in scenes if scene.id not in set(scene_ids)]
            next_pos = len(scene_ids) + 1
            for scene in leftover:
                scene.position = next_pos
                next_pos += 1
            proj = session.get(Project, project_id)
            if proj:
                proj.updated_at = _utc_now()
