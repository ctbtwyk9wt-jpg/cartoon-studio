# Cartoon Studio

Модульная веб-студия для полуавтоматического производства ИИ-мультфильмов. Объединяет мультиагентный пайплайн для проработки сценариев и промптов, гибридный LLM-клиент (локальная Ollama + облачные API) и студию монтажа на базе FFmpeg для сборки готовых клипов и озвучки из внешних сервисов (Syntx AI, Kling, Veo, Runway, ElevenLabs и др.).

> Встроенная автогенерация слайдшоу (`animatic` / Ken Burns) и авто-озвучка (`edge-tts`) удалены из проекта ради стабильности, лёгкой сборки и фокуса на качественном внешнем медиа-контенте.

## Возможности

* **Мультиагентное пространство (`/agents`)** — новый UX с личными и групповыми чатами агентов, библиотекой персонажей, разбивкой на сцены и генерацией структурированных промптов.
* **Гибридный LLM-клиент** — переключение между локальными моделями через Ollama и облачными API (включая Groq).
* **Студия монтажа (`/`)** — сборка готовых видеоклипов и аудиодорожек через FFmpeg: обрезка, переходы `xfade`, автосубтитры (`faster-whisper`), audio ducking, SFX, логотип, интро/аутро и LUT.
* **Чистый REST API** — интерактивная документация Swagger (`/docs`) и health-чек (`/api/health`).
* **Продакшн-стек и автономность** — FastAPI, SQLAlchemy 2.0, миграции Alembic, PostgreSQL 16 в Docker Compose и поддержка SQLite для сборки автономного Windows `.exe` через PyInstaller.

## Быстрый старт (Docker Compose)

Рекомендуемый способ запуска — всё окружение и база данных PostgreSQL 16 поднимаются автоматически:

~~~bash
docker compose up -d --build
~~~

После запуска студия доступна по адресам:
* **Студия монтажа:** `http://localhost:8000`
* **Мультиагентный UX:** `http://localhost:8000/agents`
* **Документация API (Swagger):** `http://localhost:8000/docs`
* **Проверка состояния:** `http://localhost:8000/api/health`

Полезные команды управления:

~~~bash
docker compose logs -f api   # просмотр логов сервера
docker compose down          # остановка контейнеров (данные БД сохраняются)
~~~

## Локальный запуск (Python)

Для разработки без Docker (рекомендуется Python 3.11 / 3.12):

~~~powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
~~~

## Структура проекта

* `app/main.py` — точка входа FastAPI и основные роуты студии.
* `app/routes_agents.py` — API мультиагентного пайплайна и чатов.
* `app/db.py` — конфигурация SQLAlchemy 2.0 (PostgreSQL / SQLite).
* `app/static/` — фронтенд студии и новый UX (`agents.html`).
* `alembic/` — миграции базы данных.
* `tests/` — автотесты (`pytest`).
* `docker-compose.yml` и `Dockerfile` — контейнеризация API и PostgreSQL 16.

## Проверка кода и CI

В репозитории настроен GitHub Actions CI, который на каждый Pull Request проверяет сборку Docker-образа, линтер `ruff`, миграции Alembic и тесты `pytest` на PostgreSQL 16:

~~~bash
ruff check .
pytest
~~~

## Лицензия

MIT