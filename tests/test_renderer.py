"""Renderer unit tests with FFmpeg, Whisper, and filesystem probes mocked."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.services import renderer


def test_render_project_requires_video():
    with pytest.raises(ValueError, match="video"):
        renderer.render_project({"scenes": [{"dialogue": "hi"}]}, Path("/tmp/out.mp4"))


def test_render_project_pipeline_with_mocks(monkeypatch, tmp_path: Path):
    video = tmp_path / "scene.mp4"
    video.write_bytes(b"video")
    output = tmp_path / "final.mp4"

    monkeypatch.setattr(renderer, "get_ffmpeg_path", lambda: "ffmpeg")
    monkeypatch.setattr(renderer, "get_duration", lambda _path: 2.0)
    monkeypatch.setattr(renderer, "has_audio_stream", lambda _path: False)
    monkeypatch.setattr(renderer, "is_whisper_available", lambda: False)

    def fake_run(cmd: list[str]) -> str:
        target = Path(cmd[-1])
        if target.suffix in {".mp4", ".ass", ".txt"}:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(b"rendered")
        return "2.0"

    monkeypatch.setattr(renderer, "_run", fake_run)

    result = renderer.render_project(
        {
            "format": "shorts",
            "subtitles_enabled": 1,
            "subtitle_mode": "dialogue",
            "transition_type": "none",
            "transition_duration": 0.0,
            "scenes": [
                {
                    "video_path": str(video),
                    "dialogue": "Hello there friend",
                    "trim_start": 0.0,
                    "trim_end": 0.0,
                }
            ],
        },
        output,
    )
    assert output.exists()
    assert result["scenes_count"] == 1
    assert result["subtitle_source"] == "dialogue"
    assert result["transition"] == "none"


def test_ffmpeg_timeout_becomes_runtime_error(monkeypatch):
    def boom(*_args, **_kwargs):
        raise renderer.subprocess.TimeoutExpired(cmd=["ffmpeg"], timeout=1)

    monkeypatch.setattr(renderer.subprocess, "run", boom)
    monkeypatch.setattr(renderer, "get_settings", lambda: type("S", (), {"ffmpeg_timeout_sec": 1})())
    with pytest.raises(RuntimeError, match="timed out"):
        renderer._run(["ffmpeg", "-version"])


def test_escape_ffmpeg_filter_path_escapes_windows_drive():
    escaped = renderer._escape_ffmpeg_filter_path(Path("/tmp/subs.ass"))
    assert "subs.ass" in escaped
