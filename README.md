# Cartoon Studio

[[https://github.com/ctbtwyk9wt-jpg/cartoon-studio/actions/workflows/ci.yml/badge.svg]](https://github.com/ctbtwyk9wt-jpg/cartoon-studio/actions/workflows/ci.yml)

> Local-first AI cartoon production workbench powered by **FastAPI**, **SQLite**, **Ollama (`qwen2.5:7b`)**, **faster-whisper**, and **FFmpeg** — with one-click Windows `.exe` packaging.

[English](#english) · [Русский](#русский)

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
├── app/
│   ├── main.py                  # FastAPI REST API & local web server
│   ├── config.py                # PyInstaller-safe paths & FFmpeg/Ollama discovery
│   ├── db.py                    # SQLite persistence + automatic migrations
│   ├── services/
│   │   ├── ollama_writer.py     # Structured JSON script generation via Ollama API
│   │   ├── subtitles.py         # ASS subtitle generator (faster-whisper + fallback)
│   │   └── renderer.py          # FFmpeg filter_complex pipeline
│   └── static/
│       └── index.html           # 3-tab single-page studio UI
├── tests/
│   └── test_studio.py           # End-to-end DB + FFmpeg rendering tests
├── cartoon_studio.spec          # PyInstaller configuration
├── build_windows.bat            # One-click Windows .exe builder
├── run_dev.bat                  # Local dev launcher (venv + pip + server)
└── requirements.txt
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

<a id="русский"></a>
## Русский

### О проекте

**Cartoon Studio** — локальная веб-студия для производства ИИ-мультфильмов по принципу **90% автоматизации + 10% ручного контроля**. Приложение объединяет базу персонажей, генератор сценариев и промптов на локальной LLM и полноценный FFmpeg-движок автосборки видео (Shorts 9:16, YouTube 16:9, 1:1) с возможностью упаковки в отдельный `CartoonStudio.exe` для Windows.

### Основные возможности

- **Библиотека героев (SQLite):** сохранение описаний внешности, стиля и заметок по голосу с автоматической миграцией схемы БД.
- **Сценарист на Ollama (`qwen2.5:7b`):** по идее серии и выбранным персонажам формирует строгий JSON с промптами кадра, промптами анимации и репликами (с копированием в 1 клик).
- **Автомонтаж на FFmpeg:**
  - Обрезка начала и конца каждого клипа (`trim`) и синхронизация длительности с озвучкой.
  - Плавные переходы между сценами (`xfade` + `acrossfade`).
  - Автосубтитры в формате ASS (`faster-whisper` с резервным режимом по тексту реплик).
  - Фоновая музыка с автоприглушением во время речи (`ducking` / `sidechaincompress`) и отдельная дорожка звуковых эффектов (`SFX`) на каждую сцену.
  - Логотип канала (PNG, угол и прозрачность), интро/аутро и цветокоррекция (4 встроенных пресета или загрузка `.cube` LUT).
- **Сборка в `.exe`:** готовый конфиг PyInstaller (`cartoon_studio.spec`) и скрипт `build_windows.bat`.

### Быстрый запуск и тесты

1. Установите Python 3.11+, FFmpeg (или положите `ffmpeg.exe` и `ffprobe.exe` в `bin/`) и Ollama (`ollama pull qwen2.5:7b`).
2. Для запуска в режиме разработки на Windows дважды кликните **`run_dev.bat`** (или выполните `pip install -r requirements.txt && python -m app.main`).
3. Для запуска автотестов:
   ```bash
   python -m unittest discover -s tests -v
   ```
4. Для сборки отдельного **`dist\CartoonStudio.exe`** дважды кликните **`build_windows.bat`**.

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
