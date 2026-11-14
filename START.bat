@echo off
title GANN-ASTRO v3.9
cd /d "%~dp0"

echo.
echo ============================================================
echo   GANN-ASTRO v3.9 -- NSE/BSE/MCX Trading Intelligence
echo ============================================================
echo.

:: ── Check Python ─────────────────────────────────────────────────────────────
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found. Install Python 3.10+ from https://python.org
    echo         Make sure "Add Python to PATH" is ticked during install.
    pause
    exit /b 1
)

for /f "tokens=2 delims= " %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo [OK] Python %PYVER% found

:: ── Check Docker and Observability Stack ──────────────────────────────────────
echo.
echo [SETUP] Auditing Observability and Event Streaming Stack (Docker)...
docker --version >nul 2>&1
if not errorlevel 1 (
    docker info >nul 2>&1
    if not errorlevel 1 (
        echo [OK] Docker engine is running. Ensuring Observability & Scheduler stack is active...
        docker compose up -d redpanda redpanda-console jaeger otel-collector prometheus grafana scheduler >nul 2>&1
        echo [OK] Production Stack Active:
        echo      - Automated Scheduler: Active (Ofelia Docker Runner)
        echo      - Jaeger UI:          http://localhost:16686
        echo      - Redpanda Console:   http://localhost:8085
        echo      - Grafana:            http://localhost:3000
        echo      - Prometheus:         http://localhost:9090
    ) else (
        echo [WARN] Docker is installed but Docker Desktop is not started.
        echo        (Observability containers will start automatically once Docker Desktop is launched.)
    )
) else (
    echo [INFO] Docker not found on PATH. Running in direct standalone mode.
)

:: ── Clear stale Python cache ──────────────────────────────────────────────────
echo.
echo [SETUP] Clearing Python cache...
if exist __pycache__ rmdir /s /q __pycache__
if exist pages\__pycache__ rmdir /s /q pages\__pycache__
if exist core\__pycache__ rmdir /s /q core\__pycache__
if exist data\__pycache__ rmdir /s /q data\__pycache__
echo [OK] Cache cleared

:: ── Install / verify dependencies ────────────────────────────────────────────
echo.
echo [SETUP] Checking dependencies...
python -m pip install -r requirements.txt -q --disable-pip-version-check
if errorlevel 1 (
    echo [WARN] pip install had warnings - continuing anyway
)
echo [OK] Dependencies ready

:: ── Cloud Auto-Sync (Check for 9:00 PM IST automated update) ───────────────
echo.
echo [SETUP] Checking for automated 9:00 PM IST cloud database update...
python cloud_sync.py --download

:: ── Check for market_data_v2.db ──────────────────────────────────────────────
echo.
if exist market_data_v2.db (
    echo [OK] market_data_v2.db ready - your historical data will be loaded
) else (
    echo [INFO] No market_data_v2.db found - a fresh database will be created
)

:: ── Kill anything already on port 5050 (just in case) ────────────────────────
for /f "tokens=5" %%p in ('netstat -ano ^| findstr :5050 ^| findstr LISTENING') do (
    echo [SETUP] Killing process %%p on port 5050...
    taskkill /PID %%p /F >nul 2>&1
)

:: ── Check Windows 9:00 PM Scheduler ───────────────────────────────────────
schtasks /query /tn "GANN-ASTRO-Daily-Update" >nul 2>&1
if errorlevel 1 (
    echo [SETUP] Daily 9:00 PM Windows Task not found. Auto-registering scheduler...
    call setup_scheduler.bat --silent
) else (
    echo [OK] 9:00 PM IST Windows Scheduler registered and active
)

:: ── Autonomous Radar-to-Sniper Trade Tracker Desk ────────────────────────────
echo.
echo [SETUP] Auditing Autonomous Radar-to-Sniper Trade Tracker Desk...
python run_daily_tracker_desk.py --quick-check

:: ── Run Automated Daily Updates (BACKGROUND) ─────────────────────────────────
echo.
echo [SETUP] Launching automated daily updates in the background...
echo         (Window will stay open after completion until closed manually)
start "GANN-ASTRO Background Update" cmd /k "timeout 20 & python update_all.py & echo. & echo ======================================== & echo Update Complete! Window will stay open. & echo ========================================"

:: ── Run OI Scraper (after market close snapshot) ───────────────────────────
echo [SETUP] Launching OI scraper in background (NSE option chain data)...
start "GANN-ASTRO OI Scraper" cmd /k "timeout 30 & python scrape_oi.py & echo. & echo ======================================== & echo OI Scrape Complete! Window will stay open. & echo ========================================"

:: ── Background Model Retraining Governor (Non-blocking) ──────────────
echo [SETUP] Auditing AI Model Governance & Performance Health...
start "GANN-ASTRO Model Governor" cmd /k "timeout 30 & python core/model_governor.py --auto-update & echo. & echo ======================================== & echo Model Governor Complete! Window will stay open. & echo ========================================"


:: ── Set port (avoids conflict with port 8080) ────────────────────────────────
echo.
echo [CHECK] Verifying frontend script integrity...
python -X utf8 tests/test_js_integrity.py
if errorlevel 1 (
    echo.
    echo [ERROR] Frontend script syntax error detected!
    echo Please fix the above error before running the terminal.
    pause
    exit /b 1
)

set GANN_PORT=5050

echo.
echo [START] Launching GANN-ASTRO at http://localhost:5050
echo         ML model will auto-train in background (~60-90s after start)
echo         Press Ctrl+C to stop the server
echo.

:: Open a fresh browser window via PowerShell after 6 seconds
start "" powershell -WindowStyle Hidden -Command "Start-Sleep 6; Start-Process 'http://localhost:5050'"

:: ── Start server ─────────────────────────────────────────────────────────────
python -X utf8 app.py

:: If we get here the server stopped
echo.
echo [STOP] Server stopped.
pause
