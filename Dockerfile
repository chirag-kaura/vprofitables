# ============================================================================
# VPROFITABLES V2-HYPER — Multi-Stage Production Dockerfile (ARM64 & x86_64)
# ============================================================================
# Targets:
#   - backend : Python 3.11 FastAPI V-Hyper Gateway + Legacy Bridge + Orchestrator
#   - web     : Caddy 2 Edge Reverse Proxy + Code-Split React Production SPA
# ============================================================================

# ── STAGE 1: BUILD CODE-SPLIT REACT SPA ──────────────────────────────────────
FROM node:22-alpine AS frontend-builder
WORKDIR /build/frontend

COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci --no-audit --no-fund

COPY frontend/ ./
RUN npm run build


# ── STAGE 2: PYTHON V-HYPER BACKEND RUNTIME ──────────────────────────────────
FROM python:3.11-slim AS backend

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    TZ=Asia/Kolkata \
    PYTHONPATH=/app \
    NUMBA_CACHE_DIR=/app/logs/numba_cache

WORKDIR /app

# System runtime libs: OpenMP (LightGBM/Numba), curl (healthchecks), tzdata (IST)
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        curl \
        libgomp1 \
        libxml2-dev \
        libxslt1-dev \
        tzdata \
    && ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone \
    && rm -rf /var/lib/apt/lists/*

COPY deploy/cloud/requirements-cloud.txt /tmp/requirements-cloud.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /tmp/requirements-cloud.txt

# Copy Python application code (persistent DB, Parquet lake, & logs are mounted as volumes)
COPY api_v2/ ./api_v2/
COPY core/ ./core/
COPY data_platform/ ./data_platform/
COPY *.py ./

RUN mkdir -p /app/data_lake /app/logs /app/logs/numba_cache

EXPOSE 5050 5051

HEALTHCHECK --interval=20s --timeout=5s --start-period=45s --retries=5 \
    CMD curl -fsS http://127.0.0.1:5050/api/v2/platform/health || exit 1

CMD ["uvicorn", "api_v2.main:app", "--host", "0.0.0.0", "--port", "5050", "--workers", "1", "--log-level", "info"]


# ── STAGE 3: CADDY 2 EDGE WEB SERVER + REVERSE PROXY ─────────────────────────
FROM caddy:2-alpine AS web
COPY deploy/cloud/Caddyfile /etc/caddy/Caddyfile
COPY --from=frontend-builder /build/frontend/dist /srv/www
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD wget -q --spider http://127.0.0.1:8080/index.html || exit 1
