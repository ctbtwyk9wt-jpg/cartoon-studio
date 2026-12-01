# syntax=docker/dockerfile:1
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    OPEN_BROWSER=false

# Системные зависимости: FFmpeg, шрифты с кириллицей для субтитров, libpq5, curl для healthcheck
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    fonts-dejavu-core \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Непривилегированный пользователь с фиксированным UID 1000 (совпадает с обычным Linux-хостом)
RUN useradd --uid 1000 --create-home --shell /bin/bash appuser

WORKDIR /app

# Сначала ставим зависимости для кэширования слоёв Docker
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# Копируем код сразу с нужным владельцем, чтобы не дублировать файлы в лишнем слое
COPY --chown=appuser:appuser . .

# Каталоги cartoon-studio и кэш моделей faster-whisper
RUN mkdir -p /app/projects /app/studio_data /home/appuser/.cache/huggingface \
    && chown -R appuser:appuser /app/projects /app/studio_data /home/appuser/.cache

USER appuser

EXPOSE 8000

# Точка входа cartoon-studio: app/main.py -> app.main:app
# Если настроен Alembic, сначала применяются миграции, затем стартует Uvicorn
CMD ["sh", "-c", "if [ -f alembic.ini ]; then alembic upgrade head; fi && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
