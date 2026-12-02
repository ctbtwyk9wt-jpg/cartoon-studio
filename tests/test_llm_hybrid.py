"""Tests for hybrid LLM client (Cloud OpenAI-compatible + local Ollama), provider endpoint, and PWA manifest."""

from __future__ import annotations

import json

import httpx
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.main import app
from app.services.agents.llm_client import (
    OllamaJSONClient,
    OpenAICompatibleClient,
    build_llm_client,
)


class MiniReply(BaseModel):
    title: str
    score: int


def test_build_llm_client_switches_via_env(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "auto")
    monkeypatch.delenv("CLOUD_LLM_API_KEY", raising=False)
    c1 = build_llm_client()
    assert isinstance(c1, OllamaJSONClient)

    monkeypatch.setenv("CLOUD_LLM_API_KEY", "test-secret-key")
    monkeypatch.setenv("CLOUD_LLM_MODEL", "llama-3.3-70b-versatile")
    c2 = build_llm_client()
    assert isinstance(c2, OpenAICompatibleClient)
    assert c2.model == "llama-3.3-70b-versatile"

    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    c3 = build_llm_client()
    assert isinstance(c3, OllamaJSONClient)


def test_openai_compatible_client_structured_and_chat():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer demo-key"
        body = json.loads(request.content.decode("utf-8"))
        if body.get("response_format"):
            content = json.dumps({"title": "Space Cat", "score": 95})
        else:
            content = "Cloud specialist reply ready!"
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    client = OpenAICompatibleClient(
        api_key="demo-key",
        base_url="https://api.example.com/v1",
        model="demo-model",
        transport=httpx.MockTransport(handler),
    )

    structured = client.generate_structured("Return JSON", "Topic: Space Cat", MiniReply)
    assert structured.title == "Space Cat"
    assert structured.score == 95

    reply = client.generate_chat("Be helpful", [{"role": "user", "content": "Hi"}])
    assert reply == "Cloud specialist reply ready!"


def test_provider_status_and_pwa_manifest_endpoints():
    client = TestClient(app)

    prov = client.get("/api/agents/provider")
    assert prov.status_code == 200
    data = prov.json()
    assert "provider" in data and "mode" in data and "model" in data
    assert "api_key" not in data

    manifest = client.get("/manifest.json")
    assert manifest.status_code == 200
    m = manifest.json()
    assert m["start_url"] == "/agents"
    assert m["display"] == "standalone"
