"""Hybrid LLM client supporting local Ollama and OpenAI-compatible Cloud APIs (Groq, OpenRouter, DeepSeek, Gemini)."""

from __future__ import annotations

import json
import os
import re
from typing import Any, Protocol, TypeVar

import httpx
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMClient(Protocol):
    """Protocol implemented by OllamaJSONClient, OpenAICompatibleClient, and test fakes."""

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
    ) -> T:
        ...

    def generate_chat(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
    ) -> str:
        ...


def _extract_json_block(raw_text: str) -> str:
    text = raw_text.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, flags=re.DOTALL)
    if fenced:
        return fenced.group(1)
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text


class OllamaJSONClient:
    """Calls local or host Ollama /api/chat for structured JSON and conversational chat."""

    provider_name = "ollama"
    mode = "local"

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = (base_url or os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")).rstrip("/")
        self.model = model or os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
        self.timeout = timeout or float(os.getenv("OLLAMA_TIMEOUT", "120"))
        self._transport = transport

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
    ) -> T:
        schema_json = json.dumps(response_model.model_json_schema(), ensure_ascii=False)
        full_system = (
            f"{system_prompt}\n\n"
            "Return ONLY a valid JSON object matching this JSON Schema (no markdown, no extra commentary):\n"
            f"{schema_json}"
        )

        payload: dict[str, Any] = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "messages": [
                {"role": "system", "content": full_system},
                {"role": "user", "content": user_prompt},
            ],
            "options": {"temperature": 0.4},
        }

        with httpx.Client(timeout=self.timeout, transport=self._transport) as client:
            resp = client.post(f"{self.base_url}/api/chat", json=payload)
            resp.raise_for_status()
            data = resp.json()

        raw_content = data.get("message", {}).get("content", "")
        cleaned = _extract_json_block(raw_content)
        return response_model.model_validate_json(cleaned)

    def generate_chat(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
    ) -> str:
        payload: dict[str, Any] = {
            "model": self.model,
            "stream": False,
            "messages": [{"role": "system", "content": system_prompt}, *messages],
            "options": {"temperature": 0.65},
        }
        with httpx.Client(timeout=self.timeout, transport=self._transport) as client:
            resp = client.post(f"{self.base_url}/api/chat", json=payload)
            resp.raise_for_status()
            data = resp.json()
        return str(data.get("message", {}).get("content", "")).strip()


class OpenAICompatibleClient:
    """Calls any OpenAI-compatible Cloud API (Groq, OpenRouter, DeepSeek, Gemini, OpenAI) via httpx."""

    provider_name = "cloud"
    mode = "cloud"

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.api_key = (api_key if api_key is not None else os.getenv("CLOUD_LLM_API_KEY", "")).strip()
        self.base_url = (
            base_url or os.getenv("CLOUD_LLM_BASE_URL", "https://api.groq.com/openai/v1")
        ).rstrip("/")
        self.model = model or os.getenv("CLOUD_LLM_MODEL", "llama-3.3-70b-versatile")
        self.timeout = timeout or float(os.getenv("CLOUD_LLM_TIMEOUT", "60"))
        self._transport = transport

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise RuntimeError("CLOUD_LLM_API_KEY is not set in .env")
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
    ) -> T:
        schema_json = json.dumps(response_model.model_json_schema(), ensure_ascii=False)
        full_system = (
            f"{system_prompt}\n\n"
            "Return ONLY a valid JSON object matching this JSON Schema (no markdown, no extra commentary):\n"
            f"{schema_json}"
        )

        payload: dict[str, Any] = {
            "model": self.model,
            "temperature": 0.4,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": full_system},
                {"role": "user", "content": user_prompt},
            ],
        }

        with httpx.Client(timeout=self.timeout, transport=self._transport) as client:
            resp = client.post(f"{self.base_url}/chat/completions", headers=self._headers(), json=payload)
            resp.raise_for_status()
            data = resp.json()

        choices = data.get("choices") or []
        raw_content = choices[0].get("message", {}).get("content", "") if choices else ""
        cleaned = _extract_json_block(raw_content)
        return response_model.model_validate_json(cleaned)

    def generate_chat(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
    ) -> str:
        payload: dict[str, Any] = {
            "model": self.model,
            "temperature": 0.65,
            "messages": [{"role": "system", "content": system_prompt}, *messages],
        }
        with httpx.Client(timeout=self.timeout, transport=self._transport) as client:
            resp = client.post(f"{self.base_url}/chat/completions", headers=self._headers(), json=payload)
            resp.raise_for_status()
            data = resp.json()
        choices = data.get("choices") or []
        raw_content = choices[0].get("message", {}).get("content", "") if choices else ""
        return str(raw_content).strip()


def build_llm_client() -> LLMClient:
    """Build active LLM client based on LLM_PROVIDER ('auto', 'cloud', or 'ollama')."""
    provider = os.getenv("LLM_PROVIDER", "auto").strip().lower()
    has_cloud_key = bool(os.getenv("CLOUD_LLM_API_KEY", "").strip())

    if provider == "cloud" or (provider == "auto" and has_cloud_key):
        return OpenAICompatibleClient()
    return OllamaJSONClient()


def get_llm_status(client: LLMClient | None = None) -> dict[str, str]:
    """Return safe public metadata about the active LLM backend (never exposes API keys)."""
    active = client or build_llm_client()
    return {
        "provider": getattr(active, "provider_name", type(active).__name__),
        "mode": getattr(active, "mode", "local"),
        "model": getattr(active, "model", "custom"),
        "base_url": getattr(active, "base_url", "in-memory"),
    }
