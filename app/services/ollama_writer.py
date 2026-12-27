"""Hybrid script & prompt generator supporting Cloud OpenAI-compatible APIs (Groq/OpenRouter/DeepSeek) and local Ollama."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any

import httpx

from app.config import OLLAMA_MODEL, OLLAMA_URL, get_settings
from app.services.agents.llm_client import _extract_json_block


def _cloud_config() -> tuple[bool, str, str, str]:
    provider = os.getenv("LLM_PROVIDER", "auto").strip().lower()
    api_key = os.getenv("CLOUD_LLM_API_KEY", "").strip()
    base_url = os.getenv("CLOUD_LLM_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
    model = os.getenv("CLOUD_LLM_MODEL", "openai/gpt-oss-120b").strip()
    use_cloud = provider == "cloud" or (provider == "auto" and bool(api_key))
    return use_cloud, base_url, api_key, model


def check_ollama_status(
    ollama_url: str = OLLAMA_URL,
    model_name: str = OLLAMA_MODEL,
) -> dict[str, Any]:
    """Check active LLM availability (Cloud API if configured, otherwise local Ollama)."""
    use_cloud, _base_url, api_key, cloud_model = _cloud_config()
    if use_cloud and api_key:
        return {
            "running": True,
            "model_ready": True,
            "model": f"Cloud ({cloud_model})",
            "installed_models": [cloud_model],
        }

    effective_url = os.getenv("OLLAMA_BASE_URL", ollama_url).rstrip("/")
    effective_model = os.getenv("OLLAMA_MODEL", model_name)
    try:
        req = urllib.request.Request(f"{effective_url}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        models = [m.get("name", "") for m in data.get("models", [])]
        has_model = any(
            m == effective_model or m.startswith(f"{effective_model}:") or effective_model.split(":")[0] in m
            for m in models
        )
        return {
            "running": True,
            "model_ready": has_model,
            "model": effective_model,
            "installed_models": models,
        }
    except Exception:  # noqa: BLE001
        return {
            "running": False,
            "model_ready": False,
            "model": effective_model,
            "installed_models": [],
        }


SYSTEM_PROMPT = """You are a senior cartoon director and AI prompt engineer.
Create a concise, engaging animated short script broken into sequential 4-6 second scenes.

You MUST return strictly valid JSON with this exact structure:
{
  "title": "Short catchy episode title in Russian",
  "scenes": [
    {
      "character_name": "Name of main character in this shot (or 'Сцена')",
      "image_prompt": "Detailed English prompt for Midjourney / Flux keyframe: include the character's exact visual description, pose, facial expression, setting, lighting, camera angle, and animation style",
      "motion_prompt": "Concise English prompt for Kling / Veo Image-to-Video describing camera movement and character motion",
      "dialogue": "Short spoken line in Russian for voiceover (1-2 punchy sentences, max 18 words, or empty string if silent action)"
    }
  ]
}

Rules:
- Keep character appearance consistent across every image_prompt using the provided character descriptions verbatim.
- Write image_prompt and motion_prompt in English.
- Write title and dialogue in natural, lively Russian.
- Return ONLY JSON, with no markdown fences or extra commentary."""


def generate_script(
    idea: str,
    characters: list[dict[str, Any]],
    num_scenes: int = 6,
    fmt: str = "shorts",
    ollama_url: str = OLLAMA_URL,
    model_name: str = OLLAMA_MODEL,
) -> dict[str, Any]:
    """Generate a structured script via Cloud LLM API (if configured) or local Ollama."""
    char_lines = []
    for ch in characters:
        line = f"- {ch['name']}: {ch['visual_prompt']}"
        if ch.get("style_tag"):
            line += f" | Style: {ch['style_tag']}"
        char_lines.append(line)

    chars_block = "\n".join(char_lines) if char_lines else "No preset characters; invent 1 consistent cartoon hero."
    aspect_hint = "vertical 9:16 composition" if fmt == "shorts" else "widescreen 16:9 composition"

    user_msg = (
        f"Episode idea: {idea}\n"
        f"Number of scenes: {num_scenes}\n"
        f"Framing: {aspect_hint}\n"
        f"Characters:\n{chars_block}\n\n"
        f"Generate exactly {num_scenes} scenes as JSON."
    )

    use_cloud, cloud_base_url, cloud_api_key, cloud_model = _cloud_config()

    if use_cloud:
        if not cloud_api_key:
            raise RuntimeError("CLOUD_LLM_API_KEY не задан в .env.")
        payload = {
            "model": cloud_model,
            "temperature": 0.7,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
        }
        try:
            timeout = get_settings().cloud_llm_timeout
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(
                    f"{cloud_base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {cloud_api_key}", "Content-Type": "application/json"},
                    json=payload,
                )
                resp.raise_for_status()
                raw = resp.json()
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"Ошибка Cloud LLM ({cloud_model}): {exc}") from exc

        choices = raw.get("choices") or []
        content = (choices[0].get("message", {}).get("content", "") if choices else "").strip()
    else:
        effective_url = os.getenv("OLLAMA_BASE_URL", ollama_url).rstrip("/")
        effective_model = os.getenv("OLLAMA_MODEL", model_name)
        payload = {
            "model": effective_model,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.7},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_msg},
            ],
        }
        req = urllib.request.Request(
            f"{effective_url}/api/chat",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            timeout = get_settings().ollama_timeout
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise RuntimeError(
                f"Не удалось подключиться к Ollama ({effective_url}). "
                f"Убедитесь, что Ollama запущена и модель скачана: ollama run {effective_model}"
            ) from exc
        content = raw.get("message", {}).get("content", "").strip()

    if not content:
        raise RuntimeError("Модель вернула пустой ответ.")

    cleaned = _extract_json_block(content)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Модель вернула некорректный JSON: {content[:300]}") from exc

    scenes = parsed.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise RuntimeError("В ответе модели нет списка сцен ('scenes').")

    return {
        "title": str(parsed.get("title") or idea[:60]).strip(),
        "scenes": scenes,
    }
