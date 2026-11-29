"""
api_v2/main.py — Phase 3, 4 & 6: V-Hyper Async FastAPI Gateway + Valkey/Redis + NATS + WebSockets + OpenTelemetry + Prometheus
==============================================================================================================================
Owns public backend port 5050 with:
  - Sub-2ms L1/L2 Valkey/Redis materialized reads for all V2 Brain endpoints
  - 18ms Numba AVX-512 V-Tensor fast backtest + 200-path CPCV endpoint
  - NATS JetStream real-time event spine + `/ws/v2/stream` WebSocket push hub
  - OpenTelemetry distributed tracing (OTLP -> Jaeger) + Prometheus `/metrics`
  - Zero-breakage async HTTPX bridge to legacy `app.py` on internal port 5051
"""

import asyncio
import json
import os
import time
from contextlib import asynccontextmanager
from datetime import date, datetime
from typing import Any, Dict, Optional, Set

import httpx
from pathlib import Path
from fastapi import Depends, FastAPI, Query, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from prometheus_client import Counter, Gauge, Histogram, generate_latest, CONTENT_TYPE_LATEST

from core.auth import decode_access_token, load_project_env, verify_unsubscribe_token
load_project_env()

from api_v2.auth import AuthenticatedUser, get_current_user, require_admin, router as v3_auth_router
from api_v2.cache import VHyperCache
from api_v2.consumer_bff import router as v3_consumer_router
from api_v2.copilot_v3 import router as v3_copilot_router
from core.user_store import (
    get_user_db_connection,
    get_user_notification_prefs,
    init_user_oltp_schema,
    update_user_notification_prefs,
)
from core.v3_schema import init_v3_schema
from data_platform.duckdb_dal import V2DuckDBLakehouse
from data_platform.event_bus import VPulseEventBus
from data_platform.lakehouse import LAKE_ROOT
from data_platform.v_tensor import VTensorEngine
from core.paths import BASE_DIR, DB_PATH, get_db_connection

LEGACY_BASE_URL = os.environ.get("V2_LEGACY_URL", "http://127.0.0.1:5051")
OTLP_ENDPOINT = os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT", "")

# ── PROMETHEUS QUANT & SYSTEM METRICS ────────────────────────────────────────
REQ_COUNTER = Counter("v2_http_requests_total", "Total HTTP requests", ["path", "status"])
REQ_LATENCY = Histogram(
    "v2_http_request_duration_ms",
    "HTTP request latency in milliseconds",
    ["path"],
    buckets=(0.5, 1, 2, 5, 10, 25, 50, 100, 250, 500, 1000, 5000),
)
CACHE_HIT_COUNTER = Counter("v2_cache_hits_total", "L1/L2 Valkey cache hits")
CACHE_MISS_COUNTER = Counter("v2_cache_misses_total", "L1/L2 Valkey cache misses")
VTENSOR_LATENCY = Histogram("v2_vtensor_compute_ms", "V-Tensor Numba AVX-512 compute ms", buckets=(5, 10, 20, 50, 100, 250, 500))
WS_CLIENTS_GAUGE = Gauge("v2_ws_active_clients", "Active V-Pulse WebSocket subscribers")

# Active authenticated WebSocket clients: socket -> user_id (strict per-tenant isolation)
_ws_clients: Dict[WebSocket, str] = {}
_http_client: Optional[httpx.AsyncClient] = None


async def _ws_fanout(subject: str, envelope: Dict[str, Any]) -> None:
    if not _ws_clients:
        return
    # Enforce strict per-tenant delivery for user-scoped subjects (`user.<uid>.*` or target_user_id)
    target_uid: Optional[str] = None
    if subject.startswith("user."):
        parts = subject.split(".")
        if len(parts) >= 2:
            target_uid = parts[1]
    data_obj = envelope.get("data")
    if not target_uid and isinstance(data_obj, dict) and data_obj.get("target_user_id"):
        target_uid = str(data_obj["target_user_id"])

    msg = json.dumps(envelope, default=str)
    dead = []
    for ws, uid in list(_ws_clients.items()):
        if target_uid and uid != target_uid:
            continue
        try:
            await ws.send_text(msg)
        except Exception:
            dead.append(ws)
    for d in dead:
        _ws_clients.pop(d, None)
    WS_CLIENTS_GAUGE.set(len(_ws_clients))


