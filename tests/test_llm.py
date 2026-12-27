"""Hybrid LLM client tests with mocked HTTP transports."""

from __future__ import annotations

import json

import httpx
from pydantic import BaseModel

from app.services.agents.llm_client import (
    OllamaJSONClient,
    OpenAICompatibleClient,
    _extract_json_block,
    build_llm_client,
    get_llm_status,
)


class MiniReply(BaseModel):
    title: str
    score: int


def test_extract_json_block_from_fenced_and_raw_text():
    assert json.loads(_extract_json_block('```json\n{"a": 1}\n```')) == {"a": 1}
    assert json.loads(_extract_json_block('prefix {"a": 2} suffix')) == {"a": 2}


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


def test_ollama_client_structured_and_chat():
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        if body.get("format") == "json":
            content = json.dumps({"title": "Moon", "score": 7})
        else:
            content = "Local reply"
        return httpx.Response(200, json={"message": {"content": content}})

    client = OllamaJSONClient(
        base_url="http://ollama.test",
        model="qwen2.5:7b",
        transport=httpx.MockTransport(handler),
    )
    structured = client.generate_structured("sys", "user", MiniReply)
    assert structured.title == "Moon"
    assert client.generate_chat("sys", [{"role": "user", "content": "Hi"}]) == "Local reply"


def test_cloud_client_requires_api_key():
    client = OpenAICompatibleClient(api_key="", base_url="https://api.example.com/v1", model="demo")
    try:
        client.generate_chat("sys", [{"role": "user", "content": "Hi"}])
        raise AssertionError("expected RuntimeError")
    except RuntimeError as exc:
        assert "CLOUD_LLM_API_KEY" in str(exc)


def test_provider_status_hides_secrets():
    client = OpenAICompatibleClient(api_key="super-secret", base_url="https://api.example.com/v1", model="demo")
    status = get_llm_status(client)
    assert status["provider"] == "cloud"
    assert "super-secret" not in json.dumps(status)
    assert "api_key" not in status
