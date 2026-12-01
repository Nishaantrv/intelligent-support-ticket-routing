@echo off
title Lisso AI — Lite 8GB Single-Server Launcher
echo ============================================================
echo   Lisso AI — Intelligent Support Ticket Triage (Lite Mode)
echo   Optimized for 8 GB RAM / Intel i5 Laptops (INT8 + 1 Server)
echo ============================================================
echo.

set MODEL_PROFILE=lite
set LLM_PROVIDER=local_hf
set HF_HUB_DISABLE_SYMLINKS_WARNING=1

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Creating Python virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo ERROR: Python 3.10+ is required. Please install Python and re-run.
        pause
        exit /b 1
    )
    echo [2/3] Installing dependencies (first run only)...
    .venv\Scripts\pip.exe install -r requirements.txt
)

echo [3/3] Starting single-server FastAPI + Bundled Lisso UI on http://127.0.0.1:8000 ...
echo       (Zero Node.js / Vite needed! First ticket downloads ~450 MB of compact HF models once.)
echo.
start "" http://127.0.0.1:8000
.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
pause
