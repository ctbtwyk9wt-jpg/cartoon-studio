"""Auto-Animatic generator: AI keyframe images + FFmpeg Ken Burns animation + free edge-tts voiceover."""

from __future__ import annotations

import asyncio
import os
import re
import subprocess
import urllib.parse
from pathlib import Path
from typing import Any

import httpx

from app import db

FFMPEG_BIN = os.getenv("FFMPEG_BIN", "ffmpeg")
FFPROBE_BIN = os.getenv("FFPROBE_BIN", "ffprobe")

CYRILLIC_RE = re.compile(r"[А-Яа-яЁё]")
DEFAULT_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def _detect_voice(text: str, requested_voice: str = "auto") -> str:
    if requested_voice and requested_voice != "auto":
        return requested_voice
    if CYRILLIC_RE.search(text):
        return "ru-RU-DmitryNeural"
    return "en-US-AriaNeural"


def _probe_duration(media_path: Path, default: float = 4.0) -> float:
    try:
        res = subprocess.run(
            [
                FFPROBE_BIN,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(media_path),
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
        )
        val = float(res.stdout.strip())
        return max(2.0, min(val + 0.4, 25.0))
    except Exception:  # noqa: BLE001
        return default


def _escape_drawtext(text: str) -> str:
    cleaned = text.replace("\\", " ").replace(":", " ").replace("'", "").replace("%", "pct")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:70]


def render_fallback_frame(
    output_png: Path,
    scene_number: int,
    character_name: str,
    caption: str,
    width: int = 720,
    height: int = 1280,
) -> Path:
    """Render a clean dark storyboard PNG via FFmpeg (offline/CI-safe fallback)."""
    output_png.parent.mkdir(parents=True, exist_ok=True)
    palette = ["#1e293b", "#1e1b4b", "#172554", "#1f2937", "#312e81", "#0f172a"]
    bg = palette[(scene_number - 1) % len(palette)]

    title = _escape_drawtext(f"Scene {scene_number} - {character_name or 'Cartoon'}")
    sub = _escape_drawtext(caption or "Generated storyboard frame")

    font_opt = f":fontfile='{DEFAULT_FONT}'" if Path(DEFAULT_FONT).exists() else ""
    vf = (
        f"drawtext=text='{title}'{font_opt}:fontcolor=white:fontsize=38:"
        f"x=(w-text_w)/2:y=(h-text_h)/2-40,"
        f"drawtext=text='{sub}'{font_opt}:fontcolor=#cbd5e1:fontsize=24:"
        f"x=(w-text_w)/2:y=(h-text_h)/2+30"
    )

    subprocess.run(
        [
            FFMPEG_BIN,
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"color=c={bg}:s={width}x{height}:d=1",
            "-vf",
            vf,
            "-frames:v",
            "1",
            str(output_png),
        ],
        capture_output=True,
        check=True,
        timeout=30,
    )
    return output_png


def generate_scene_image(
    prompt: str,
    output_png: Path,
    scene_number: int,
    character_name: str = "",
    caption: str = "",
    width: int = 720,
    height: int = 1280,
    use_ai_images: bool = True,
) -> tuple[Path, bool]:
    """Fetch an AI illustration by image_prompt (Pollinations) or fall back to a storyboard PNG.

    Returns (path, used_fallback).
    """
    output_png.parent.mkdir(parents=True, exist_ok=True)
    if use_ai_images and prompt.strip():
        encoded = urllib.parse.quote(prompt.strip()[:450], safe="")
        url = (
            f"https://image.pollinations.ai/prompt/{encoded}"
            f"?width={width}&height={height}&nologo=true&seed={1000 + scene_number}"
        )
        try:
            with httpx.Client(timeout=35.0, follow_redirects=True) as client:
                resp = client.get(url)
                ctype = resp.headers.get("content-type", "")
                if resp.status_code == 200 and ctype.startswith("image/") and len(resp.content) > 4096:
                    output_png.write_bytes(resp.content)
                    return output_png, False
        except Exception:  # noqa: BLE001
            pass

    render_fallback_frame(
        output_png=output_png,
        scene_number=scene_number,
        character_name=character_name,
        caption=caption,
        width=width,
        height=height,
    )
    return output_png, True


async def _synth_edge_tts(text: str, voice: str, output_mp3: Path) -> None:
    import edge_tts

    communicate = edge_tts.Communicate(text, voice)
    await communicate.save(str(output_mp3))