def _setup_opentelemetry(app: FastAPI) -> None:
    try:
        from opentelemetry import trace
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
        from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

        provider = TracerProvider(resource=Resource.create({"service.name": "vprofitables-v2-hyper-gateway"}))
        if OTLP_ENDPOINT:
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
            provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=f"{OTLP_ENDPOINT.rstrip('/')}/v1/traces")))
        trace.set_tracer_provider(provider)
        FastAPIInstrumentor.instrument_app(app)
    except Exception:
        pass


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _http_client
    await asyncio.to_thread(init_v3_schema, DB_PATH)
    await asyncio.to_thread(init_user_oltp_schema)
    _http_client = httpx.AsyncClient(
        base_url=LEGACY_BASE_URL,
        timeout=httpx.Timeout(60.0, connect=5.0),
        limits=httpx.Limits(max_connections=64, max_keepalive_connections=20),
    )
    # Connect NATS JetStream (or fast in-memory async fallback)
    bus = VPulseEventBus.get()
    mode = await bus.connect()
    bus.subscribe_local("*", _ws_fanout)
    print(f"  [V-HYPER] FastAPI Gateway booting | Cache={VHyperCache.get().stats()['mode']} | Bus={mode}", flush=True)

    # Background non-blocking warmup of shared market read caches ONLY (NEVER global portfolio caches!)
    async def _bg_warm():
        try:
            await asyncio.to_thread(V2DuckDBLakehouse.get().register_views)
            await asyncio.to_thread(VTensorEngine.get().warmup)
            from core.v2_unified_brain import V2UnifiedBrain
            from core.v2_tail_hedge import evaluate_tail_hedge_shield
            c = VHyperCache.get()
            opps = await asyncio.to_thread(
                lambda: V2UnifiedBrain().scan_live_opportunities(limit=18, inv_type="all", risk_pref="balanced", limit_per_desk=6)
            )
            c.set_json("brain_opps_18_6_all_balanced_", opps, ttl_seconds=600)
            c.set_json("tail_hedge", await asyncio.to_thread(evaluate_tail_hedge_shield, DB_PATH), ttl_seconds=300)
            print(f"  [V-HYPER] Warmup complete | V-Tensor AVX-512 ready | {opps.get('count', 0)} shared opps cached!", flush=True)
        except Exception as e:
            print(f"  [V-HYPER] Background warmup notice: {e}", flush=True)

    asyncio.create_task(_bg_warm())
    yield
    if _http_client is not None:
        await _http_client.aclose()


app = FastAPI(
    title="Vprofitables V2 Hyper Gateway",
    version="3.0.0-glass-shield",
    lifespan=lifespan,
)
_env_origins = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()]
_allowed_origins = _env_origins or [
    "http://localhost:5050",
    "http://127.0.0.1:5050",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Preview-Tier", "Idempotency-Key", "X-Sync-Secret"],
)
_setup_opentelemetry(app)

# Mount V3 Multi-User Auth, Glass-Shield Consumer BFF & Voice Co-Pilot routers
app.include_router(v3_auth_router)
app.include_router(v3_consumer_router)
app.include_router(v3_copilot_router)


@app.middleware("http")
async def _metrics_middleware(request: Request, call_next):
    t0 = time.perf_counter()
    resp = await call_next(request)
    dur_ms = (time.perf_counter() - t0) * 1000.0
    p_lbl = request.url.path[:64]
    REQ_COUNTER.labels(path=p_lbl, status=str(resp.status_code)).inc()
    REQ_LATENCY.labels(path=p_lbl).observe(dur_ms)
    resp.headers["X-V2-Engine"] = "V2_HYPER_GATEWAY_2.6"
    resp.headers["X-V2-Latency-Ms"] = f"{dur_ms:.2f}"
    return resp


