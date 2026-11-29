#!/usr/bin/env bash
set -euo pipefail

cd /app
echo "============================================================================"
echo "  VPROFITABLES V2-HYPER — Cardless 16 GB HuggingFace Space Bootstrapping"
echo "============================================================================"

# 1. Pull latest Silver Parquet Lakehouse, Gold V-Tensor & SQLite DB from Private HF Dataset
if [ -n "${HF_DATASET_REPO:-}" ]; then
    echo "[1/4] Pulling Lakehouse & DB from Private HF Dataset: ${HF_DATASET_REPO} ..."
    python -X utf8 /app/deploy/hf_space/sync_hf_lakehouse.py --pull --include-sqlite || \
        echo "[WARN] Initial HF Dataset pull returned non-zero (continuing with local fallback)"
else
    echo "[1/4] HF_DATASET_REPO not set — skipping remote Lakehouse pull."
fi

# 2. Start Legacy API Bridge (app.py) on internal port 5051
echo "[2/4] Starting Legacy API Bridge (app.py) on 127.0.0.1:5051 ..."
GANN_PORT=5051 python -X utf8 /app/app.py > /app/logs/legacy_5051.log 2>&1 &
LEGACY_PID=$!

# 3. Start FastAPI V-Hyper Async Gateway on internal port 5050
echo "[3/4] Starting FastAPI V-Hyper Gateway on 127.0.0.1:5050 ..."
uvicorn api_v2.main:app --host 127.0.0.1 --port 5050 --workers 1 --log-level info > /app/logs/vhyper_5050.log 2>&1 &
VHYPER_PID=$!

# Wait briefly for FastAPI to accept requests before opening port 7860
for i in $(seq 1 30); do
    if curl -fsS http://127.0.0.1:5050/api/v2/platform/health >/dev/null 2>&1; then
        echo "      [OK] FastAPI V-Hyper Gateway healthy after ${i}s!"
        break
    fi
    sleep 1
done

cleanup() {
    echo "[SHUTDOWN] Stopping background Python servers..."
    kill "${VHYPER_PID}" "${LEGACY_PID}" 2>/dev/null || true
}
trap cleanup SIGTERM SIGINT

# 4. Run Caddy Edge Reverse Proxy in foreground on port 7860 (HuggingFace Spaces entrypoint)
echo "[4/4] Serving Code-Split React UI + API + WebSockets on 0.0.0.0:7860 ..."
exec /usr/bin/caddy run --config /app/deploy/hf_space/Caddyfile --adapter caddyfile
