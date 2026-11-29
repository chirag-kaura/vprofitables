@echo off
setlocal EnableDelayedExpansion
title VPROFITABLES V2-HYPER - Control Console
cd /d "%~dp0"
if not exist "logs" mkdir "logs"

set "NO_PAUSE=0"
set "NO_BROWSER=0"
set "WITH_OBS=0"
for %%A in (%*) do (
    if /I "%%~A"=="--no-pause" set "NO_PAUSE=1"
    if /I "%%~A"=="--no-browser" set "NO_BROWSER=1"
    if /I "%%~A"=="--observability" set "WITH_OBS=1"
)

echo ============================================================================
echo   VPROFITABLES V2-HYPER LAUNCHER (DuckDB + V-Tensor + FastAPI + V-Pulse)
echo ============================================================================
echo.

REM --- Detect Anaconda Python and Node explicitly ---
set "PY_EXE=python"
if exist "C:\Users\HP\anaconda3\python.exe" (
    set "PY_EXE=C:\Users\HP\anaconda3\python.exe"
    set "PATH=C:\Users\HP\anaconda3;C:\Users\HP\anaconda3\Scripts;C:\Users\HP\anaconda3\Library\bin;C:\Program Files\nodejs;%PATH%"
) else (
    set "PATH=C:\Program Files\nodejs;%PATH%"
)

echo [1/7] Clearing stale ports (5050, 5051, 5173) and checking system RAM...
powershell -NoProfile -Command "foreach ($p in @(5050,5051,5173)) { (Get-NetTCPConnection -LocalPort $p -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique) | ForEach-Object { if ($_ -gt 0) { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue } } }; $os = Get-CimInstance Win32_OperatingSystem; $freeGB = [math]::Round($os.FreePhysicalMemory / 1048576, 2); Write-Host ('      Free RAM: ' + $freeGB + ' GB | Ports 5050/5051/5173 clean [OK]')"

echo [2/7] Checking Docker Desktop for Valkey Redis and NATS JetStream...
docker info >nul 2>&1
if errorlevel 1 goto :DOCKER_OFF

echo       Docker Engine ONLINE - starting Valkey 256MB and NATS JetStream 64MB...
docker compose -f docker-compose.vhyper.yml up -d >nul 2>&1
if "%WITH_OBS%"=="1" (
    echo       Starting Observability Profile: OTel + Prometheus + Jaeger + Grafana...
    docker compose -f docker-compose.observability.yml up -d >nul 2>&1
    set "OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318"
)
echo       Docker Core Ready [OK]
goto :AFTER_DOCKER

:DOCKER_OFF
echo       Docker Desktop is stopped - using built-in zero-latency L1 Cache and Async Event Bus [OK]
echo       Tip: Open Docker Desktop and run start.bat --observability for Valkey + NATS + Grafana + Jaeger

:AFTER_DOCKER
echo [3/7] Verifying V-Lakehouse Silver Parquet and Gold V-Tensor Cube...
if not exist "data_lake\silver\daily_prices.parquet" (
    echo       Building Silver Parquet V-Lakehouse from market_data_v2.db...
    set "PYTHONPATH=."
    "%PY_EXE%" -u -X utf8 -m data_platform.lakehouse
)
if not exist "data_lake\gold\v_tensor_v2.npz" (
    echo       Building Gold V-Tensor AVX-512 Cube...
    set "PYTHONPATH=."
    "%PY_EXE%" -u -X utf8 -c "from data_platform.v_tensor import build_v_tensor_gold; build_v_tensor_gold()"
)
echo       V-Lakehouse and V-Tensor Verified [OK]

REM --- Launch all 3 servers as TRUE DETACHED background processes (immune to closing this window or Ctrl+C!) ---
set "ROOT_DIR=%~dp0"
if "%ROOT_DIR:~-1%"=="\" set "ROOT_DIR=%ROOT_DIR:~0,-1%"

echo [4/7] Starting Detached Legacy API Bridge (app.py) on internal port 5051...
powershell -NoProfile -Command "$env:GANN_PORT='5051'; Start-Process -FilePath '%PY_EXE%' -ArgumentList '-X','utf8','app.py' -WorkingDirectory '%ROOT_DIR%' -WindowStyle Hidden -RedirectStandardOutput '%ROOT_DIR%\logs\legacy_5051.log' -RedirectStandardError '%ROOT_DIR%\logs\legacy_5051.err.log'"

echo [5/7] Starting Detached V-Hyper Async FastAPI Gateway on port 5050...
powershell -NoProfile -Command "$env:PYTHONPATH='%ROOT_DIR%'; $env:V2_LEGACY_URL='http://127.0.0.1:5051'; Start-Process -FilePath '%PY_EXE%' -ArgumentList '-X','utf8','-m','uvicorn','api_v2.main:app','--host','127.0.0.1','--port','5050','--log-level','info' -WorkingDirectory '%ROOT_DIR%' -WindowStyle Hidden -RedirectStandardOutput '%ROOT_DIR%\logs\vhyper_5050.log' -RedirectStandardError '%ROOT_DIR%\logs\vhyper_5050.err.log'"

