"""Генерация сценариев и промптов для Syntx AI через локальную Ollama (qwen2.5:7b)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from app.config import OLLAMA_MODEL, OLLAMA_URL


def check_ollama_status(
    ollama_url: str = OLLAMA_URL,
    model_name: str = OLLAMA_MODEL,
) -> dict[str, Any]:
    """Проверяет доступность Ollama и наличие нужной модели."""
    try:
        req = urllib.request.Request(f"{ollama_url.rstrip('/')}/api/tags", method="GET")
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        models = [m.get("name", "") for m in data.get("models", [])]
        has_model = any(
            m == model_name or m.startswith(f"{model_name}:") or model_name.split(":")[0] in m
            for m in models
        )
        return {
            "running": True,
            "model_ready": has_model,
            "model": model_name,
            "installed_models": models,
        }
    except Exception:  # noqa: BLE001
        return {
            "running": False,
            "model_ready": False,
            "model": model_name,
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
      "image_prompt": "Detailed English prompt for Midjourney / Nano Banana Pro keyframe: include the character's exact visual description, pose, facial expression, setting, lighting, camera angle, and animation style",
      "motion_prompt": "Concise English prompt for Kling / Veo Image-to-Video describing camera movement and character motion",
      "dialogue": "Short spoken line in Russian for ElevenLabs voiceover (1-2 punchy sentences, max 18 words, or empty string if silent action)"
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
    """Отправляет запрос в локальную Ollama и возвращает распарсенный сценарий."""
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

    payload = {
        "model": model_name,
        "stream": False,
        "format": "json",
        "options": {"temperature": 0.7},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ],
    }

    req = urllib.request.Request(
        f"{ollama_url.rstrip('/')}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=180) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"Не удалось подключиться к Ollama ({ollama_url}). "
            f"Убедитесь, что Ollama запущена и модель скачана: ollama run {model_name}"
        ) from exc

    content = raw.get("message", {}).get("content", "").strip()
    if not content:
        raise RuntimeError("Ollama вернула пустой ответ.")

    try:
        parsed = json.loads(content)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"Модель вернула некорректный JSON: {content[:300]}") from exc

    scenes = parsed.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise RuntimeError("В ответе модели нет списка сцен ('scenes').")

    return {
        "title": str(parsed.get("title") or idea[:60]).strip(),
        "scenes": scenes,
    }
