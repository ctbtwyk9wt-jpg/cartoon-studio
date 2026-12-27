"""Генерация стилизованных ASS-субтитров (через faster-whisper или по тексту реплик)."""

from __future__ import annotations

import importlib.util
import threading
from pathlib import Path
from typing import Any

from app.config import get_settings


def is_whisper_available() -> bool:
    return importlib.util.find_spec("faster_whisper") is not None


def _format_ass_time(seconds: float) -> str:
    total_cs = max(0, int(round(seconds * 100)))
    cs = total_cs % 100
    total_s = total_cs // 100
    s = total_s % 60
    total_m = total_s // 60
    m = total_m % 60
    h = total_m // 60
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _escape_ass(text: str) -> str:
    return text.replace("\\", r"\\").replace("{", r"\{").replace("}", r"\}").replace("\n", r"\N")


def _ass_header(width: int, height: int) -> str:
    font_size = 64 if height >= width else 52
    margin_v = int(height * 0.16) if height >= width else int(height * 0.08)
    return (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {width}\n"
        f"PlayResY: {height}\n"
        "WrapStyle: 2\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Default,Arial,{font_size},&H00FFFFFF,&H0000FFFF,&H00121212,&H80000000,"
        f"-1,0,0,0,100,100,0,0,1,4,2,2,60,60,{margin_v},1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )


def _chunk_words(words: list[dict[str, Any]], max_words: int = 4) -> list[tuple[float, float, str]]:
    chunks: list[tuple[float, float, str]] = []
    buf: list[dict[str, Any]] = []
    for w in words:
        buf.append(w)
        text = str(w["word"]).strip()
        if len(buf) >= max_words or text.endswith((".", "!", "?", ",")):
            start = float(buf[0]["start"])
            end = float(buf[-1]["end"])
            phrase = " ".join(str(x["word"]).strip() for x in buf).strip()
            if phrase:
                chunks.append((start, max(end, start + 0.25), phrase))
            buf = []
    if buf:
        start = float(buf[0]["start"])
        end = float(buf[-1]["end"])
        phrase = " ".join(str(x["word"]).strip() for x in buf).strip()
        if phrase:
            chunks.append((start, max(end, start + 0.25), phrase))
    return chunks


_WHISPER_LOCK = threading.Lock()
_WHISPER_MODEL: Any = None
_WHISPER_MODEL_KEY: tuple[str, str, str] | None = None


def _get_whisper_model(model_size: str) -> Any:
    """Reuse a process-wide Whisper model instead of reloading weights per render."""
    global _WHISPER_MODEL, _WHISPER_MODEL_KEY
    from faster_whisper import WhisperModel  # type: ignore[import-not-found]

    settings = get_settings()
    key = (model_size, settings.whisper_device, settings.whisper_compute_type)
    with _WHISPER_LOCK:
        if _WHISPER_MODEL is None or _WHISPER_MODEL_KEY != key:
            _WHISPER_MODEL = WhisperModel(
                model_size,
                device=settings.whisper_device,
                compute_type=settings.whisper_compute_type,
            )
            _WHISPER_MODEL_KEY = key
        return _WHISPER_MODEL


def generate_ass_from_whisper(
    audio_video_path: Path,
    out_ass_path: Path,
    width: int,
    height: int,
    model_size: str | None = None,
) -> Path:
    """Transcribe the mixed soundtrack with faster-whisper and write ASS subtitles."""
    settings = get_settings()
    model = _get_whisper_model(model_size or settings.whisper_model)
    segments, _ = model.transcribe(str(audio_video_path), word_timestamps=True)

    events: list[str] = []
    for seg in segments:
        if getattr(seg, "words", None):
            word_dicts = [
                {"word": w.word, "start": w.start, "end": w.end} for w in seg.words if w.word and w.word.strip()
            ]
            for start, end, phrase in _chunk_words(word_dicts, max_words=4):
                events.append(
                    f"Dialogue: 0,{_format_ass_time(start)},{_format_ass_time(end)},Default,,0,0,0,,{_escape_ass(phrase)}"
                )
        else:
            text = (seg.text or "").strip()
            if text:
                events.append(
                    f"Dialogue: 0,{_format_ass_time(seg.start)},{_format_ass_time(seg.end)},Default,,0,0,0,,{_escape_ass(text)}"
                )

    out_ass_path.write_text(_ass_header(width, height) + "\n".join(events) + "\n", encoding="utf-8")
    return out_ass_path


def generate_ass_from_dialogue(
    timeline_entries: list[dict[str, Any]],
    out_ass_path: Path,
    width: int,
    height: int,
) -> Path:
    """Резервный генератор ASS-субтитров прямо по репликам сцен и их таймингам."""
    events: list[str] = []
    for entry in timeline_entries:
        text = str(entry.get("dialogue") or "").strip()
        if not text:
            continue
        start = float(entry["start"])
        end = float(entry["end"])
        words = text.split()
        if not words:
            continue
        # Делим длинную реплику на короткие фразы по 4 слова
        groups = [" ".join(words[i : i + 4]) for i in range(0, len(words), 4)]
        seg_dur = max(0.3, (end - start) / len(groups))
        for idx, grp in enumerate(groups):
            g_start = start + idx * seg_dur
            g_end = min(end, g_start + seg_dur)
            events.append(
                f"Dialogue: 0,{_format_ass_time(g_start)},{_format_ass_time(g_end)},Default,,0,0,0,,{_escape_ass(grp)}"
            )

    out_ass_path.write_text(_ass_header(width, height) + "\n".join(events) + "\n", encoding="utf-8")
    return out_ass_path
