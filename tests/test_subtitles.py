"""ASS subtitle helpers that do not require Whisper or FFmpeg."""

from __future__ import annotations

from pathlib import Path

from app.services.subtitles import (
    _chunk_words,
    _escape_ass,
    _format_ass_time,
    generate_ass_from_dialogue,
)


def test_format_ass_time_rounds_centiseconds():
    assert _format_ass_time(0) == "0:00:00.00"
    assert _format_ass_time(1.234) == "0:00:01.23"
    assert _format_ass_time(3661.5) == "1:01:01.50"


def test_escape_ass_special_characters():
    assert _escape_ass(r"a\b{c}\n") == r"a\\b\{c\}\\n"
    assert "\\N" in _escape_ass("line1\nline2")


def test_chunk_words_splits_on_punctuation_and_max_words():
    words = [
        {"word": "Hello", "start": 0.0, "end": 0.3},
        {"word": "brave", "start": 0.3, "end": 0.6},
        {"word": "world.", "start": 0.6, "end": 0.9},
        {"word": "Next", "start": 1.0, "end": 1.2},
    ]
    chunks = _chunk_words(words, max_words=4)
    assert chunks[0][2] == "Hello brave world."
    assert chunks[1][2] == "Next"


def test_generate_ass_from_dialogue_writes_events(tmp_path: Path):
    out = tmp_path / "subs.ass"
    generate_ass_from_dialogue(
        [{"start": 0.0, "end": 2.0, "dialogue": "one two three four five"}],
        out,
        width=1080,
        height=1920,
    )
    text = out.read_text(encoding="utf-8")
    assert "PlayResX: 1080" in text
    assert "Dialogue:" in text
    assert "one two three four" in text