# ── OBSERVABILITY & PLATFORM HEALTH ──────────────────────────────────────────
@app.get("/metrics")
async def prometheus_metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/api/v2/platform/health")
async def v2_platform_health():
    dk = V2DuckDBLakehouse.get()
    c = VHyperCache.get()
    bus = VPulseEventBus.get()
    contracts_p = LAKE_ROOT / "contracts_report.json"
    lineage_p = LAKE_ROOT / "lineage.json"
    tensor_meta_p = LAKE_ROOT / "gold" / "v_tensor_meta.json"
    return {
        "status": "success",
        "engine_version": "V2_UNIFIED_BRAIN_2.6_HYPER",
        "gateway": "FastAPI Async + Uvicorn + OpenTelemetry + Prometheus",
        "lakehouse": dk.get_health_stats(),
        "cache": c.stats(),
        "event_bus": bus.status(),
        "ws_active_clients": len(_ws_clients),
        "v_tensor": json.loads(tensor_meta_p.read_text(encoding="utf-8")) if tensor_meta_p.exists() else None,
        "data_contracts": json.loads(contracts_p.read_text(encoding="utf-8")) if contracts_p.exists() else None,
        "last_dag_lineage": json.loads(lineage_p.read_text(encoding="utf-8")) if lineage_p.exists() else None,
    }


@app.get("/api/v2/platform/contracts")
async def v2_run_contracts(_admin: AuthenticatedUser = Depends(require_admin)):
    from data_platform.contracts import run_all_data_contracts
    return await asyncio.to_thread(run_all_data_contracts)


@app.get("/api/v2/platform/pipeline/run")
async def v2_run_pipeline(_admin: AuthenticatedUser = Depends(require_admin)):
    from data_platform.pipelines import run_medallion_refresh_dag
    return await asyncio.to_thread(run_medallion_refresh_dag)


# ── V-PULSE AUTHENTICATED MULTI-TENANT WEBSOCKET & ADMIN EVENT PUBLISH ───────
@app.websocket("/ws/v2/stream")
async def ws_v2_stream(ws: WebSocket):
    raw_tok = ws.query_params.get("token") or ws.headers.get("authorization") or ""
    claims = decode_access_token(raw_tok) if raw_tok else None
    uid = (claims.get("user_id") or claims.get("id")) if isinstance(claims, dict) else None
    if not uid:
        await ws.close(code=4401)
        return
    await ws.accept()
    _ws_clients[ws] = str(uid)
    WS_CLIENTS_GAUGE.set(len(_ws_clients))
    try:
        await ws.send_text(json.dumps({
            "subject": "system.connected",
            "ts_ms": int(time.time() * 1000),
            "data": {"engine": "V2_HYPER_2.6", "user_id": str(uid), "bus_mode": VPulseEventBus.get().status()["mode"]},
        }))
        while True:
            msg = await ws.receive_text()
            if msg == "ping":
                await ws.send_text(json.dumps({"subject": "system.pong", "ts_ms": int(time.time() * 1000)}))
    except WebSocketDisconnect:
        pass
    finally:
        _ws_clients.pop(ws, None)
        WS_CLIENTS_GAUGE.set(len(_ws_clients))


@app.post("/api/v2/pulse/publish")
async def v2_pulse_publish(request: Request):
    # Require either verified ADMIN JWT or internal X-Sync-Secret (blocks public event injection!)
    sync_secret = os.environ.get("HF_SYNC_SECRET", "").strip()
    got_secret = (request.headers.get("X-Sync-Secret") or "").strip()
    authorized = bool(sync_secret and got_secret and got_secret == sync_secret)
    if not authorized:
        raw_tok = request.headers.get("Authorization") or ""
        claims = decode_access_token(raw_tok) if raw_tok else None
        role = str((claims or {}).get("role", "")).upper()
        if role != "ADMIN":
            return JSONResponse({"status": "error", "message": "Admin authentication required"}, status_code=403)
    body = await request.json()
    subj = str(body.get("subject", "brain.signal.custom"))
    payload = body.get("data", {})
    return await VPulseEventBus.get().publish(subj, payload)


