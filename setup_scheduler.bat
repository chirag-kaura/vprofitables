@echo off
setlocal
title VPROFITABLES V2-HYPER - Windows Scheduled Tasks Setup (08:45 / 15:45 / 21:00 IST)
cd /d "%~dp0"

echo ============================================================================
echo   VPROFITABLES V2-HYPER - Headless Windows Scheduler Setup (Path A)
echo ============================================================================
echo.

set "PY_EXE=python"
if exist "C:\Users\HP\anaconda3\python.exe" (
    set "PY_EXE=C:\Users\HP\anaconda3\python.exe"
) else (
    for /f "tokens=*" %%p in ('where python 2^>nul') do (
        set "PY_EXE=%%p"
        goto :found_py
    )
)
:found_py

set "ROOT_DIR=%~dp0"
if "%ROOT_DIR:~-1%"=="\" set "ROOT_DIR=%ROOT_DIR:~0,-1%"

echo [OK] Python Executable : %PY_EXE%
echo [OK] Orchestrator      : %ROOT_DIR%\update_all.py
echo [OK] Tasks to register :
echo      1. VPROFITABLES-PreOpen-0845   (08:45 IST Daily - News + US Macro + Flows + Lakehouse)
echo      2. VPROFITABLES-PostClose-1545 (15:45 IST Daily - Prices + Deals + Flows + Lakehouse)
echo      3. GANN-ASTRO-Daily-Update     (21:00 IST Daily - Full 5-Stage Institutional Rebuild)
echo [OK] Safeguards        : Missed Catch-Up, IgnoreNew Lock, Battery Safe, Below-Normal Priority
echo.

powershell -NoProfile -ExecutionPolicy Bypass -File "%ROOT_DIR%\scripts\register_windows_tasks.ps1" -PythonExe "%PY_EXE%" -WorkDir "%ROOT_DIR%"

if /I "%1"=="--silent" exit /b 0
if /I "%1"=="/silent" exit /b 0
echo.
pause
exit /b 0