def generate_scene_voiceover(
    dialogue: str,
    output_mp3: Path,
    voice: str = "auto",
    use_tts: bool = True,
) -> tuple[Path | None, float]:
    """Synthesize speech with edge-tts (free) or return (None, 4.0) if silent/unavailable."""
    output_mp3.parent.mkdir(parents=True, exist_ok=True)
    text = dialogue.strip()
    if not text or not use_tts:
        return None, 4.0

    selected_voice = _detect_voice(text, voice)
    try:
        asyncio.run(_synth_edge_tts(text, selected_voice, output_mp3))
        if output_mp3.exists() and output_mp3.stat().st_size > 512:
            return output_mp3, _probe_duration(output_mp3, default=4.0)
    except Exception:  # noqa: BLE001
        pass

    return None, 4.0


def animate_image_to_clip(
    image_png: Path,
    output_mp4: Path,
    duration_sec: float = 4.0,
    width: int = 720,
    height: int = 1280,
    fps: int = 30,
) -> Path:
    """Turn a static scene PNG into a smooth Ken Burns zoom-in MP4 clip via FFmpeg."""
    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    frames = max(24, int(duration_sec * fps))

    # Scale up slightly then smoothly zoom in with zoompan
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},"
        f"zoompan=z='min(zoom+0.0015,1.15)':d={frames}:"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={width}x{height}:fps={fps},"
        "format=yuv420p"
    )

    subprocess.run(
        [
            FFMPEG_BIN,
            "-y",
            "-loop",
            "1",
            "-i",
            str(image_png),
            "-vf",
            vf,
            "-t",
            f"{duration_sec:.2f}",
            "-r", "30", "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(output_mp4),
        ],
        capture_output=True,
        check=True,
        timeout=90,
    )
    return output_mp4


def generate_animatic_assets_for_project(
    project_id: str,
    voice: str = "auto",
    overwrite: bool = False,
    use_ai_images: bool = True,
    use_tts: bool = True,
) -> dict[str, Any]:
    """Auto-generate Ken Burns MP4 clips and neural voiceovers for all scenes in a project."""
    project = db.get_project(project_id)
    if not project:
        raise KeyError(f"Project not found: {project_id}")

    scenes = project.get("scenes") or []
    if not scenes:
        raise ValueError("Project has no scenes yet. Generate a script first.")

    is_shorts = project.get("format", "shorts") == "shorts"
    width, height = (720, 1280) if is_shorts else (1280, 720)

    projects_root = Path(os.getenv("PROJECTS_DIR", "./projects")).resolve()
    assets_dir = projects_root / project_id / "auto_assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    generated_clips = 0
    generated_voices = 0
    fallback_frames = 0

    for idx, scene in enumerate(scenes, start=1):
        sid = scene["id"]
        updates: dict[str, Any] = {}

        # 1. Voiceover
        duration_sec = 4.0
        existing_audio = scene.get("audio_path")
        if overwrite or not existing_audio or not Path(existing_audio).exists():
            audio_out = assets_dir / f"scene_{idx:02d}_{sid}_voice.mp3"
            voice_path, duration_sec = generate_scene_voiceover(
                dialogue=scene.get("dialogue", ""),
                output_mp3=audio_out,
                voice=voice,
                use_tts=use_tts,
            )
            if voice_path is not None:
                updates["audio_path"] = str(voice_path)
                generated_voices += 1
        else:
            duration_sec = _probe_duration(Path(existing_audio), default=4.0)

        # 2. Image + Ken Burns MP4 clip
        existing_video = scene.get("video_path")
        if overwrite or not existing_video or not Path(existing_video).exists():
            frame_png = assets_dir / f"scene_{idx:02d}_{sid}_frame.png"
            clip_mp4 = assets_dir / f"scene_{idx:02d}_{sid}_clip.mp4"

            _, used_fallback = generate_scene_image(
                prompt=scene.get("image_prompt", ""),
                output_png=frame_png,
                scene_number=idx,
                character_name=scene.get("character_name", ""),
                caption=scene.get("dialogue", "") or scene.get("image_prompt", ""),
                width=width,
                height=height,
                use_ai_images=use_ai_images,
            )
            if used_fallback:
                fallback_frames += 1

            animate_image_to_clip(
                image_png=frame_png,
                output_mp4=clip_mp4,
                duration_sec=duration_sec,
                width=width,
                height=height,
            )
            updates["video_path"] = str(clip_mp4)
            generated_clips += 1

        if updates:
            db.update_scene(sid, updates)

    refreshed = db.get_project(project_id)
    return {
        "project_id": project_id,
        "generated_clips": generated_clips,
        "generated_voices": generated_voices,
        "fallback_frames": fallback_frames,
        "total_scenes": len(refreshed.get("scenes", [])) if refreshed else len(scenes),
    }
