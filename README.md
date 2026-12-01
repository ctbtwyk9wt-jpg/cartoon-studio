# Cartoon Studio

[![CI](https://github.com/ctbtwyk9wt-jpg/cartoon-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/ctbtwyk9wt-jpg/cartoon-studio/actions/workflows/ci.yml)

> Local-first AI cartoon production workbench powered by **FastAPI**, **SQLite**, **Ollama (`qwen2.5:7b`)**, **faster-whisper**, and **FFmpeg** â€” with one-click Windows `.exe` packaging.

[English](#english) Â· [Ð ÑƒÑÑÐºÐ¸Ð¹](#Ñ€ÑƒÑÑÐºÐ¸Ð¹)

---

<a id="english"></a>
## English

### Overview

**Cartoon Studio** is a modular local web application designed for a **90% AI / 10% human-in-the-loop** animation workflow. Instead of manually renaming files, writing repetitive prompts, and assembling clips from scratch, creators manage a persistent character library, generate structured shot lists with a local LLM, and render publication-ready MP4 episodes (9:16 Shorts/Reels, 16:9 YouTube, or 1:1) with automated post-production.

### Key Features

- **Character & Style Library (SQLite):** Store reusable character visual descriptions, style tags, and voice notes with automatic schema migrations.
- **Local Script & Prompt Generator (Ollama `qwen2.5:7b`):** Generates strict JSON storyboards containing keyframe prompts (EN), motion prompts (EN), and spoken dialogue (RU/EN) ready for one-click copy into AI generation tools.
- **Automated FFmpeg Editing Engine:**
  - Per-scene start/end trimming (`trim_start`, `trim_end`) and automatic voiceover duration sync (`tpad` freeze-frame or cut).
  - Smooth video & audio transitions (`xfade` + `acrossfade`: fade, dissolve, wipe, slide).
  - Automatic ASS subtitle burn-in via `faster-whisper` (with zero-dependency fallback to scene dialogue timings).
  - Background music mixing with **sidechain audio ducking** (`sidechaincompress`) so music automatically dips under speech.
  - Per-scene SFX track mixing, channel PNG watermark/logo overlay, intro/outro concatenation, and built-in color grading presets or custom `.cube` 3D LUTs.
- **Desktop Packaging:** Ships with PyInstaller spec (`cartoon_studio.spec`) and `build_windows.bat` to compile a standalone `CartoonStudio.exe`.

### Architecture

```text
cartoon_studio/
â”œâ”€â”€ app/
â”‚   â”œâ”€â”€ main.py                  # FastAPI REST API & local web server
â”‚   â”œâ”€â”€ config.py                # PyInstaller-safe paths & FFmpeg/Ollama discovery
â”‚   â”œâ”€â”€ db.py                    # SQLite persistence + automatic migrations
â”‚   â”œâ”€â”€ services/
â”‚   â”‚   â”œâ”€â”€ ollama_writer.py     # Structured JSON script generation via Ollama API
â”‚   â”‚   â”œâ”€â”€ subtitles.py         # ASS subtitle generator (faster-whisper + fallback)
â”‚   â”‚   â””â”€â”€ renderer.py          # FFmpeg filter_complex pipeline
â”‚   â””â”€â”€ static/
â”‚       â””â”€â”€ index.html           # 3-tab single-page studio UI
â”œâ”€â”€ tests/
â”‚   â””â”€â”€ test_studio.py           # End-to-end DB + FFmpeg rendering tests
â”œâ”€â”€ cartoon_studio.spec          # PyInstaller configuration
â”œâ”€â”€ build_windows.bat            # One-click Windows .exe builder
â”œâ”€â”€ run_dev.bat                  # Local dev launcher (venv + pip + server)
â””â”€â”€ requirements.txt
```

### Tech Stack

- **Backend:** Python 3.11+, FastAPI, Uvicorn, Pydantic, SQLite
- **AI / ML:** Ollama (`qwen2.5:7b`, JSON mode), `faster-whisper`
- **Media Processing:** FFmpeg / FFprobe (`filter_complex`, `xfade`, `sidechaincompress`, `lut3d`, `ass`)
- **Packaging & Testing:** PyInstaller, `unittest`

### Quick Start

1. **Prerequisites:**
   - Python 3.11+
   - FFmpeg & FFprobe in `PATH` (or placed inside `bin/`)
   - [Ollama](https://ollama.com/) with `qwen2.5:7b` pulled:
     ```bash
     ollama pull qwen2.5:7b
     ```
2. **Run locally:**
   ```bash
   python -m venv .venv
   # Windows: .venv\Scripts\activate | Linux/macOS: source .venv/bin/activate
   pip install -r requirements.txt
   python -m app.main
   ```
   On Windows, you can simply double-click `run_dev.bat`.
3. **Run automated tests:**
   ```bash
   python -m unittest discover -s tests -v
   ```
4. **Build standalone Windows `.exe`:**
   Double-click `build_windows.bat` on Windows. The executable will be created at `dist/CartoonStudio.exe`.

---

<a id="Ñ€ÑƒÑÑÐºÐ¸Ð¹"></a>
## Ð ÑƒÑÑÐºÐ¸Ð¹

### Ðž Ð¿Ñ€Ð¾ÐµÐºÑ‚Ðµ

**Cartoon Studio** â€” Ð»Ð¾ÐºÐ°Ð»ÑŒÐ½Ð°Ñ Ð²ÐµÐ±-ÑÑ‚ÑƒÐ´Ð¸Ñ Ð´Ð»Ñ Ð¿Ñ€Ð¾Ð¸Ð·Ð²Ð¾Ð´ÑÑ‚Ð²Ð° Ð˜Ð˜-Ð¼ÑƒÐ»ÑŒÑ‚Ñ„Ð¸Ð»ÑŒÐ¼Ð¾Ð² Ð¿Ð¾ Ð¿Ñ€Ð¸Ð½Ñ†Ð¸Ð¿Ñƒ **90% Ð°Ð²Ñ‚Ð¾Ð¼Ð°Ñ‚Ð¸Ð·Ð°Ñ†Ð¸Ð¸ + 10% Ñ€ÑƒÑ‡Ð½Ð¾Ð³Ð¾ ÐºÐ¾Ð½Ñ‚Ñ€Ð¾Ð»Ñ**. ÐŸÑ€Ð¸Ð»Ð¾Ð¶ÐµÐ½Ð¸Ðµ Ð¾Ð±ÑŠÐµÐ´Ð¸Ð½ÑÐµÑ‚ Ð±Ð°Ð·Ñƒ Ð¿ÐµÑ€ÑÐ¾Ð½Ð°Ð¶ÐµÐ¹, Ð³ÐµÐ½ÐµÑ€Ð°Ñ‚Ð¾Ñ€ ÑÑ†ÐµÐ½Ð°Ñ€Ð¸ÐµÐ² Ð¸ Ð¿Ñ€Ð¾Ð¼Ð¿Ñ‚Ð¾Ð² Ð½Ð° Ð»Ð¾ÐºÐ°Ð»ÑŒÐ½Ð¾Ð¹ LLM Ð¸ Ð¿Ð¾Ð»Ð½Ð¾Ñ†ÐµÐ½Ð½Ñ‹Ð¹ FFmpeg-Ð´Ð²Ð¸Ð¶Ð¾Ðº Ð°Ð²Ñ‚Ð¾ÑÐ±Ð¾Ñ€ÐºÐ¸ Ð²Ð¸Ð´ÐµÐ¾ (Shorts 9:16, YouTube 16:9, 1:1) Ñ Ð²Ð¾Ð·Ð¼Ð¾Ð¶Ð½Ð¾ÑÑ‚ÑŒÑŽ ÑƒÐ¿Ð°ÐºÐ¾Ð²ÐºÐ¸ Ð² Ð¾Ñ‚Ð´ÐµÐ»ÑŒÐ½Ñ‹Ð¹ `CartoonStudio.exe` Ð´Ð»Ñ Windows.

### ÐžÑÐ½Ð¾Ð²Ð½Ñ‹Ðµ Ð²Ð¾Ð·Ð¼Ð¾Ð¶Ð½Ð¾ÑÑ‚Ð¸

- **Ð‘Ð¸Ð±Ð»Ð¸Ð¾Ñ‚ÐµÐºÐ° Ð³ÐµÑ€Ð¾ÐµÐ² (SQLite):** ÑÐ¾Ñ…Ñ€Ð°Ð½ÐµÐ½Ð¸Ðµ Ð¾Ð¿Ð¸ÑÐ°Ð½Ð¸Ð¹ Ð²Ð½ÐµÑˆÐ½Ð¾ÑÑ‚Ð¸, ÑÑ‚Ð¸Ð»Ñ Ð¸ Ð·Ð°Ð¼ÐµÑ‚Ð¾Ðº Ð¿Ð¾ Ð³Ð¾Ð»Ð¾ÑÑƒ Ñ Ð°Ð²Ñ‚Ð¾Ð¼Ð°Ñ‚Ð¸Ñ‡ÐµÑÐºÐ¾Ð¹ Ð¼Ð¸Ð³Ñ€Ð°Ñ†Ð¸ÐµÐ¹ ÑÑ…ÐµÐ¼Ñ‹ Ð‘Ð”.
- **Ð¡Ñ†ÐµÐ½Ð°Ñ€Ð¸ÑÑ‚ Ð½Ð° Ollama (`qwen2.5:7b`):** Ð¿Ð¾ Ð¸Ð´ÐµÐµ ÑÐµÑ€Ð¸Ð¸ Ð¸ Ð²Ñ‹Ð±Ñ€Ð°Ð½Ð½Ñ‹Ð¼ Ð¿ÐµÑ€ÑÐ¾Ð½Ð°Ð¶Ð°Ð¼ Ñ„Ð¾Ñ€Ð¼Ð¸Ñ€ÑƒÐµÑ‚ ÑÑ‚Ñ€Ð¾Ð³Ð¸Ð¹ JSON Ñ Ð¿Ñ€Ð¾Ð¼Ð¿Ñ‚Ð°Ð¼Ð¸ ÐºÐ°Ð´Ñ€Ð°, Ð¿Ñ€Ð¾Ð¼Ð¿Ñ‚Ð°Ð¼Ð¸ Ð°Ð½Ð¸Ð¼Ð°Ñ†Ð¸Ð¸ Ð¸ Ñ€ÐµÐ¿Ð»Ð¸ÐºÐ°Ð¼Ð¸ (Ñ ÐºÐ¾Ð¿Ð¸Ñ€Ð¾Ð²Ð°Ð½Ð¸ÐµÐ¼ Ð² 1 ÐºÐ»Ð¸Ðº).
- **ÐÐ²Ñ‚Ð¾Ð¼Ð¾Ð½Ñ‚Ð°Ð¶ Ð½Ð° FFmpeg:**
  - ÐžÐ±Ñ€ÐµÐ·ÐºÐ° Ð½Ð°Ñ‡Ð°Ð»Ð° Ð¸ ÐºÐ¾Ð½Ñ†Ð° ÐºÐ°Ð¶Ð´Ð¾Ð³Ð¾ ÐºÐ»Ð¸Ð¿Ð° (`trim`) Ð¸ ÑÐ¸Ð½Ñ…Ñ€Ð¾Ð½Ð¸Ð·Ð°Ñ†Ð¸Ñ Ð´Ð»Ð¸Ñ‚ÐµÐ»ÑŒÐ½Ð¾ÑÑ‚Ð¸ Ñ Ð¾Ð·Ð²ÑƒÑ‡ÐºÐ¾Ð¹.
  - ÐŸÐ»Ð°Ð²Ð½Ñ‹Ðµ Ð¿ÐµÑ€ÐµÑ…Ð¾Ð´Ñ‹ Ð¼ÐµÐ¶Ð´Ñƒ ÑÑ†ÐµÐ½Ð°Ð¼Ð¸ (`xfade` + `acrossfade`).
  - ÐÐ²Ñ‚Ð¾ÑÑƒÐ±Ñ‚Ð¸Ñ‚Ñ€Ñ‹ Ð² Ñ„Ð¾Ñ€Ð¼Ð°Ñ‚Ðµ ASS (`faster-whisper` Ñ Ñ€ÐµÐ·ÐµÑ€Ð²Ð½Ñ‹Ð¼ Ñ€ÐµÐ¶Ð¸Ð¼Ð¾Ð¼ Ð¿Ð¾ Ñ‚ÐµÐºÑÑ‚Ñƒ Ñ€ÐµÐ¿Ð»Ð¸Ðº).
  - Ð¤Ð¾Ð½Ð¾Ð²Ð°Ñ Ð¼ÑƒÐ·Ñ‹ÐºÐ° Ñ Ð°Ð²Ñ‚Ð¾Ð¿Ñ€Ð¸Ð³Ð»ÑƒÑˆÐµÐ½Ð¸ÐµÐ¼ Ð²Ð¾ Ð²Ñ€ÐµÐ¼Ñ Ñ€ÐµÑ‡Ð¸ (`ducking` / `sidechaincompress`) Ð¸ Ð¾Ñ‚Ð´ÐµÐ»ÑŒÐ½Ð°Ñ Ð´Ð¾Ñ€Ð¾Ð¶ÐºÐ° Ð·Ð²ÑƒÐºÐ¾Ð²Ñ‹Ñ… ÑÑ„Ñ„ÐµÐºÑ‚Ð¾Ð² (`SFX`) Ð½Ð° ÐºÐ°Ð¶Ð´ÑƒÑŽ ÑÑ†ÐµÐ½Ñƒ.
  - Ð›Ð¾Ð³Ð¾Ñ‚Ð¸Ð¿ ÐºÐ°Ð½Ð°Ð»Ð° (PNG, ÑƒÐ³Ð¾Ð» Ð¸ Ð¿Ñ€Ð¾Ð·Ñ€Ð°Ñ‡Ð½Ð¾ÑÑ‚ÑŒ), Ð¸Ð½Ñ‚Ñ€Ð¾/Ð°ÑƒÑ‚Ñ€Ð¾ Ð¸ Ñ†Ð²ÐµÑ‚Ð¾ÐºÐ¾Ñ€Ñ€ÐµÐºÑ†Ð¸Ñ (4 Ð²ÑÑ‚Ñ€Ð¾ÐµÐ½Ð½Ñ‹Ñ… Ð¿Ñ€ÐµÑÐµÑ‚Ð° Ð¸Ð»Ð¸ Ð·Ð°Ð³Ñ€ÑƒÐ·ÐºÐ° `.cube` LUT).
- **Ð¡Ð±Ð¾Ñ€ÐºÐ° Ð² `.exe`:** Ð³Ð¾Ñ‚Ð¾Ð²Ñ‹Ð¹ ÐºÐ¾Ð½Ñ„Ð¸Ð³ PyInstaller (`cartoon_studio.spec`) Ð¸ ÑÐºÑ€Ð¸Ð¿Ñ‚ `build_windows.bat`.

### Ð‘Ñ‹ÑÑ‚Ñ€Ñ‹Ð¹ Ð·Ð°Ð¿ÑƒÑÐº Ð¸ Ñ‚ÐµÑÑ‚Ñ‹

1. Ð£ÑÑ‚Ð°Ð½Ð¾Ð²Ð¸Ñ‚Ðµ Python 3.11+, FFmpeg (Ð¸Ð»Ð¸ Ð¿Ð¾Ð»Ð¾Ð¶Ð¸Ñ‚Ðµ `ffmpeg.exe` Ð¸ `ffprobe.exe` Ð² `bin/`) Ð¸ Ollama (`ollama pull qwen2.5:7b`).
2. Ð”Ð»Ñ Ð·Ð°Ð¿ÑƒÑÐºÐ° Ð² Ñ€ÐµÐ¶Ð¸Ð¼Ðµ Ñ€Ð°Ð·Ñ€Ð°Ð±Ð¾Ñ‚ÐºÐ¸ Ð½Ð° Windows Ð´Ð²Ð°Ð¶Ð´Ñ‹ ÐºÐ»Ð¸ÐºÐ½Ð¸Ñ‚Ðµ **`run_dev.bat`** (Ð¸Ð»Ð¸ Ð²Ñ‹Ð¿Ð¾Ð»Ð½Ð¸Ñ‚Ðµ `pip install -r requirements.txt && python -m app.main`).
3. Ð”Ð»Ñ Ð·Ð°Ð¿ÑƒÑÐºÐ° Ð°Ð²Ñ‚Ð¾Ñ‚ÐµÑÑ‚Ð¾Ð²:
   ```bash
   python -m unittest discover -s tests -v
   ```
4. Ð”Ð»Ñ ÑÐ±Ð¾Ñ€ÐºÐ¸ Ð¾Ñ‚Ð´ÐµÐ»ÑŒÐ½Ð¾Ð³Ð¾ **`dist\CartoonStudio.exe`** Ð´Ð²Ð°Ð¶Ð´Ñ‹ ÐºÐ»Ð¸ÐºÐ½Ð¸Ñ‚Ðµ **`build_windows.bat`**.

## License

Distributed under the MIT License. See `LICENSE` for details.

## Quick Start with Docker

```bash
cp .env.example .env
# Set your own POSTGRES_PASSWORD in .env
docker compose up --build
```

Open the studio at `http://localhost:8000` and interactive API docs at `http://localhost:8000/docs`.

### API Preview (Swagger UI)

![Cartoon Studio Swagger UI](docs/swagger-ui.png)