# ── V2 HYPER-SPEED CACHED BRAIN ENDPOINTS (<2ms ON CACHE HIT!) ───────────────
@app.get("/api/v2/brain/opportunities")
async def v2_opportunities(
    limit: int = 18,
    limit_per_desk: int = 6,
    horizon: str = "all",
    risk: str = "balanced",
    portfolio: str = "",
    refresh: int = 0,
):
    ck = f"brain_opps_{limit}_{limit_per_desk}_{horizon}_{risk}_{portfolio.strip()}"
    cache = VHyperCache.get()
    if not refresh:
        cached = cache.get_json(ck)
        if cached is not None:
            CACHE_HIT_COUNTER.inc()
            return cached
    CACHE_MISS_COUNTER.inc()
    from core.v2_unified_brain import V2UnifiedBrain
    open_port = [x.strip().upper() for x in portfolio.split(",") if x.strip()] if portfolio else []
    out = await asyncio.to_thread(
        lambda: V2UnifiedBrain().scan_live_opportunities(
            limit=limit, inv_type=horizon, risk_pref=risk, open_portfolio_symbols=open_port, limit_per_desk=limit_per_desk
        )
    )
    cache.set_json(ck, out, ttl_seconds=600)
    return out


@app.get("/api/v2/brain/evaluate")
async def v2_evaluate(symbol: str, date: str = "", type: str = "swing", risk: str = "balanced", portfolio: str = ""):
    sym = symbol.upper().strip()
    if not sym:
        return {"status": "error", "message": "Missing symbol parameter"}
    ck = f"brain_eval_{sym}_{date}_{type}_{risk}_{portfolio}"
    cache = VHyperCache.get()
    cached = cache.get_json(ck)
    if cached is not None:
        CACHE_HIT_COUNTER.inc()
        return cached
    CACHE_MISS_COUNTER.inc()
    from core.v2_unified_brain import V2UnifiedBrain
    open_port = [x.strip().upper() for x in portfolio.split(",") if x.strip()] if portfolio else []
    verdict = await asyncio.to_thread(
        lambda: V2UnifiedBrain().evaluate_symbol_live(
            symbol=sym, as_of_date=(date or None), open_portfolio_symbols=open_port, inv_type=type, risk_pref=risk
        )
    )
    res = {"status": "success", "engine": "V2_UNIFIED_BRAIN_2.6", "verdict": verdict}
    cache.set_json(ck, res, ttl_seconds=180)
    return res


@app.get("/api/v2/brain/dossier")
async def v2_dossier(symbol: str, horizon: str = "", risk: str = "balanced"):
    sym = symbol.upper().strip()
    if not sym:
        return {"status": "error", "message": "Missing symbol parameter"}
    ck = f"brain_dossier_{sym}_{horizon}_{risk}"
    cache = VHyperCache.get()
    cached = cache.get_json(ck)
    if cached is not None:
        CACHE_HIT_COUNTER.inc()
        return cached
    CACHE_MISS_COUNTER.inc()
    from core.v2_unified_brain import V2UnifiedBrain
    out = await asyncio.to_thread(lambda: V2UnifiedBrain().build_full_dossier(symbol=sym, horizon=(horizon or None), risk_pref=risk))
    cache.set_json(ck, out, ttl_seconds=300)
    return out


@app.get("/api/v2/brain/dossier_pdf")
async def v2_dossier_pdf(symbol: str, horizon: str = "", risk: str = "balanced"):
    from core.v2_unified_brain import V2UnifiedBrain
    from core.v2_dossier_pdf import render_dossier_pdf_bytes
    sym = symbol.upper().strip()
    dossier = await asyncio.to_thread(lambda: V2UnifiedBrain().build_full_dossier(symbol=sym, horizon=(horizon or None), risk_pref=risk))
    if dossier.get("status") != "success":
        return JSONResponse(dossier, status_code=404)
    pdf_bytes = await asyncio.to_thread(render_dossier_pdf_bytes, dossier)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="Institutional_Research_Dossier_{sym}.pdf"'},
    )


