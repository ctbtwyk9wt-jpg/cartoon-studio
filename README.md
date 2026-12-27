# Cartoon Studio

[![CI](https://github.com/ctbtwyk9wt-jpg/cartoon-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/ctbtwyk9wt-jpg/cartoon-studio/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791)
![License](https://img.shields.io/badge/license-MIT-green)

Local-first cartoon production workbench. Creators keep a persistent character library, generate structured shot lists with a local or cloud LLM, then assemble uploaded clips into MP4 episodes with FFmpeg. The browser UI is a Flow-inspired filmmaking studio with SceneBuilder, Storyboard, and Cast & Assets views.

The API is a FastAPI service. Persistence is SQLAlchemy 2.0 with Alembic migrations against PostgreSQL 16 in Docker, or SQLite for local and Windows `.exe` use. Script and agent workflows call Ollama or an OpenAI-compatible cloud API. Subtitles use faster-whisper when it is installed, with a dialogue-timing fallback. Final assembly is an FFmpeg `filter_complex` pipeline.

## Architecture

```mermaid
flowchart LR
    UI["Flow-style Studio /agents"] --> API["FastAPI"]
    API --> DB[("PostgreSQL 16 or SQLite")]
    Alembic["Alembic"] --> DB
    API --> LLM["Ollama or Cloud LLM"]
    API --> Render["FFmpeg renderer"]
    Render --> Whisper["faster-whisper"]
    Render --> Out["MP4 episode"]
```

Request flow:

1. The browser talks to FastAPI (`/` Flow-style SceneBuilder studio, `/agents` multi-agent workspace).
2. Character, project, and scene state is stored through SQLAlchemy. Docker starts by running `alembic upgrade head`.
3. `/api/projects/{id}/generate-script` and the agent pipeline call Ollama (`OLLAMA_BASE_URL`) or a cloud OpenAI-compatible API when `CLOUD_LLM_API_KEY` is set.
4. `/api/projects/{id}/render` normalizes uploaded clips with FFmpeg, optionally transcribes audio with faster-whisper, burns ASS subtitles, mixes music/SFX, and writes `final_episode.mp4`.

## Engineering decisions

- **Validated settings.** `pydantic-settings` loads `.env` / process environment, rejects invalid `DATABASE_URL` and log levels, and honors `PROJECTS_DIR`, `STUDIO_DATA_DIR`, `OLLAMA_BASE_URL`, and `FFMPEG_BIN`.
- **Liveness vs readiness.** `GET /health` only checks the process. `GET /ready` pings the database and returns 503 when it is down. `GET /api/health` remains the Studio UI dependency badge payload.
- **Structured logs and request IDs.** Each request gets `X-Request-ID`. JSON logs include method, path, status, and duration.
- **Stable error envelope.** HTTP errors keep FastAPI's `detail` field so the existing UI still works, and add `error.code` plus `request_id`.
- **Schema changes go through Alembic.** `0001_initial_schema` creates the core tables. `0002_scene_position_unique` adds a uniqueness constraint on `(project_id, position)` so concurrent scene inserts cannot silently collide.
- **External systems stay optional at runtime and mocked in CI.** Tests stub Ollama, cloud LLM HTTP, faster-whisper, and FFmpeg so the suite does not need a GPU or media binaries.
- **Container defaults.** Multi-stage slim image, non-root UID 1000, Docker `HEALTHCHECK`, Compose healthchecks, and Postgres/API ports bound to localhost.

## Quick start

### Docker Compose

```bash
cp .env.example .env
# Set POSTGRES_PASSWORD in .env before starting.
docker compose up -d --build
```

Then open:

- Flow-style Studio UI: http://localhost:8000
- Multi-agent workspace: http://localhost:8000/agents
- OpenAPI docs: http://localhost:8000/docs
- Liveness: http://localhost:8000/health
- Readiness: http://localhost:8000/ready

Ollama is expected on the host. Compose points the API at `http://host.docker.internal:11434`.

### Local Python (SQLite)

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# Optional: export DATABASE_URL=sqlite:///./studio_data/studio.db
python -m uvicorn app.main:app --reload --port 8000
```

FFmpeg must be on `PATH` (or `FFMPEG_BIN`) to render. Ollama is required for local script generation unless a cloud LLM key is configured.

### Windows executable

```powershell
.\build_windows.bat
```

The PyInstaller spec bundles `index.html`, `studio.css`, `studio.js`, and `agents.html`. Place `ffmpeg.exe` and `ffprobe.exe` in `bin/` next to the executable if FFmpeg is not installed system-wide.

## API overview

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Liveness |
| `GET` | `/ready` | Readiness (database ping) |
| `GET` | `/api/health` | FFmpeg / LLM / Whisper / DB status for the UI |
| `GET/POST` | `/api/characters` | Character library |
| `PATCH` | `/api/characters/{id}` | Edit a character |
| `DELETE` | `/api/characters/{id}` | Delete a character |
| `GET` | `/api/scenes/{id}/media/{kind}` | Preview uploaded scene video, audio, or SFX |
| `GET/POST` | `/api/projects` | List or create projects |
| `GET/PATCH/DELETE` | `/api/projects/{id}` | Read, update, or delete a project |
| `POST` | `/api/projects/{id}/generate-script` | LLM shot list for a project |
| `POST` | `/api/projects/{id}/scenes` | Add a scene |
| `PATCH/DELETE` | `/api/scenes/{id}` | Update or delete a scene |
| `POST` | `/api/scenes/{id}/upload-video` | Upload a scene clip |
| `POST` | `/api/scenes/{id}/upload-audio` | Upload a scene voiceover |
| `POST` | `/api/projects/{id}/render` | Assemble the episode MP4 |
| `GET` | `/api/projects/{id}/output` | Download the rendered MP4 |
| `GET` | `/api/agents/team` | Agent roster |
| `POST` | `/api/agents/chat` | Direct or group agent chat |
| `POST` | `/api/agents/projects/{id}/run` | Start the multi-agent pipeline |
| `POST` | `/api/agents/runs/{id}/approve` | Approve or revise a checkpoint |

Interactive OpenAPI docs are served at `/docs`.

## Tests and linters

```bash
pip install -r requirements-dev.txt
ruff check .
ruff format --check .
pytest
```

The pytest suite covers settings validation, health/readiness, studio CRUD and uploads, agent checkpoints, SQLAlchemy lifecycle, subtitle helpers, LLM clients with `httpx.MockTransport`, and the renderer with FFmpeg mocked. CI runs the same `ruff` and `pytest` commands, applies Alembic migrations on PostgreSQL 16, and builds the Docker image.

## License

MIT
