# ============================================================================
# VPROFITABLES V2-HYPER — Render Free (512 MB RAM, Zero-Card, Multi-Tenant)
# ============================================================================
# Stage 1 builds the Code-Split React SPA; Stage 2 runs the <150 MB RAM
# Multi-Tenant Cloud-Lite FastAPI server (JWT Auth + Postgres/SQLite User OLTP).
# ============================================================================

# ── STAGE 1: BUILD CODE-SPLIT REACT SPA ──────────────────────────────────────
FROM node:22-slim AS frontend-builder
WORKDIR /build/frontend
COPY frontend/package.json ./
RUN npm install --no-audit --no-fund
COPY frontend/ ./
RUN npx vite build

# ── STAGE 2: ULTRA-LEAN <150 MB RAM MULTI-TENANT PYTHON FASTAPI RUNTIME ──────
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    TZ=Asia/Kolkata \
    PYTHONPATH=/app \
    VPROF_ENV=production \
    V2_STATIC_UI_DIR=/app/static_ui \
    V2_CLOUD_DATA_DIR=/app/data_lake \
    V2_USER_DB_PATH=/app/data_lake/app_users.db

WORKDIR /app

COPY deploy/render/requirements-render.txt /tmp/requirements-render.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /tmp/requirements-render.txt

COPY core/__init__.py ./core/__init__.py
COPY core/paths.py ./core/paths.py
COPY core/auth.py ./core/auth.py
COPY core/user_store.py ./core/user_store.py
COPY deploy/__init__.py ./deploy/__init__.py
COPY deploy/render/ ./deploy/render/
COPY --from=frontend-builder /build/frontend/dist /app/static_ui

RUN mkdir -p /app/data_lake/gold /app/data_lake/silver

EXPOSE 10000

CMD ["sh", "-c", "uvicorn deploy.render.cloud_lite_server:app --host 0.0.0.0 --port ${PORT:-10000} --workers 1 --log-level info"]
