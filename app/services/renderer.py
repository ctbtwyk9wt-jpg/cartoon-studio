"""FFmpeg-движок сборки серии (v2: trim, SFX, xfade, ducking, логотип, LUT, интро/аутро, субтитры)."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from app.config import PRESETS, get_ffmpeg_path, get_ffprobe_path, get_settings
from app.services.subtitles import (
    generate_ass_from_dialogue,
    generate_ass_from_whisper,
    is_whisper_available,
)

COLOR_PRESETS: dict[str, str] = {
    "none": "",
    "warm_cartoon": "eq=contrast=1.06:saturation=1.22:brightness=0.02,colorbalance=rs=0.04:gs=0.01:bs=-0.04",
    "cinematic": "eq=contrast=1.12:saturation=1.08:gamma=0.96,colorbalance=rs=-0.02:bs=0.04:rh=0.03:bh=-0.02",
    "vibrant": "eq=contrast=1.10:saturation=1.35:brightness=0.01",
    "soft_pastel": "eq=contrast=0.94:saturation=0.88:brightness=0.04",
}

VALID_TRANSITIONS = {"none", "fade", "dissolve", "wipeleft", "wiperight", "slideleft", "smoothleft"}

LOGO_POSITIONS: dict[str, str] = {
    "top_right": "W-w-36:36",
    "top_left": "36:36",
    "bottom_right": "W-w-36:H-h-36",
    "bottom_left": "36:H-h-36",
}


def _run(cmd: list[str]) -> str:
    timeout = get_settings().ffmpeg_timeout_sec
    try:
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"FFmpeg timed out after {timeout} seconds") from exc
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg error:\n{result.stderr[-1600:]}")
    return result.stdout.strip()


def get_duration(file_path: Path) -> float:
    out = _run(
        [
            get_ffprobe_path(),
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(file_path),
        ]
    )
    return float(out)


def has_audio_stream(file_path: Path) -> bool:
    out = _run(
        [
            get_ffprobe_path(),
            "-v",
            "error",
            "-select_streams",
            "a",
            "-show_entries",
            "stream=index",
            "-of",
            "csv=p=0",
            str(file_path),
        ]
    )
    return bool(out.strip())


def _escape_ffmpeg_filter_path(path: Path) -> str:
    """Корректно экранирует путь для фильтров ass= и lut3d= на Windows и Linux."""
    s = path.resolve().as_posix()
    return s.replace(":", r"\:").replace("'", r"\'")


def _normalize_standalone_clip(
    video_path: Path,
    out_path: Path,
    width: int,
    height: int,
    fps: int,
) -> float:
    """Нормализует интро или аутро к тому же разрешению, FPS и 48kHz стерео."""
    ffmpeg = get_ffmpeg_path()
    dur = get_duration(video_path)
    vf = f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},fps={fps},format=yuv420p"
    if has_audio_stream(video_path):
        cmd = [
            ffmpeg,
            "-y",
            "-i",
            str(video_path),
            "-vf",
            vf,
            "-af",
            "aresample=48000,aformat=channel_layouts=stereo",
            "-map",
            "0:v:0",
            "-map",
            "0:a:0",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(out_path),
        ]
    else:
        cmd = [
            ffmpeg,
            "-y",
            "-i",
            str(video_path),
            "-f",
            "lavfi",
            "-i",
            "anullsrc=channel_layout=stereo:sample_rate=48000",
            "-vf",
            vf,
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-t",
            f"{dur:.3f}",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(out_path),
        ]
    _run(cmd)
    return dur


def _normalize_scene(
    scene: dict[str, Any],
    out_path: Path,
    width: int,
    height: int,
    fps: int,
    pause_sec: float,
    keep_video_length: bool,
) -> float:
    """Нормализует сцену: trim_start/trim_end, синхронизация голоса и подмешивание SFX."""
    ffmpeg = get_ffmpeg_path()
    video_path = Path(scene["video_path"])
    audio_path = Path(scene["audio_path"]) if scene.get("audio_path") else None
    sfx_path = Path(scene["sfx_path"]) if scene.get("sfx_path") else None
    sfx_volume = max(0.0, min(2.0, float(scene.get("sfx_volume") or 0.65)))

    has_voice = bool(audio_path and audio_path.exists())
    has_sfx = bool(sfx_path and sfx_path.exists())

    raw_vid_dur = get_duration(video_path)
    trim_start = max(0.0, float(scene.get("trim_start") or 0.0))
    trim_end = max(0.0, float(scene.get("trim_end") or 0.0))
    effective_vid_dur = max(0.25, raw_vid_dur - trim_start - trim_end)
    aud_dur = get_duration(audio_path) if has_voice and audio_path else 0.0

    vf_parts = [
        f"scale={width}:{height}:force_original_aspect_ratio=increase",
        f"crop={width}:{height}",
        f"fps={fps}",
        "format=yuv420p",
    ]

    input_trim: list[str] = []
    if trim_start > 0.0:
        input_trim.extend(["-ss", f"{trim_start:.3f}"])
    if trim_start > 0.0 or trim_end > 0.0:
        input_trim.extend(["-t", f"{effective_vid_dur:.3f}"])

    if has_voice:
        target_dur = max(effective_vid_dur, aud_dur + pause_sec) if keep_video_length else (aud_dur + pause_sec)
        if target_dur > effective_vid_dur + 0.05:
            extra = target_dur - effective_vid_dur
            vf_parts.append(f"tpad=stop_mode=clone:stop_duration={extra:.3f}")
    else:
        target_dur = effective_vid_dur

    vf = ",".join(vf_parts)
    inputs: list[str] = [*input_trim, "-i", str(video_path)]
    filter_parts: list[str] = [f"[0:v]{vf}[vout]"]

    # Определяем базовую аудиодорожку сцены (озвучка, звук из видео или тишина)
    next_idx = 1
    if has_voice and audio_path:
        inputs.extend(["-i", str(audio_path)])
        voice_idx = next_idx
        next_idx += 1
        filter_parts.append(
            f"[{voice_idx}:a]apad=whole_dur={target_dur:.3f},aresample=48000,aformat=channel_layouts=stereo[abase]"
        )
    elif has_audio_stream(video_path):
        filter_parts.append(
            f"[0:a]apad=whole_dur={target_dur:.3f},aresample=48000,aformat=channel_layouts=stereo[abase]"
        )
    else:
        inputs.extend(["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"])
        sil_idx = next_idx
        next_idx += 1
        filter_parts.append(f"[{sil_idx}:a]atrim=0:{target_dur:.3f},asetpts=PTS-STARTPTS[abase]")

    # Подмешиваем SFX-эффект сцены (если загружен)
    if has_sfx and sfx_path:
        inputs.extend(["-i", str(sfx_path)])
        sfx_idx = next_idx
        filter_parts.append(
            f"[{sfx_idx}:a]volume={sfx_volume:.3f},aresample=48000,"
            f"aformat=channel_layouts=stereo,apad=whole_dur={target_dur:.3f}[asfx]"
        )
        filter_parts.append("[abase][asfx]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[aout]")
        audio_map = "[aout]"
    else:
        audio_map = "[abase]"

    cmd = [
        ffmpeg,
        "-y",
        *inputs,
        "-filter_complex",
        ";".join(filter_parts),
        "-map",
        "[vout]",
        "-map",
        audio_map,
        "-t",
        f"{target_dur:.3f}",
        "-c:v",
        "libx264",
        "-preset",
        "veryfast",
        "-crf",
        "20",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        str(out_path),
    ]
    _run(cmd)
    return target_dur


def _merge_scenes_with_transitions(
    clip_paths: list[Path],
    durations: list[float],
    out_path: Path,
    transition_type: str,
    transition_duration: float,
) -> tuple[float, float]:
    """
    Склеивает нормализованные сцены: либо быстро через concat,
    либо с плавными видео/аудио переходами xfade + acrossfade.
    Возвращает (итоговая_длительность, фактическая_длительность_перехода).
    """
    ffmpeg = get_ffmpeg_path()
    n = len(clip_paths)
    if n == 1:
        shutil.copy2(clip_paths[0], out_path)
        return durations[0], 0.0

    tr = transition_type if transition_type in VALID_TRANSITIONS else "none"
    if tr == "none" or transition_duration <= 0.05:
        concat_list = out_path.parent / "concat_scenes.txt"
        concat_list.write_text(
            "\n".join(f"file '{p.resolve().as_posix()}'" for p in clip_paths),
            encoding="utf-8",
        )
        _run(
            [
                ffmpeg,
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_list),
                "-c",
                "copy",
                str(out_path),
            ]
        )
        return sum(durations), 0.0

    # Ограничиваем длительность перехода, чтобы короткий клип не сломал xfade
    min_dur = min(durations)
    td = round(min(transition_duration, max(0.1, min_dur * 0.4)), 3)

    inputs: list[str] = []
    for p in clip_paths:
        inputs.extend(["-i", str(p)])

    filter_parts: list[str] = []
    # Нормализуем таймбазы всех клипов перед xfade
    for i in range(n):
        filter_parts.append(f"[{i}:v]setpts=PTS-STARTPTS,fps=30,format=yuv420p[v{i}]")
        filter_parts.append(
            f"[{i}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS[a{i}]"
        )

    cur_v = "v0"
    cur_a = "a0"
    cum_dur = durations[0]

    for i in range(1, n):
        offset = max(0.0, cum_dur - td)
        next_v = f"xv{i}" if i < n - 1 else "vout"
        next_a = f"xa{i}" if i < n - 1 else "aout"
        filter_parts.append(f"[{cur_v}][v{i}]xfade=transition={tr}:duration={td:.3f}:offset={offset:.3f}[{next_v}]")
        filter_parts.append(f"[{cur_a}][a{i}]acrossfade=d={td:.3f}:c1=tri:c2=tri[{next_a}]")
        cur_v = next_v
        cur_a = next_a
        cum_dur = cum_dur + durations[i] - td

    _run(
        [
            ffmpeg,
            "-y",
            *inputs,
            "-filter_complex",
            ";".join(filter_parts),
            "-map",
            "[vout]",
            "-map",
            "[aout]",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            str(out_path),
        ]
    )
    return cum_dur, td


def render_project(project: dict[str, Any], output_path: Path) -> dict[str, Any]:
    """Полный рендер проекта v2: сцены + SFX + xfade + LUT + лого + субтитры + ducking + интро/аутро."""
    ffmpeg = get_ffmpeg_path()
    ready_scenes = [s for s in project.get("scenes", []) if s.get("video_path") and Path(s["video_path"]).exists()]
    if not ready_scenes:
        raise ValueError("No scenes have an uploaded video file.")

    fmt = project.get("format", "shorts")
    width, height = PRESETS.get(fmt, PRESETS["shorts"])
    music_volume = max(0.0, min(1.0, float(project.get("music_volume", 0.18))))
    music_ducking = bool(project.get("music_ducking", True))
    music_path = Path(project["music_path"]) if project.get("music_path") else None
    keep_video_length = bool(project.get("keep_video_length", False))
    subtitles_enabled = bool(project.get("subtitles_enabled", True))
    subtitle_mode = str(project.get("subtitle_mode") or "auto")
    transition_type = str(project.get("transition_type") or "fade")
    transition_duration = float(project.get("transition_duration") or 0.4)
    color_preset = str(project.get("color_preset") or "none")
    lut_path = Path(project["lut_path"]) if project.get("lut_path") else None
    logo_path = Path(project["logo_path"]) if project.get("logo_path") else None
    logo_position = str(project.get("logo_position") or "top_right")
    logo_opacity = max(0.1, min(1.0, float(project.get("logo_opacity") or 0.85)))
    intro_path = Path(project["intro_path"]) if project.get("intro_path") else None
    outro_path = Path(project["outro_path"]) if project.get("outro_path") else None

    with tempfile.TemporaryDirectory(prefix="cs_render_v2_") as tmp:
        tmp_dir = Path(tmp)
        normalized_paths: list[Path] = []
        durations: list[float] = []

        for idx, scene in enumerate(ready_scenes, start=1):
            shot_out = tmp_dir / f"shot_{idx:03d}.mp4"
            dur = _normalize_scene(
                scene=scene,
                out_path=shot_out,
                width=width,
                height=height,
                fps=30,
                pause_sec=0.25,
                keep_video_length=keep_video_length,
            )
            normalized_paths.append(shot_out)
            durations.append(dur)

        # Склеиваем сцены с переходами (или без)
        merged_main = tmp_dir / "merged_main.mp4"
        main_duration, actual_td = _merge_scenes_with_transitions(
            clip_paths=normalized_paths,
            durations=durations,
            out_path=merged_main,
            transition_type=transition_type,
            transition_duration=transition_duration,
        )

        # Пересчитываем таймкоды реплик с учетом нахлеста xfade
        timeline_entries: list[dict[str, Any]] = []
        cursor = 0.0
        for idx, (scene, dur) in enumerate(zip(ready_scenes, durations, strict=True)):
            start = max(0.0, cursor - (actual_td if idx > 0 else 0.0))
            end = start + dur
            timeline_entries.append({"start": start, "end": end, "dialogue": scene.get("dialogue", "")})
            cursor = end

        # Генерируем субтитры для основной части
        subtitle_source = "off"
        ass_path: Path | None = None
        if subtitles_enabled:
            candidate_ass = tmp_dir / "subs.ass"
            use_whisper = (subtitle_mode in ("auto", "whisper")) and is_whisper_available()
            if use_whisper:
                try:
                    ass_path = generate_ass_from_whisper(merged_main, candidate_ass, width, height)
                    subtitle_source = "faster-whisper"
                except Exception:  # noqa: BLE001
                    ass_path = generate_ass_from_dialogue(timeline_entries, candidate_ass, width, height)
                    subtitle_source = "dialogue_fallback"
            else:
                ass_path = generate_ass_from_dialogue(timeline_entries, candidate_ass, width, height)
                subtitle_source = "dialogue"

        # Финальная обработка основной части: цвет/LUT + логотип + субтитры + музыка/ducking
        styled_main = tmp_dir / "styled_main.mp4"
        has_music = bool(music_path and music_path.exists())
        has_logo = bool(logo_path and logo_path.exists())
        has_lut = bool(lut_path and lut_path.exists())
        preset_vf = COLOR_PRESETS.get(color_preset, "")

        inputs: list[str] = ["-i", str(merged_main)]
        filter_parts: list[str] = []
        next_idx = 1

        # --- Видеопоток основной части ---
        cur_v = "0:v"
        v_chain: list[str] = []
        if has_lut and lut_path:
            v_chain.append(f"lut3d=file='{_escape_ffmpeg_filter_path(lut_path)}'")
        elif preset_vf:
            v_chain.append(preset_vf)

        if v_chain:
            filter_parts.append(f"[{cur_v}]{','.join(v_chain)}[vcol]")
            cur_v = "vcol"

        if has_logo and logo_path:
            inputs.extend(["-i", str(logo_path)])
            logo_idx = next_idx
            next_idx += 1
            logo_w = max(80, int(width * 0.14))
            pos_expr = LOGO_POSITIONS.get(logo_position, LOGO_POSITIONS["top_right"])
            filter_parts.append(
                f"[{logo_idx}:v]scale={logo_w}:-1,format=rgba,colorchannelmixer=aa={logo_opacity:.2f}[logo_rgba]"
            )
            filter_parts.append(f"[{cur_v}][logo_rgba]overlay={pos_expr}[vlogo]")
            cur_v = "vlogo"

        if ass_path:
            filter_parts.append(f"[{cur_v}]ass='{_escape_ffmpeg_filter_path(ass_path)}'[vsub]")
            cur_v = "vsub"

        need_v_reencode = cur_v != "0:v"

        # --- Аудиопоток основной части (музыка + ducking) ---
        cur_a = "0:a"
        if has_music and music_path:
            inputs.extend(["-stream_loop", "-1", "-i", str(music_path)])
            bgm_idx = next_idx
            next_idx += 1
            fade_dur = min(1.5, max(0.3, main_duration * 0.1))
            fade_start = max(0.0, main_duration - fade_dur)
            filter_parts.append(
                f"[{bgm_idx}:a]volume={music_volume:.3f},"
                f"afade=t=out:st={fade_start:.3f}:d={fade_dur:.3f},"
                "aresample=48000,aformat=channel_layouts=stereo[bgm_raw]"
            )
            if music_ducking:
                filter_parts.append("[0:a]asplit=2[voice_main][voice_sc]")
                filter_parts.append(
                    "[bgm_raw][voice_sc]sidechaincompress="
                    "threshold=0.02:ratio=6:attack=120:release=450:makeup=1[bgm_ducked]"
                )
                filter_parts.append(
                    "[voice_main][bgm_ducked]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[aout]"
                )
            else:
                filter_parts.append("[0:a][bgm_raw]amix=inputs=2:duration=first:dropout_transition=2:normalize=0[aout]")
            cur_a = "aout"

        if filter_parts:
            cmd = [ffmpeg, "-y", *inputs, "-filter_complex", ";".join(filter_parts)]
            cmd.extend(["-map", f"[{cur_v}]" if need_v_reencode else "0:v:0"])
            cmd.extend(["-map", f"[{cur_a}]" if cur_a != "0:a" else "0:a:0"])
            if need_v_reencode:
                cmd.extend(["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p"])
            else:
                cmd.extend(["-c:v", "copy"])
            if cur_a != "0:a":
                cmd.extend(["-c:a", "aac", "-b:a", "192k", "-shortest"])
            else:
                cmd.extend(["-c:a", "copy"])
            cmd.append(str(styled_main))
            _run(cmd)
        else:
            shutil.copy2(merged_main, styled_main)

        # --- Вклейка Интро и Аутро (если загружены) ---
        final_parts: list[Path] = []
        total_duration = main_duration

        if intro_path and intro_path.exists():
            intro_norm = tmp_dir / "intro_norm.mp4"
            total_duration += _normalize_standalone_clip(intro_path, intro_norm, width, height, 30)
            final_parts.append(intro_norm)

        final_parts.append(styled_main)

        if outro_path and outro_path.exists():
            outro_norm = tmp_dir / "outro_norm.mp4"
            total_duration += _normalize_standalone_clip(outro_path, outro_norm, width, height, 30)
            final_parts.append(outro_norm)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        if len(final_parts) == 1:
            shutil.copy2(styled_main, output_path)
        else:
            final_concat = tmp_dir / "final_concat.txt"
            final_concat.write_text(
                "\n".join(f"file '{p.resolve().as_posix()}'" for p in final_parts),
                encoding="utf-8",
            )
            _run(
                [
                    ffmpeg,
                    "-y",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(final_concat),
                    "-c",
                    "copy",
                    "-movflags",
                    "+faststart",
                    str(output_path),
                ]
            )

    return {
        "duration": total_duration,
        "scenes_count": len(ready_scenes),
        "subtitle_source": subtitle_source,
        "transition": transition_type if actual_td > 0 else "none",
        "ducking": bool(has_music and music_ducking),
        "output_path": str(output_path),
    }
