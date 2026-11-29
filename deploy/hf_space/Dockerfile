# ============================================================================
# VPROFITABLES V2-HYPER — Cardless 16 GB RAM HuggingFace Spaces Docker Image
# ============================================================================
# Runs React SPA + Caddy Edge (:7860) + FastAPI V-Hyper (:5050) + Legacy Bridge (:5051)
# inside HuggingFace's Free 2 vCPU / 16 GB RAM / 50 GB Disk container (uid=1000).
# Zero credit card and zero debit card required.
# ============================================================================

# ── STAGE 1: BUILD CODE-SPLIT REACT SPA ──────────────────────────────────────
FROM node:22-alpine AS frontend-builder
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ── STAGE 2: STATIC CADDY EDGE BINARY ────────────────────────────────────────
FROM caddy:2-alpine AS caddy-bin

# ── STAGE 3: UNIFIED 16 GB RAM PYTHON + CADDY RUNTIME (UID 1000) ─────────────
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    TZ=Asia/Kolkata \
    PYTHONPATH=/app \
    HOME=/home/user \
    XDG_DATA_HOME=/tmp/caddy-data \
    XDG_CONFIG_HOME=/tmp/caddy-config \
    NUMBA_CACHE_DIR=/tmp/numba_cache \
    GANN_PORT=5051 \
    V2_LEGACY_URL=http://127.0.0.1:5051 \
    V2_GATEWAY_URL=http://127.0.0.1:5050 \
    V2_CLOUD_MODE=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        curl \
        libgomp1 \
        libxml2-dev \
        libxslt1-dev \
        tzdata \
    && ln -snf /usr/share/zoneinfo/$TZ /etc/localtime && echo $TZ > /etc/timezone \
    && rm -rf /var/lib/apt/lists/* \
    && useradd -m -u 1000 user

COPY --from=caddy-bin /usr/bin/caddy /usr/bin/caddy

WORKDIR /app

COPY deploy/cloud/requirements-cloud.txt /tmp/requirements-cloud.txt
COPY deploy/hf_space/requirements-hf.txt /tmp/requirements-hf.txt
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r /tmp/requirements-hf.txt

COPY api_v2/ ./api_v2/
COPY core/ ./core/
COPY data_platform/ ./data_platform/
COPY deploy/ ./deploy/
COPY *.py ./
COPY --from=frontend-builder /build/frontend/dist /app/static_ui

RUN mkdir -p /app/data_lake /app/logs /tmp/caddy-data /tmp/caddy-config /tmp/numba_cache \
    && chmod +x /app/deploy/hf_space/entrypoint.sh \
    && chown -R 1000:1000 /app /tmp/caddy-data /tmp/caddy-config /tmp/numba_cache

USER user

EXPOSE 7860

CMD ["/app/deploy/hf_space/entrypoint.sh"]