@app.get("/api/v2/brain/fast_backtest")
async def v2_fast_backtest(
    symbol: str = "ALL",
    type: str = "swing",
    start_date: str = "2024-01-01",
    end_date: str = "2026-11-26",
    capital: float = 100000.0,
    slippage_bps: float = 10.0,
    liquid_sweep: int = 1,
):
    """Sub-20ms Numba AVX-512 V-Tensor Backtester + 200-Path Parallel CPCV PBO."""
    eng = VTensorEngine.get()
    res = await asyncio.to_thread(
        eng.run_fast_backtest,
        symbol=symbol,
        inv_type=type,
        start_date=start_date,
        end_date=end_date,
        initial_capital=capital,
        slippage_bps=slippage_bps,
        enable_liquid_sweep=bool(liquid_sweep),
    )
    VTENSOR_LATENCY.observe(res.get("compute_ms", 0.0))
    return {"status": "success", **res}


@app.get("/api/v2/brain/backtest")
async def v2_backtest(
    symbol: str = "ALL",
    type: str = "swing",
    risk: str = "balanced",
    start_date: str = "2024-01-01",
    end_date: str = "",
    capital: float = 100000.0,
    slippage_bps: float = 10.0,
    use_ml_meta: str = "0",
    liquid_sweep: str = "1",
    bear_pod: str = "0",
    mode: str = "full",
):
    end_str = end_date or date.today().isoformat()
    if mode.lower() == "fast":
        return await v2_fast_backtest(symbol, type, start_date, end_str, capital, slippage_bps, 1 if liquid_sweep != "0" else 0)

    ck = f"bt_{symbol}_{type}_{risk}_{start_date}_{end_str}_{capital}_{slippage_bps}_{use_ml_meta}_{liquid_sweep}_{bear_pod}"
    cache = VHyperCache.get()
    cached = cache.get_json(ck)
    if cached is not None:
        CACHE_HIT_COUNTER.inc()
        return cached
    CACHE_MISS_COUNTER.inc()

    from core.v2_unified_brain import V2UnifiedBrain
    sym_f = symbol.upper().strip() or None
    if sym_f in ("ALL", "NIFTY500", "ALL EQUITIES"):
        sym_f = None
    res = await asyncio.to_thread(
        lambda: V2UnifiedBrain().run_backtest(
            symbol=sym_f,
            inv_type=type,
            risk_pref=risk,
            initial_capital=capital,
            start_date=start_date,
            end_date=end_str,
            slippage_bps=slippage_bps,
            use_ml_meta=use_ml_meta.lower() in ("1", "true", "yes"),
            enable_liquid_sweep=liquid_sweep.lower() not in ("0", "false", "no"),
            enable_bear_pod=bear_pod.lower() in ("1", "true", "yes"),
        )
    )
    if "error" in res:
        return {"status": "error", "message": res["error"]}
    eq_curve = res.get("equity_curve", [])
    if len(eq_curve) > 140:
        step = len(eq_curve) / 140.0
        sampled = [eq_curve[int(i * step)] for i in range(140)]
        if eq_curve[-1] not in sampled:
            sampled.append(eq_curve[-1])
        res["equity_curve"] = sampled
    out = {"status": "success", **res}
    cache.set_json(ck, out, ttl_seconds=600)
    return out


@app.get("/api/v2/advisor/portfolio_health")
async def v2_portfolio_health(
    risk: str = "balanced",
    cash: float = 0.0,
    gold: float = 0.0,
    refresh: int = 0,
    user: AuthenticatedUser = Depends(get_current_user),
):
    ck = f"u:{user.id}:portfolio_health_{risk}_{cash}_{gold}"
    cache = VHyperCache.get()
    if not refresh:
        cached = cache.get_json(ck)
        if cached is not None:
            CACHE_HIT_COUNTER.inc()
            return cached
    CACHE_MISS_COUNTER.inc()
    from core.v2_wealth_advisor import build_portfolio_wealth_audit
    out = await asyncio.to_thread(build_portfolio_wealth_audit, risk, cash, gold, DB_PATH, user.id)
    cache.set_json(ck, out, ttl_seconds=180)
    return out


