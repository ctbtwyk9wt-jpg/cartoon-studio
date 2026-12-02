# Cartoon Studio

[![CI](https://github.com/ctbtwyk9wt-jpg/cartoon-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/ctbtwyk9wt-jpg/cartoon-studio/actions/workflows/ci.yml)

> Local-first & Docker-ready AI cartoon production workbench powered by **FastAPI**, **PostgreSQL 16 / SQLite**, **SQLAlchemy 2.0 + Alembic**, **Ollama (`qwen2.5:7b`) / Cloud LLM**, **faster-whisper**, and **FFmpeg** — with one-click Windows `.exe` packaging.

[English](#english) · [Русский](#русский)

---

<a id="english"></a>
## English

### Overview

**Cartoon Studio** is a modular web application designed for a **90% AI / 10% human-in-the-loop** animation workflow. Instead of manually renaming files, writing repetitive prompts, and assembling clips from scratch, creators manage a persistent character library, collaborate in a multi-agent workspace (`/agents`) to generate structured shot lists with a local or cloud LLM, and render publication-ready MP4 episodes (`9:16` Shorts/Reels, `16:9` YouTube, or `1:1`) with automated post-production.

> Built-in auto-animatic slideshow (`animatic` / Ken Burns) and `edge-tts` voiceover generation were intentionally removed to keep the codebase lean, CI green, and focused on assembling high-quality external clips and voiceovers (Syntx AI, Kling, Veo, Runway, ElevenLabs, etc.).

### Key Features

* **Multi-Agent Workspace (`/agents`) & Hybrid LLM:** Direct and group agent chats, character & style consistency, and structured JSON storyboards containing keyframe prompts (EN), motion prompts (EN), and spoken dialogue (RU/EN) powered by local **Ollama (`qwen2.5:7b`)** or cloud APIs (e.g., Groq).
* **Character & Style Library (PostgreSQL 16 / SQLite):** Store reusable character visual descriptions, style tags, and voice notes backed by **SQLAlchemy 2.0** and **Alembic** migrations.
* **Automated FFmpeg Editing Engine (`/`):**
  * Per-scene start/end trimming (`trim_start`, `trim_end`) and automatic voiceover duration sync (`tpad` freeze-frame or cut).
  * Smooth video & audio transitions (`xfade` + `acrossfade`: fade, dissolve, wipe, slide).
  * Automatic ASS subtitle burn-in via `faster-whisper` (with zero-dependency fallback to scene dialogue timings).
  * Background music mixing with **sidechain audio ducking** (`sidechaincompress`) so music automatically dips under speech.
  * Per-scene SFX track mixing, channel PNG watermark/logo overlay, intro/outro concatenation, and built-in color grading presets or custom `.cube` 3D LUTs.
* **Clean REST API & CI:** Interactive Swagger docs (`/docs`), `/api/health` endpoint, and GitHub Actions CI (`ruff`, Alembic, `pytest` on PostgreSQL 16, Docker build check).
* **Desktop Packaging:** Ships with PyInstaller spec (`cartoon_studio.spec`) and `build_windows.bat` to compile a standalone SQLite-backed `CartoonStudio.exe`.

### Architecture

~~~text
cartoon_studio/
├── app/
│   ├── main.py                # FastAPI REST API, studio routes & health check
│   ├── routes_agents.py       # Multi-agent workspace & chat API
│   ├── config.py              # PyInstaller-safe paths & FFmpeg/LLM discovery
│   ├── db.py                  # SQLAlchemy 2.0 (PostgreSQL 16 / SQLite)
│   ├── services/
│   │   ├── ollama_writer.py   # Structured JSON script generation (Ollama / Cloud LLM)
│   │   ├── subtitles.py       # ASS subtitle generator (faster-whisper + fallback)
│   │   └── renderer.py        # FFmpeg filter_complex pipeline
│   └── static/
│       ├── index.html         # Studio editing UI
│       └── agents.html        # Multi-agent UX
├── alembic/                   # Database migrations
├── tests/                     # pytest test suite
├── docker-compose.yml         # API + PostgreSQL 16 stack
├── Dockerfile                 # Production container build
├── cartoon_studio.spec        # PyInstaller spec for Windows .exe
└── build_windows.bat          # One-click Windows build script
~~~

### Quick Start

**Docker Compose (recommended):**
~~~bash
docker compose up -d --build
~~~

Open in browser:
* Studio UI: `http://localhost:8000`
* Multi-Agent UX: `http://localhost:8000/agents`
* Swagger API Docs: `http://localhost:8000/docs`
* Health Check: `http://localhost:8000/api/health`

**Local Python (SQLite / dev):**
~~~powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
~~~

**Windows Standalone `.exe`:**
~~~powershell
.\build_windows.bat
~~~

---

<a id="русский"></a>
## Русский

### О проекте

**Cartoon Studio** — модульное веб-приложение для полуавтоматического производства ИИ-мультфильмов по схеме **90% ИИ / 10% ручной контроль**. Вместо ручного переименования файлов, однотипных промптов и долгой сборки роликов с нуля студия даёт единую библиотеку персонажей, мультиагентное пространство (`/agents`) для подготовки сценариев и промптов через локальную или облачную LLM и автоматический конвейер монтажа на базе FFmpeg для рендера готовых MP4 (`9:16` Shorts/Reels, `16:9` YouTube, `1:1`).

> Встроенная автогенерация слайдшоу (`animatic` / Ken Burns) и авто-озвучка (`edge-tts`) удалены из проекта ради лёгкой кодовой базы, стабильного CI и фокуса на сборке качественных клипов и озвучки из внешних сервисов (Syntx AI, Kling, Veo, Runway, ElevenLabs и др.).

### Основные возможности

* **Мультиагентный UX (`/agents`) и гибридная LLM:** личные и групповые чаты агентов, сохранение стиля персонажей и генерация структурированных JSON-раскадровок с промптами ключевых кадров (EN), промптами движения (EN) и репликами (RU/EN) через локальную **Ollama (`qwen2.5:7b`)** или облачные API (включая Groq).
* **Библиотека персонажей и стилей (PostgreSQL 16 / SQLite):** хранение описаний внешности, стилевых тегов и заметок по озвучке на базе **SQLAlchemy 2.0** и миграций **Alembic**.
* **Автоматический монтаж на FFmpeg (`/`):**
  * Обрезка каждой сцены (`trim_start`, `trim_end`) и автосинхронизация с длительностью озвучки (`tpad` freeze-frame или обрезка).
  * Плавные видео- и аудиопереходы (`xfade` + `acrossfade`: fade, dissolve, wipe, slide).
  * Автоматическое вшивание ASS-субтитров через `faster-whisper` (с резервным режимом по таймингам реплик).
  * Сведение фоновой музыки с **sidechain audio ducking** (`sidechaincompress`) — музыка сама приглушается во время речи.
  * Наложение SFX по сценам, логотипа/водяного знака PNG, склейка интро/аутро, встроенные пресеты цветокоррекции и кастомные `.cube` 3D LUT.
* **Чистый REST API и CI:** интерактивный Swagger (`/docs`), `/api/health` и автопроверки GitHub Actions (`ruff`, Alembic, `pytest` на PostgreSQL 16, сборка Docker).
* **Сборка под Windows:** в репозитории есть `cartoon_studio.spec` и `build_windows.bat` для сборки автономного `CartoonStudio.exe` на SQLite.

### Быстрый старт

**Через Docker Compose (рекомендуется):**
~~~bash
docker compose up -d --build
~~~

Адреса после запуска:
* Студия монтажа: `http://localhost:8000`
* Мультиагентный UX: `http://localhost:8000/agents`
* Документация API (Swagger): `http://localhost:8000/docs`
* Проверка состояния: `http://localhost:8000/api/health`

Управление контейнерами:
~~~bash
docker compose logs -f api   # просмотр логов
docker compose down          # остановка (данные БД сохраняются)
~~~

**Локальный запуск (Python):**
~~~powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
~~~

**Сборка автономного `.exe` (Windows):**
~~~powershell
.\build_windows.bat
~~~

## License / Лицензия

MIT