echo [6/7] Starting Detached Edge Code-Split Frontend on http://127.0.0.1:5173...
if not exist "frontend\dist\index.html" (
    echo       Building frontend production bundle...
    pushd "%ROOT_DIR%\frontend"
    call npx.cmd vite build
    popd
)
powershell -NoProfile -Command "Start-Process -FilePath 'cmd.exe' -ArgumentList '/c','npx.cmd vite preview --port 5173 --host 127.0.0.1' -WorkingDirectory '%ROOT_DIR%\frontend' -WindowStyle Hidden -RedirectStandardOutput '%ROOT_DIR%\logs\ui_5173.log' -RedirectStandardError '%ROOT_DIR%\logs\ui_5173.err.log'"

echo [7/7] Waiting for V-Hyper Gateway, Legacy Bridge and Frontend health checks...
powershell -NoProfile -Command "$ok5050=$false; for($i=0; $i -lt 40; $i++){ try { $r = Invoke-RestMethod -Uri 'http://127.0.0.1:5050/api/v2/platform/health' -TimeoutSec 2; if($r.status -eq 'success'){ Write-Host ('      [OK] FastAPI V-Hyper (5050): ' + $r.engine_version + ' | Cache=' + $r.cache.mode + ' | Bus=' + $r.event_bus.mode); $ok5050=$true; break } } catch { Start-Sleep -Milliseconds 500 } }; if(-not $ok5050){ Write-Host '      [FAIL] Port 5050 did not respond - see logs\vhyper_5050.err.log' }; $ok5051=$false; for($i=0; $i -lt 40; $i++){ try { $r1 = Invoke-WebRequest -Uri 'http://127.0.0.1:5051/api/ticker' -UseBasicParsing -TimeoutSec 2; if($r1.StatusCode -eq 200){ Write-Host '      [OK] Legacy API Bridge (5051): HTTP 200 Ready'; $ok5051=$true; break } } catch { Start-Sleep -Milliseconds 500 } }; if(-not $ok5051){ Write-Host '      [WARN] Port 5051 still warming up - see logs\legacy_5051.err.log' }; $ok5173=$false; for($i=0; $i -lt 20; $i++){ try { $r2 = Invoke-WebRequest -Uri 'http://127.0.0.1:5173/' -UseBasicParsing -TimeoutSec 2; if($r2.StatusCode -eq 200){ Write-Host '      [OK] Edge Frontend UI (5173): HTTP 200 Ready'; $ok5173=$true; break } } catch { Start-Sleep -Milliseconds 500 } }; if(-not $ok5173){ Write-Host '      [FAIL] Port 5173 did not respond - see logs\ui_5173.err.log' }"

if "%NO_BROWSER%"=="0" start "" "http://127.0.0.1:5173/#/my-dashboard"
if "%NO_PAUSE%"=="1" exit /b 0

:CONTROL_MENU
echo.
echo ============================================================================
echo   VPROFITABLES V2-HYPER IS RUNNING SILENTLY IN THE BACKGROUND
echo   (Closing this window will NOT stop your servers!)
echo ----------------------------------------------------------------------------
echo   - Trading Platform UI  : http://127.0.0.1:5173/#/my-dashboard
echo   - FastAPI OpenAPI Docs : http://127.0.0.1:5050/docs
echo   - Platform Health JSON : http://127.0.0.1:5050/api/v2/platform/health
echo   - Prometheus Metrics   : http://127.0.0.1:5050/metrics
echo   - V-Pulse WebSocket    : ws://127.0.0.1:5050/ws/v2/stream
echo   - Logs Folder          : logs\vhyper_5050.log , logs\legacy_5051.log , logs\ui_5173.log
echo ============================================================================
echo   [O] Open Dashboard   [H] Live Health Check   [S] Stop All Servers   [Q] Close Window (Keep Running)
set "CHOICE="
set /p "CHOICE=Select option (O/H/S/Q): "
if /I "%CHOICE%"=="O" (
    start "" "http://127.0.0.1:5173/#/my-dashboard"
    goto :CONTROL_MENU
)
if /I "%CHOICE%"=="H" (
    powershell -NoProfile -Command "Get-NetTCPConnection -LocalPort 5050,5051,5173 -State Listen -ErrorAction SilentlyContinue | Select-Object LocalPort, OwningProcess | Format-Table -AutoSize"
    goto :CONTROL_MENU
)
if /I "%CHOICE%"=="S" (
    call "%~dp0stop.bat" --no-pause
    exit /b 0
)
if /I "%CHOICE%"=="Q" exit /b 0
goto :CONTROL_MENU
