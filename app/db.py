"""SQLite-хранилище для библиотеки героев, проектов и сцен (v2 с миграциями)."""

from __future__ import annotations

import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from app.config import DB_PATH


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def get_conn(db_path: Path = DB_PATH) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def _ensure_column(conn: sqlite3.Connection, table: str, col: str, col_def: str) -> None:
    existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if col not in existing:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {col} {col_def}")


def init_db(db_path: Path = DB_PATH) -> None:
    with get_conn(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS characters (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                visual_prompt TEXT NOT NULL,
                style_tag TEXT NOT NULL DEFAULT '',
                voice_note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                idea TEXT NOT NULL DEFAULT '',
                format TEXT NOT NULL DEFAULT 'shorts',
                music_path TEXT,
                music_volume REAL NOT NULL DEFAULT 0.18,
                music_ducking INTEGER NOT NULL DEFAULT 1,
                subtitles_enabled INTEGER NOT NULL DEFAULT 1,
                subtitle_mode TEXT NOT NULL DEFAULT 'auto',
                keep_video_length INTEGER NOT NULL DEFAULT 0,
                transition_type TEXT NOT NULL DEFAULT 'fade',
                transition_duration REAL NOT NULL DEFAULT 0.4,
                color_preset TEXT NOT NULL DEFAULT 'none',
                lut_path TEXT,
                logo_path TEXT,
                logo_position TEXT NOT NULL DEFAULT 'top_right',
                logo_opacity REAL NOT NULL DEFAULT 0.85,
                intro_path TEXT,
                outro_path TEXT,
                output_path TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS scenes (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                position INTEGER NOT NULL,
                character_name TEXT NOT NULL DEFAULT '',
                image_prompt TEXT NOT NULL DEFAULT '',
                motion_prompt TEXT NOT NULL DEFAULT '',
                dialogue TEXT NOT NULL DEFAULT '',
                video_path TEXT,
                audio_path TEXT,
                sfx_path TEXT,
                sfx_volume REAL NOT NULL DEFAULT 0.65,
                trim_start REAL NOT NULL DEFAULT 0.0,
                trim_end REAL NOT NULL DEFAULT 0.0,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
            );
            """
        )

        # Безопасная миграция со старой БД v1
        project_migrations = [
            ("music_ducking", "INTEGER NOT NULL DEFAULT 1"),
            ("transition_type", "TEXT NOT NULL DEFAULT 'fade'"),
            ("transition_duration", "REAL NOT NULL DEFAULT 0.4"),
            ("color_preset", "TEXT NOT NULL DEFAULT 'none'"),
            ("lut_path", "TEXT"),
            ("logo_path", "TEXT"),
            ("logo_position", "TEXT NOT NULL DEFAULT 'top_right'"),
            ("logo_opacity", "REAL NOT NULL DEFAULT 0.85"),
            ("intro_path", "TEXT"),
            ("outro_path", "TEXT"),
        ]
        for col, col_def in project_migrations:
            _ensure_column(conn, "projects", col, col_def)

        scene_migrations = [
            ("sfx_path", "TEXT"),
            ("sfx_volume", "REAL NOT NULL DEFAULT 0.65"),
        ]
        for col, col_def in scene_migrations:
            _ensure_column(conn, "scenes", col, col_def)


# ---------- Персонажи ----------

def list_characters(db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute("SELECT * FROM characters ORDER BY created_at DESC").fetchall()
        return [dict(r) for r in rows]


def create_character(
    name: str,
    visual_prompt: str,
    style_tag: str = "",
    voice_note: str = "",
    db_path: Path = DB_PATH,
) -> dict[str, Any]:
    char_id = uuid.uuid4().hex[:10]
    now = _utc_now()
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO characters (id, name, visual_prompt, style_tag, voice_note, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (char_id, name.strip(), visual_prompt.strip(), style_tag.strip(), voice_note.strip(), now),
        )
        row = conn.execute("SELECT * FROM characters WHERE id = ?", (char_id,)).fetchone()
        return dict(row)


def delete_character(char_id: str, db_path: Path = DB_PATH) -> bool:
    with get_conn(db_path) as conn:
        cur = conn.execute("DELETE FROM characters WHERE id = ?", (char_id,))
        return cur.rowcount > 0


# ---------- Проекты ----------

def list_projects(db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        rows = conn.execute(
            """
            SELECT p.*, COUNT(s.id) AS scene_count
            FROM projects p
            LEFT JOIN scenes s ON s.project_id = p.id
            GROUP BY p.id
            ORDER BY p.updated_at DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def create_project(
    title: str,
    idea: str = "",
    fmt: str = "shorts",
    db_path: Path = DB_PATH,
) -> dict[str, Any]:
    proj_id = uuid.uuid4().hex[:10]
    now = _utc_now()
    with get_conn(db_path) as conn:
        conn.execute(
            """
            INSERT INTO projects (id, title, idea, format, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (proj_id, title.strip() or "Новая серия", idea.strip(), fmt, now, now),
        )
    return get_project(proj_id, db_path=db_path)


def get_project(project_id: str, db_path: Path = DB_PATH) -> dict[str, Any] | None:
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not row:
            return None
        proj = dict(row)
        scenes = conn.execute(
            "SELECT * FROM scenes WHERE project_id = ? ORDER BY position ASC",
            (project_id,),
        ).fetchall()
        proj["scenes"] = [dict(s) for s in scenes]
        return proj


def update_project(project_id: str, fields: dict[str, Any], db_path: Path = DB_PATH) -> dict[str, Any] | None:
    allowed = {
        "title", "idea", "format", "music_path", "music_volume", "music_ducking",
        "subtitles_enabled", "subtitle_mode", "keep_video_length",
        "transition_type", "transition_duration", "color_preset", "lut_path",
        "logo_path", "logo_position", "logo_opacity",
        "intro_path", "outro_path", "output_path",
    }
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return get_project(project_id, db_path=db_path)
    updates["updated_at"] = _utc_now()
    clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [project_id]
    with get_conn(db_path) as conn:
        conn.execute(f"UPDATE projects SET {clause} WHERE id = ?", values)
    return get_project(project_id, db_path=db_path)


def delete_project(project_id: str, db_path: Path = DB_PATH) -> bool:
    with get_conn(db_path) as conn:
        cur = conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        return cur.rowcount > 0


# ---------- Сцены ----------

def replace_project_scenes(
    project_id: str,
    scenes_data: list[dict[str, Any]],
    db_path: Path = DB_PATH,
) -> list[dict[str, Any]]:
    with get_conn(db_path) as conn:
        conn.execute("DELETE FROM scenes WHERE project_id = ?", (project_id,))
        for idx, item in enumerate(scenes_data, start=1):
            scene_id = uuid.uuid4().hex[:10]
            conn.execute(
                """
                INSERT INTO scenes (
                    id, project_id, position, character_name,
                    image_prompt, motion_prompt, dialogue
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    scene_id,
                    project_id,
                    idx,
                    str(item.get("character_name", "")).strip(),
                    str(item.get("image_prompt", "")).strip(),
                    str(item.get("motion_prompt", "")).strip(),
                    str(item.get("dialogue", "")).strip(),
                ),
            )
        conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (_utc_now(), project_id))
        rows = conn.execute(
            "SELECT * FROM scenes WHERE project_id = ? ORDER BY position ASC",
            (project_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def add_scene(
    project_id: str,
    character_name: str = "",
    image_prompt: str = "",
    motion_prompt: str = "",
    dialogue: str = "",
    db_path: Path = DB_PATH,
) -> dict[str, Any]:
    scene_id = uuid.uuid4().hex[:10]
    with get_conn(db_path) as conn:
        row = conn.execute(
            "SELECT COALESCE(MAX(position), 0) AS max_pos FROM scenes WHERE project_id = ?",
            (project_id,),
        ).fetchone()
        pos = int(row["max_pos"]) + 1
        conn.execute(
            """
            INSERT INTO scenes (id, project_id, position, character_name, image_prompt, motion_prompt, dialogue)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (scene_id, project_id, pos, character_name, image_prompt, motion_prompt, dialogue),
        )
        conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (_utc_now(), project_id))
        created = conn.execute("SELECT * FROM scenes WHERE id = ?", (scene_id,)).fetchone()
        return dict(created)


def get_scene(scene_id: str, db_path: Path = DB_PATH) -> dict[str, Any] | None:
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT * FROM scenes WHERE id = ?", (scene_id,)).fetchone()
        return dict(row) if row else None


def update_scene(scene_id: str, fields: dict[str, Any], db_path: Path = DB_PATH) -> dict[str, Any] | None:
    allowed = {
        "character_name", "image_prompt", "motion_prompt", "dialogue",
        "video_path", "audio_path", "sfx_path", "sfx_volume",
        "trim_start", "trim_end", "position",
    }
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return get_scene(scene_id, db_path=db_path)
    clause = ", ".join(f"{k} = ?" for k in updates)
    values = list(updates.values()) + [scene_id]
    with get_conn(db_path) as conn:
        conn.execute(f"UPDATE scenes SET {clause} WHERE id = ?", values)
        row = conn.execute("SELECT * FROM scenes WHERE id = ?", (scene_id,)).fetchone()
        if row:
            conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (_utc_now(), row["project_id"]))
            return dict(row)
        return None


def delete_scene(scene_id: str, db_path: Path = DB_PATH) -> bool:
    with get_conn(db_path) as conn:
        row = conn.execute("SELECT project_id FROM scenes WHERE id = ?", (scene_id,)).fetchone()
        if not row:
            return False
        project_id = row["project_id"]
        conn.execute("DELETE FROM scenes WHERE id = ?", (scene_id,))
        remaining = conn.execute(
            "SELECT id FROM scenes WHERE project_id = ? ORDER BY position ASC",
            (project_id,),
        ).fetchall()
        for idx, item in enumerate(remaining, start=1):
            conn.execute("UPDATE scenes SET position = ? WHERE id = ?", (idx, item["id"]))
        conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (_utc_now(), project_id))
        return True


def reorder_scenes(project_id: str, scene_ids: list[str], db_path: Path = DB_PATH) -> None:
    with get_conn(db_path) as conn:
        for idx, sid in enumerate(scene_ids, start=1):
            conn.execute(
                "UPDATE scenes SET position = ? WHERE id = ? AND project_id = ?",
                (idx, sid, project_id),
            )
        conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (_utc_now(), project_id))
