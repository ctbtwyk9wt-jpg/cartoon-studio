@echo off
chcp 65001 >nul
title Сборка CartoonStudio.exe для Windows
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [1/4] Создаю виртуальное окружение .venv...
    py -3 -m venv .venv || python -m venv .venv
)

echo [2/4] Устанавливаю зависимости (FastAPI, Uvicorn, faster-whisper, PyInstaller)...
.venv\Scripts\python.exe -m pip install --upgrade pip >nul
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt

echo [3/4] Собираю CartoonStudio.exe...
.venv\Scripts\pyinstaller.exe --clean -y cartoon_studio.spec

if not exist "dist\CartoonStudio.exe" (
    echo [Ошибка] Сборка не завершилась. Проверьте сообщения выше.
    pause
    exit /b 1
)

echo [4/4] Готово!
echo Итоговый файл лежит здесь: dist\CartoonStudio.exe
echo.
echo Совет: если положить рядом с CartoonStudio.exe папку bin\ с ffmpeg.exe и ffprobe.exe,
echo другу вообще не придется устанавливать FFmpeg отдельно.
echo.
pause
