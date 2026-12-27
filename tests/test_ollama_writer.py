"""Script generation against mocked Ollama and cloud LLM backends."""

from __future__ import annotations

import json

import httpx
import pytest

from app.services import ollama_writer


def test_check_ollama_status_when_cloud_key_present(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "auto")
    monkeypatch.setenv("CLOUD_LLM_API_KEY", "abc")
    monkeypatch.setenv("CLOUD_LLM_MODEL", "demo-model")
    status = ollama_writer.check_ollama_status()
    assert status["running"] is True
    assert status["model_ready"] is True
    assert "demo-model" in status["model"]


def test_check_ollama_status_offline(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.delenv("CLOUD_LLM_API_KEY", raising=False)
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:9")
    status = ollama_writer.check_ollama_status()
    assert status["running"] is False
    assert status["model_ready"] is False


def test_generate_script_from_ollama(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.delenv("CLOUD_LLM_API_KEY", raising=False)

    payload = {
        "message": {
            "content": json.dumps(
                {
                    "title": "Moon Cat",
                    "scenes": [
                        {
                            "character_name": "RoboCat",
                            "image_prompt": "cat",
                            "motion_prompt": "jump",
                            "dialogue": "Go",
                        }
                    ],
                }
            )
        }
    }

    class FakeResponse:
        def read(self) -> bytes:
            return json.dumps(payload).encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(ollama_writer.urllib.request, "urlopen", lambda *args, **kwargs: FakeResponse())
    result = ollama_writer.generate_script("Cat flies", [{"name": "RoboCat", "visual_prompt": "cyber cat"}])
    assert result["title"] == "Moon Cat"
    assert len(result["scenes"]) == 1


def test_generate_script_rejects_invalid_json(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    monkeypatch.delenv("CLOUD_LLM_API_KEY", raising=False)

    class FakeResponse:
        def read(self) -> bytes:
            return json.dumps({"message": {"content": "not-json"}}).encode("utf-8")

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(ollama_writer.urllib.request, "urlopen", lambda *args, **kwargs: FakeResponse())
    with pytest.raises(RuntimeError, match="JSON"):
        ollama_writer.generate_script("Cat flies", [])


def test_generate_script_cloud_path(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "cloud")
    monkeypatch.setenv("CLOUD_LLM_API_KEY", "cloud-key")
    monkeypatch.setenv("CLOUD_LLM_BASE_URL", "https://api.example.com/v1")
    monkeypatch.setenv("CLOUD_LLM_MODEL", "demo")

    def handler(request: httpx.Request) -> httpx.Response:
        content = json.dumps(
            {
                "title": "Cloud Title",
                "scenes": [{"character_name": "A", "image_prompt": "p", "motion_prompt": "m", "dialogue": "d"}],
            }
        )
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    transport = httpx.MockTransport(handler)
    original_client = httpx.Client

    def factory(*args, **kwargs):
        kwargs["transport"] = transport
        return original_client(*args, **kwargs)

    monkeypatch.setattr(ollama_writer.httpx, "Client", factory)
    result = ollama_writer.generate_script("Idea here", [])
    assert result["title"] == "Cloud Title"


def test_generate_script_cloud_requires_key(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "cloud")
    monkeypatch.setenv("CLOUD_LLM_API_KEY", "")
    with pytest.raises(RuntimeError, match="CLOUD_LLM_API_KEY"):
        ollama_writer.generate_script("Idea here", [])
