@echo off
setlocal
title VPROFITABLES V2-HYPER - Clean Shutdown
cd /d "%~dp0"

set "NO_PAUSE=0"
for %%A in (%*) do (
    if /I "%%~A"=="--no-pause" set "NO_PAUSE=1"
)

echo ============================================================================
echo   VPROFITABLES V2-HYPER - STOPPING ALL SERVICES CLEANLY
echo ============================================================================
echo.

echo [1/2] Stopping V-Hyper Gateway 5050, Legacy Bridge 5051 and UI Server 5173...
powershell -NoProfile -Command "foreach ($port in @(5050, 5051, 5173)) { $pids = (Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique); foreach ($p in $pids) { if ($p -gt 0) { Stop-Process -Id $p -Force -ErrorAction SilentlyContinue; Write-Host ('      Stopped PID ' + $p + ' on port ' + $port) } } }"

echo [2/2] Checking Docker containers...
docker info >nul 2>&1
if errorlevel 1 goto :NO_DOCKER
docker compose -f docker-compose.vhyper.yml down >nul 2>&1
docker compose -f docker-compose.observability.yml down >nul 2>&1
echo       Docker containers stopped cleanly [OK]
goto :DONE_STOP

:NO_DOCKER
echo       Docker Desktop not running - skipped [OK]

:DONE_STOP
echo.
echo All Vprofitables V2-Hyper processes and ports 5050, 5051, 5173 are now FREE.
echo.
if "%NO_PAUSE%"=="0" pause
exit /b 0