@app.get("/api/v2/brain/tail_hedge")
async def v2_tail_hedge(_admin: AuthenticatedUser = Depends(require_admin)):
    cache = VHyperCache.get()
    cached = cache.get_json("tail_hedge")
    if cached is not None:
        CACHE_HIT_COUNTER.inc()
        return cached
    CACHE_MISS_COUNTER.inc()
    from core.v2_tail_hedge import evaluate_tail_hedge_shield
    out = await asyncio.to_thread(evaluate_tail_hedge_shield, DB_PATH)
    cache.set_json("tail_hedge", out, ttl_seconds=300)
    return out


@app.get("/api/v2/brain/bear_pod")
async def v2_bear_pod(
    portfolio_value: float = 100000.0,
    beta: float = 1.0,
    user: AuthenticatedUser = Depends(get_current_user),
):
    ck = f"u:{user.id}:bear_pod_{portfolio_value}_{beta}"
    cache = VHyperCache.get()
    cached = cache.get_json(ck)
    if cached is not None:
        CACHE_HIT_COUNTER.inc()
        return cached
    CACHE_MISS_COUNTER.inc()
    from core.v2_bear_pod import build_live_bear_pod_playbook
    out = await asyncio.to_thread(build_live_bear_pod_playbook, portfolio_value, beta, DB_PATH)
    cache.set_json(ck, out, ttl_seconds=300)
    return out


