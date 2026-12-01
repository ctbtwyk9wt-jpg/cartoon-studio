@echo off
chcp 65001 >nul
title Cartoon Studio v1 — Dev запуск
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Создаю виртуальное окружение .venv...
    py -3 -m venv .venv || python -m venv .venv
)

echo [2/3] Устанавливаю зависимости из requirements.txt...
.venv\Scripts\python.exe -m pip install --upgrade pip >nul
.venv\Scripts\python.exe -m pip install -r requirements.txt

echo [3/3] Запускаю Cartoon Studio...
.venv\Scripts\python.exe -m app.main
pause