@app.get("/api/v2/risk/kill_switch")
async def v2_kill_switch(enabled: str = "", user: AuthenticatedUser = Depends(get_current_user)):
    from core.v2_hrp_optimizer import load_user_risk_settings

    def _toggle():
        req = enabled.strip().lower()
        uconn = get_user_db_connection()
        try:
            cur = load_user_risk_settings(uconn, user_id=user.id)
            new_ks = 1 if req in ("1", "true", "on") else (0 if req in ("0", "false", "off") else (0 if cur.get("kill_switch") else 1))
            now_iso = datetime.now().isoformat(timespec="seconds")
            row_id = uconn.execute(
                "SELECT id FROM risk_settings WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user.id,)
            ).fetchone()
            if row_id:
                rid = row_id["id"] if isinstance(row_id, dict) else row_id[0]
                uconn.execute("UPDATE risk_settings SET kill_switch = ?, updated_at = ? WHERE id = ?", (new_ks, now_iso, rid))
            else:
                uconn.execute(
                    "INSERT INTO risk_settings (user_id, capital, max_risk_pct, max_positions, daily_loss_limit, max_sector_pct, kill_switch, updated_at) "
                    "VALUES (?, 100000, 1.5, 7, 3.0, 30.0, ?, ?)",
                    (user.id, new_ks, now_iso),
                )
            uconn.commit()
            updated = load_user_risk_settings(uconn, user_id=user.id)
        finally:
            uconn.close()

        # Mirror per-user row into legacy SQLite so port 5051 sees consistent state (strictly scoped by user_id)
        try:
            mconn = get_db_connection()
            try:
                mrow = mconn.execute("SELECT id FROM risk_settings WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user.id,)).fetchone()
                if mrow:
                    mconn.execute("UPDATE risk_settings SET kill_switch = ? WHERE id = ?", (new_ks, mrow[0]))
                else:
                    mconn.execute(
                        "INSERT INTO risk_settings (user_id, capital, max_risk_pct, max_positions, daily_loss_limit, max_sector_pct, kill_switch) "
                        "VALUES (?, 100000, 1.5, 7, 3.0, 30.0, ?)",
                        (user.id, new_ks),
                    )
                mconn.commit()
            finally:
                mconn.close()
        except Exception:
            pass
        return bool(new_ks), updated

    ks_bool, updated = await asyncio.to_thread(_toggle)
    # Invalidate ONLY this tenant's cache keys (zero cross-tenant thrashing!)
    VHyperCache.get().invalidate_prefix(f"u:{user.id}:")
    await VPulseEventBus.get().publish(
        f"user.{user.id}.risk.killswitch",
        {"target_user_id": user.id, "kill_switch": ks_bool, "user_risk_settings": updated},
    )
    return {"status": "success", "user_id": user.id, "kill_switch": ks_bool, "user_risk_settings": updated}


# ── MULTI-TENANT NOTIFICATION PREFERENCES & 1-CLICK SIGNED UNSUBSCRIBE ───────
@app.get("/api/v2/notifications/preferences")
async def v2_get_notif_prefs(user: AuthenticatedUser = Depends(get_current_user)):
    def _read():
        c = get_user_db_connection()
        try:
            return get_user_notification_prefs(c, user.id)
        finally:
            c.close()
    return {"status": "success", "preferences": await asyncio.to_thread(_read)}


@app.put("/api/v2/notifications/preferences")
async def v2_update_notif_prefs(request: Request, user: AuthenticatedUser = Depends(get_current_user)):
    body = await request.json()
    def _write():
        c = get_user_db_connection()
        try:
            return update_user_notification_prefs(c, user.id, body)
        finally:
            c.close()
    return {"status": "success", "preferences": await asyncio.to_thread(_write)}


@app.get("/api/v2/notifications/unsubscribe")
async def v2_unsubscribe_one_click(uid: str = "", sig: str = ""):
    if not verify_unsubscribe_token(uid, sig):
        return JSONResponse({"status": "error", "message": "Invalid or expired unsubscribe signature"}, status_code=403)
    def _disable():
        c = get_user_db_connection()
        try:
            return update_user_notification_prefs(c, uid, {"email_enabled": False})
        finally:
            c.close()
    prefs = await asyncio.to_thread(_disable)
    return {
        "status": "success",
        "message": "You have been unsubscribed from Vprofitables emails. You can re-enable anytime in Settings.",
        "preferences": prefs,
    }


@app.post("/api/v2/notifications/dispatch")
async def v2_admin_dispatch_notifs(dry_run: bool = False, _admin: AuthenticatedUser = Depends(require_admin)):
    from core.v2_email_engine import dispatch_scheduled_v2_briefs
    return await asyncio.to_thread(dispatch_scheduled_v2_briefs, "ADMIN_MANUAL", False, None, dry_run)


@app.get("/api/v2/alpha/sync")
async def v2_alpha_sync(_admin: AuthenticatedUser = Depends(require_admin)):
    from core.v2_free_alpha_feeds import sync_all_v2_free_alpha
    from core.v2_concall_rag import sync_filings_guidance_intelligence
    p1 = await asyncio.to_thread(sync_all_v2_free_alpha, DB_PATH)
    p5 = await asyncio.to_thread(sync_filings_guidance_intelligence, DB_PATH)
    VHyperCache.get().invalidate_prefix("brain_opps_")
    await VPulseEventBus.get().publish("nse.catalyst.sync_complete", {"phase1": bool(p1), "rag_rows": p5.get("total_rag_extractions", 0)})
    return {"status": "success", "phase1_free_alpha": p1, "phase5_filings_rag": p5}


@app.post("/api/v2/platform/hf/reload")
async def v2_hf_lakehouse_reload(request: Request):
    """Zero-downtime cloud hot-reload: pulls fresh Silver Parquet & Gold V-Tensor from HF Dataset."""
    expected_secret = os.environ.get("HF_SYNC_SECRET", "").strip()
    if expected_secret:
        got = (request.headers.get("X-Sync-Secret") or request.query_params.get("secret") or "").strip()
        if got != expected_secret:
            return JSONResponse({"status": "error", "message": "Invalid X-Sync-Secret"}, status_code=403)

    t0 = time.perf_counter()
    pull_result: Dict[str, Any] = {"skipped": True}
    if os.environ.get("HF_DATASET_REPO", "").strip():
        from deploy.hf_space.sync_hf_lakehouse import pull_from_hf
        pull_result = await asyncio.to_thread(pull_from_hf, include_sqlite=True)

    views = await asyncio.to_thread(V2DuckDBLakehouse.get().register_views)
    vt_reloaded = False
    try:
        await asyncio.to_thread(VTensorEngine.reload)
        vt_reloaded = True
    except Exception:
        vt_reloaded = False

    cache = VHyperCache.get()
    for pfx in ("brain_opps_", "portfolio_health_", "tail_hedge", "bear_pod_", "market_context"):
        cache.invalidate_prefix(pfx)

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    await VPulseEventBus.get().publish(
        "system.hf_lakehouse_reloaded",
        {"views": len(views), "v_tensor_reloaded": vt_reloaded, "elapsed_ms": elapsed_ms},
    )
    return {
        "status": "success",
        "pull": pull_result,
        "duckdb_views": len(views),
        "v_tensor_reloaded": vt_reloaded,
        "elapsed_ms": elapsed_ms,
    }


# ── SEAMLESS ASYNC REVERSE PROXY FOR ALL LEGACY `/api/*` ROUTES (PORT 5051) ──
@app.api_route("/api/{full_path:path}", methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"], include_in_schema=False)
async def proxy_legacy_api(full_path: str, request: Request):
    # Cache fast read-only V2 market_context in Valkey too!
    if full_path == "v2/market_context" and request.query_params.get("refresh") != "1":
        cached = VHyperCache.get().get_json("market_context")
        if cached is not None:
            CACHE_HIT_COUNTER.inc()
            return JSONResponse(cached)

    assert _http_client is not None
    qs = f"?{request.url.query}" if request.url.query else ""
    body = await request.body()
    headers = {k: v for k, v in request.headers.items() if k.lower() not in ("host", "content-length")}
    try:
        r = await _http_client.request(request.method, f"/api/{full_path}{qs}", content=body, headers=headers)
        if full_path == "v2/market_context" and r.status_code == 200:
            try:
                VHyperCache.get().set_json("market_context", r.json(), ttl_seconds=120)
            except Exception:
                pass
        if full_path in ("portfolio_add", "portfolio_close", "portfolio_modify", "portfolio_partial_exit"):
            claims = decode_access_token(request.headers.get("Authorization") or "")
            uid = (claims.get("user_id") or claims.get("id")) if isinstance(claims, dict) else None
            if uid:
                VHyperCache.get().invalidate_prefix(f"u:{uid}:")
        resp_headers = {k: v for k, v in r.headers.items() if k.lower() not in ("content-encoding", "transfer-encoding", "content-length")}
        return Response(content=r.content, status_code=r.status_code, headers=resp_headers, media_type=r.headers.get("content-type"))
    except Exception as e:
        return JSONResponse({"status": "error", "message": f"Legacy backend bridge unavailable ({e})"}, status_code=503)


# ── SERVE BUILT REACT PWA DIRECTLY ON PORT 5050 (GOOGLE OAUTH READY!) ────────
_FRONTEND_DIST = Path(BASE_DIR) / "frontend" / "dist"


@app.get("/{full_path:path}", include_in_schema=False)
async def serve_pwa_spa(full_path: str):
    if full_path.startswith(("api/", "ws/", "docs", "openapi.json", "redoc", "metrics")):
        return JSONResponse({"detail": "Not Found"}, status_code=404)
    if _FRONTEND_DIST.exists():
        candidate = (_FRONTEND_DIST / full_path).resolve()
        try:
            candidate.relative_to(_FRONTEND_DIST.resolve())
            if full_path and candidate.is_file():
                return FileResponse(candidate)
        except ValueError:
            pass
        index_html = _FRONTEND_DIST / "index.html"
        if index_html.is_file():
            return FileResponse(index_html)
    return JSONResponse(
        {"status": "ok", "message": "VPROFITABLES V2-Hyper API Gateway running. Build frontend/dist to serve PWA on port 5050."}
    )
