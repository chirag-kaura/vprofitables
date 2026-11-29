"""
deploy/render/cloud_lite_server.py — Ultra-Lean Cloud-Lite FastAPI Server (<140 MB RAM)
=======================================================================================
Purpose-built for Render Free Web Services (512 MB RAM, 0 Credit Card, 0 Debit Card, 750 hrs/mo).
- Pulls ONLY `cloud_snapshots.json.gz` (~1 MB) + `daily_prices.parquet` (~81 MB) from your
  Private HuggingFace Dataset (`HF_DATASET_REPO`).
- Serves the compiled Code-Split React SPA (`/app/static_ui`) + all V2.6 Brain & Dashboard APIs
  + V-Pulse WebSockets (`/ws/v2/stream`) in ONE lightweight Python process (~95–135 MB RAM).
- Zero-downtime hot-reload via `POST /api/v2/platform/hf/reload` after every 08:45/15:45/21:00 IST
  GitHub Actions or Windows Task sync.
"""

import asyncio
import base64
import gzip
import json
import os
import secrets
import threading
import time
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import duckdb
from fastapi import FastAPI, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("V2_CLOUD_DATA_DIR", str(BASE_DIR / "data_lake")))
STATIC_UI_DIR = Path(os.environ.get("V2_STATIC_UI_DIR", str(BASE_DIR / "static_ui")))
if not STATIC_UI_DIR.exists() and (BASE_DIR / "frontend" / "dist").exists():
    STATIC_UI_DIR = BASE_DIR / "frontend" / "dist"

SNAPSHOT_PATH = DATA_DIR / "gold" / "cloud_snapshots.json.gz"
DAILY_PARQUET = DATA_DIR / "silver" / "daily_prices.parquet"
USER_STATE_PATH = DATA_DIR / "gold" / "cloud_user_state.json"


class _CloudLiteState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.snap: Dict[str, Any] = {}
        self.loaded_at: str = ""
        self.duck: Optional[duckdb.DuckDBPyConnection] = None
        self.positions: List[Dict[str, Any]] = []
        self.risk_settings: Dict[str, Any] = {
            "capital": 100000.0,
            "max_risk_pct": 1.5,
            "max_positions": 7,
            "daily_loss_limit": 3.0,
            "max_sector_pct": 30.0,
            "kill_switch": 0,
        }
        self.ws_clients: Set[WebSocket] = set()

    def pull_from_hf(self, include_parquet: bool = False) -> Dict[str, Any]:
        repo_id = os.environ.get("HF_DATASET_REPO", "").strip()
        token = os.environ.get("HF_TOKEN", "").strip() or None
        if not repo_id:
            return {"ok": False, "skipped": True, "reason": "HF_DATASET_REPO not set"}

        t0 = time.perf_counter()
        from huggingface_hub import hf_hub_download

        (DATA_DIR / "gold").mkdir(parents=True, exist_ok=True)
        (DATA_DIR / "silver").mkdir(parents=True, exist_ok=True)
        pulled = []
        try:
            hf_hub_download(
                repo_id=repo_id,
                repo_type="dataset",
                filename="data_lake/gold/cloud_snapshots.json.gz",
                token=token,
                local_dir=str(BASE_DIR),
            )
            pulled.append("cloud_snapshots.json.gz")
        except Exception as e:
            return {"ok": False, "error": f"snapshot download failed: {e}"}

        if include_parquet:
            for fn in ("data_lake/silver/daily_prices.parquet", "data_lake/silver/instruments.parquet"):
                try:
                    hf_hub_download(
                        repo_id=repo_id,
                        repo_type="dataset",
                        filename=fn,
                        token=token,
                        local_dir=str(BASE_DIR),
                    )
                    pulled.append(Path(fn).name)
                except Exception:
                    pass

        return {"ok": True, "repo_id": repo_id, "pulled": pulled, "elapsed_sec": round(time.perf_counter() - t0, 2)}

    def load_snapshot(self) -> bool:
        if not SNAPSHOT_PATH.exists():
            return False
        with gzip.open(SNAPSHOT_PATH, "rb") as gz:
            data = json.loads(gz.read().decode("utf-8"))
        with self.lock:
            self.snap = data
            self.loaded_at = datetime.now().isoformat(timespec="seconds")
            if not self.positions:
                self.positions = list(data.get("portfolio_positions", []))
            if data.get("risk_settings"):
                self.risk_settings = dict(data["risk_settings"])
            if USER_STATE_PATH.exists():
                try:
                    st = json.loads(USER_STATE_PATH.read_text(encoding="utf-8"))
                    if isinstance(st.get("positions"), list):
                        self.positions = st["positions"]
                    if isinstance(st.get("risk_settings"), dict):
                        self.risk_settings.update(st["risk_settings"])
                except Exception:
                    pass
        self._init_duckdb()
        return True

    def _init_duckdb(self) -> None:
        with self.lock:
            if self.duck is None:
                self.duck = duckdb.connect(":memory:")
                self.duck.execute("PRAGMA threads=2;")
                self.duck.execute("PRAGMA memory_limit='128MB';")
            if DAILY_PARQUET.exists():
                pq = DAILY_PARQUET.resolve().as_posix()
                self.duck.execute(f"CREATE OR REPLACE VIEW daily_prices AS SELECT * FROM read_parquet('{pq}')")

    def save_user_state(self) -> None:
        try:
            USER_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
            USER_STATE_PATH.write_text(
                json.dumps({"positions": self.positions, "risk_settings": self.risk_settings}, default=str),
                encoding="utf-8",
            )
        except Exception:
            pass

    def query_candles(self, symbol: str, limit: int = 250) -> List[Dict[str, Any]]:
        sym = symbol.upper().strip()
        with self.lock:
            if self.duck is None or not DAILY_PARQUET.exists():
                return []
            rows = self.duck.execute(
                """
                SELECT trade_date, open, high, low, close, volume
                FROM daily_prices
                WHERE symbol = ? AND close IS NOT NULL
                ORDER BY trade_date DESC
                LIMIT ?
                """,
                [sym, int(max(10, min(limit, 1500)))],
            ).fetchall()
        rows.reverse()
        return [
            {
                "time": str(r[0]),
                "date": str(r[0]),
                "open": float(r[1] or r[4]),
                "high": float(r[2] or r[4]),
                "low": float(r[3] or r[4]),
                "close": float(r[4]),
                "volume": int(r[5] or 0),
            }
            for r in rows
        ]

    async def broadcast(self, subject: str, data: Dict[str, Any]) -> None:
        if not self.ws_clients:
            return
        msg = json.dumps({"subject": subject, "ts_ms": int(time.time() * 1000), "data": data}, default=str)
        dead = []
        for ws in list(self.ws_clients):
            try:
                await ws.send_text(msg)
            except Exception:
                dead.append(ws)
        for d in dead:
            self.ws_clients.discard(d)


STATE = _CloudLiteState()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Boot cleanly: load local snapshot if present, else pull compact snapshot from Private HF Dataset
    if not SNAPSHOT_PATH.exists() and os.environ.get("HF_DATASET_REPO"):
        print("[CLOUD-LITE] Pulling compact Gold Snapshots & Silver Prices from HF Dataset...", flush=True)
        res = await asyncio.to_thread(STATE.pull_from_hf, True)
        print(f"[CLOUD-LITE] Pull result: {res}", flush=True)
    ok = await asyncio.to_thread(STATE.load_snapshot)
    print(f"[CLOUD-LITE] Boot complete | snapshot_loaded={ok} | static_ui={STATIC_UI_DIR.exists()}", flush=True)

    # Background fetch of daily_prices.parquet if snapshot existed but parquet wasn't pulled yet
    if not DAILY_PARQUET.exists() and os.environ.get("HF_DATASET_REPO"):
        async def _bg_pq():
            await asyncio.to_thread(STATE.pull_from_hf, True)
            await asyncio.to_thread(STATE._init_duckdb)
        asyncio.create_task(_bg_pq())
    yield


app = FastAPI(title="Vprofitables V2-Hyper Cloud-Lite", version="2.6.0-cloud-lite", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def _optional_basic_auth(request: Request, call_next):
    pwd = os.environ.get("V2_ACCESS_PASSWORD", "").strip()
    if pwd and request.url.path not in ("/api/v2/platform/health", "/api/v2/platform/hf/reload", "/health"):
        auth = request.headers.get("Authorization", "")
        ok = False
        if auth.startswith("Basic "):
            try:
                decoded = base64.b64decode(auth[6:]).decode("utf-8", errors="ignore")
                _, got_pw = decoded.split(":", 1)
                ok = secrets.compare_digest(got_pw, pwd)
            except Exception:
                ok = False
        if not ok:
            return Response(
                content="Authentication required for Vprofitables V2-Hyper",
                status_code=401,
                headers={"WWW-Authenticate": 'Basic realm="Vprofitables V2-Hyper"'},
            )
    t0 = time.perf_counter()
    resp = await call_next(request)
    resp.headers["X-V2-Engine"] = "V2_CLOUD_LITE_512MB"
    resp.headers["X-V2-Latency-Ms"] = f"{(time.perf_counter() - t0) * 1000.0:.2f}"
    return resp


# ── HEALTH, HOT-RELOAD & WEBSOCKETS ──────────────────────────────────────────
@app.get("/health")
@app.get("/api/v2/platform/health")
async def platform_health():
    s = STATE.snap
    return {
        "status": "success",
        "engine_version": "V2_UNIFIED_BRAIN_2.6_CLOUD_LITE",
        "runtime_profile": "render_free_512mb",
        "snapshot_generated_at": s.get("generated_at", ""),
        "snapshot_loaded_at": STATE.loaded_at,
        "daily_parquet_ready": DAILY_PARQUET.exists(),
        "opportunities_cached": len((s.get("v2_opportunities") or {}).get("opportunities", [])),
        "symbols_cached": len(s.get("price_map", {})),
        "ws_active_clients": len(STATE.ws_clients),
        "v_tensor": (s.get("platform_meta") or {}).get("v_tensor"),
        "data_contracts": (s.get("platform_meta") or {}).get("data_contracts"),
    }


@app.post("/api/v2/platform/hf/reload")
async def hf_reload(request: Request):
    expected = os.environ.get("HF_SYNC_SECRET", "").strip()
    if expected:
        got = (request.headers.get("X-Sync-Secret") or request.query_params.get("secret") or "").strip()
        if not secrets.compare_digest(got, expected):
            return JSONResponse({"status": "error", "message": "Invalid X-Sync-Secret"}, status_code=403)
    res = await asyncio.to_thread(STATE.pull_from_hf, True)
    ok = await asyncio.to_thread(STATE.load_snapshot)
    await STATE.broadcast("system.cloud_snapshot_reloaded", {"ok": ok, "generated_at": STATE.snap.get("generated_at", "")})
    return {"status": "success" if ok else "degraded", "pull": res, "generated_at": STATE.snap.get("generated_at", "")}


@app.websocket("/ws/v2/stream")
async def ws_stream(ws: WebSocket):
    await ws.accept()
    STATE.ws_clients.add(ws)
    try:
        await ws.send_text(json.dumps({
            "subject": "system.connected",
            "ts_ms": int(time.time() * 1000),
            "data": {"engine": "V2_CLOUD_LITE_2.6", "snapshot_at": STATE.snap.get("generated_at", "")},
        }))
        while True:
            msg = await ws.receive_text()
            if msg == "ping":
                await ws.send_text(json.dumps({"subject": "system.pong", "ts_ms": int(time.time() * 1000)}))
    except WebSocketDisconnect:
        pass
    finally:
        STATE.ws_clients.discard(ws)


# ── CORE V2.6 AUTONOMOUS BRAIN ENDPOINTS (<5ms FROM GOLD SNAPSHOTS) ──────────
@app.get("/api/v2/brain/opportunities")
async def v2_opportunities(horizon: str = "all", limit: int = 18):
    by_h = STATE.snap.get("v2_opportunities_by_horizon") or {}
    h = (horizon or "all").lower().strip()
    base = by_h.get(h) or STATE.snap.get("v2_opportunities") or {"status": "ok", "opportunities": [], "count": 0}
    opps = list(base.get("opportunities", []))[:limit]
    return {**base, "opportunities": opps, "count": len(opps)}


@app.get("/api/v2/brain/evaluate")
@app.get("/api/v2/brain/dossier")
async def v2_evaluate(symbol: str = "NIFTY50"):
    sym = symbol.upper().strip()
    ev = (STATE.snap.get("v2_evaluations") or {}).get(sym)
    if ev:
        return {"status": "success", "symbol": sym, "evaluation": ev, **ev}
    px = (STATE.snap.get("price_map") or {}).get(sym, {})
    fn = (STATE.snap.get("fundamentals_map") or {}).get(sym, {})
    return {
        "status": "success",
        "symbol": sym,
        "price": px.get("close", 0),
        "change_pct": px.get("change_pct", 0),
        "fundamentals": fn,
        "note": "Served from V2 Cloud-Lite snapshot",
    }


@app.get("/api/v2/brain/candles")
@app.get("/api/price_history")
async def v2_candles(symbol: str = "NIFTY50", limit: int = 250, days: int = 250):
    n = max(limit, days)
    bars = await asyncio.to_thread(STATE.query_candles, symbol, n)
    return {"status": "success", "symbol": symbol.upper(), "candles": bars, "history": bars, "count": len(bars)}


@app.get("/api/v2/brain/backtest")
@app.get("/api/v2/brain/fast_backtest")
async def v2_backtest(type: str = "swing", horizon: str = "swing", inv_type: str = ""):
    h = (inv_type or horizon or type or "swing").lower().strip()
    key = "swing" if h.startswith("swing") else ("short" if h.startswith(("short", "pos")) else "long")
    bms = STATE.snap.get("v2_backtest_benchmarks") or {}
    return bms.get(key) or bms.get("swing") or {"status": "ok", "engine_version": "V2_CLOUD_LITE_SNAPSHOT"}


@app.get("/api/v2/advisor/portfolio_health")
async def v2_portfolio_health():
    ph = dict(STATE.snap.get("v2_portfolio_health") or {"status": "ok"})
    ph["user_risk_settings"] = STATE.risk_settings
    return ph


@app.get("/api/v2/brain/tail_hedge")
async def v2_tail_hedge():
    return STATE.snap.get("v2_tail_hedge") or {"status": "ok"}


@app.get("/api/v2/brain/bear_pod")
async def v2_bear_pod():
    return STATE.snap.get("v2_bear_pod") or {"status": "ok"}


@app.get("/api/v2/market_context")
async def v2_market_context():
    return STATE.snap.get("v2_market_context") or {"status": "ok"}


@app.get("/api/v2/risk/kill_switch")
async def v2_kill_switch(enabled: str = ""):
    req = enabled.strip().lower()
    cur = bool(STATE.risk_settings.get("kill_switch"))
    new_ks = True if req in ("1", "true", "on") else (False if req in ("0", "false", "off") else (not cur))
    STATE.risk_settings["kill_switch"] = 1 if new_ks else 0
    STATE.save_user_state()
    await STATE.broadcast("risk.killswitch", {"kill_switch": new_ks, "user_risk_settings": STATE.risk_settings})
    return {"status": "success", "kill_switch": new_ks, "user_risk_settings": STATE.risk_settings}


@app.get("/api/v2/alpha/sync")
async def v2_alpha_sync():
    # In Cloud-Lite mode, pull the freshest Gold Snapshot from Private HF Dataset
    res = await asyncio.to_thread(STATE.pull_from_hf, False)
    ok = await asyncio.to_thread(STATE.load_snapshot)
    return {"status": "success" if ok else "ok", "mode": "cloud_lite_hf_refresh", "pull": res}


# ── MARKET OVERVIEW, DEALS, INSTITUTIONAL, PORTFOLIO & SCANNER ENDPOINTS ────
@app.get("/api/overview_data")
@app.get("/api/dashboard")
@app.get("/api/dashboard_home_data")
@app.get("/api/market_brain_digest")
async def dashboard_bundle():
    return {
        "status": "ok",
        "generated_at": STATE.snap.get("generated_at", ""),
        "market_context": STATE.snap.get("v2_market_context", {}),
        "ticker": STATE.snap.get("ticker", {}),
        "market_movers": STATE.snap.get("market_movers", {}),
        "sector_relay": STATE.snap.get("sector_relay", {}),
        "opportunities": (STATE.snap.get("v2_opportunities") or {}).get("opportunities", []),
        "institutional": STATE.snap.get("institutional", {}),
    }


@app.get("/api/ticker")
async def api_ticker():
    return STATE.snap.get("ticker") or {"status": "ok", "items": []}


@app.get("/api/market_movers")
async def api_movers():
    return STATE.snap.get("market_movers") or {"status": "ok", "gainers": [], "losers": []}


@app.get("/api/sector_relay")
async def api_sector_relay():
    return STATE.snap.get("sector_relay") or {"status": "ok", "sectors": []}


@app.get("/api/all_symbols")
async def api_all_symbols():
    syms = STATE.snap.get("all_symbols") or []
    return {"status": "ok", "symbols": syms, "count": len(syms)}


@app.get("/api/price")
async def api_price(symbol: str = ""):
    pm = STATE.snap.get("price_map") or {}
    if symbol:
        s = symbol.upper().strip()
        return {"status": "ok", "symbol": s, "data": pm.get(s, {}), **(pm.get(s, {}))}
    return {"status": "ok", "prices": pm}


@app.get("/api/smart_deals_radar")
async def api_smart_deals():
    return STATE.snap.get("smart_deals_radar") or {"status": "ok", "bulk_deals": [], "insider_pit": []}


@app.get("/api/institutional")
async def api_institutional():
    return STATE.snap.get("institutional") or {"status": "ok", "fii_dii": [], "nsdl_sector_fpi": []}


@app.get("/api/external_sentiment")
async def api_external_sentiment():
    return STATE.snap.get("external_sentiment") or {"status": "ok", "news": []}


@app.get("/api/fundamentals")
async def api_fundamentals(symbol: str = ""):
    fm = STATE.snap.get("fundamentals_map") or {}
    if symbol:
        return {"status": "ok", "symbol": symbol.upper(), "data": fm.get(symbol.upper(), {})}
    return {"status": "ok", "fundamentals": fm}


@app.get("/api/scanner")
async def api_scanner():
    opps = (STATE.snap.get("v2_opportunities") or {}).get("opportunities", [])
    return {"status": "ok", "results": opps, "count": len(opps)}


@app.get("/api/portfolio")
@app.get("/api/portfolio_get")
async def api_portfolio_get():
    pm = STATE.snap.get("price_map") or {}
    enriched = []
    for p in STATE.positions:
        sym = str(p.get("symbol", "")).upper()
        ltp = float((pm.get(sym) or {}).get("close") or p.get("entry_price") or 0)
        ep = float(p.get("entry_price") or ltp or 0)
        qty = float(p.get("quantity") or p.get("qty") or 0)
        pnl = round((ltp - ep) * qty, 2)
        enriched.append({**p, "current_price": ltp, "ltp": ltp, "pnl": pnl})
    return {"status": "ok", "positions": enriched, "risk_settings": STATE.risk_settings}


@app.post("/api/portfolio_add")
async def api_portfolio_add(request: Request):
    body = await request.json()
    next_id = max([int(p.get("id", 0)) for p in STATE.positions], default=0) + 1
    pos = {
        "id": next_id,
        "symbol": str(body.get("symbol", "")).upper().strip(),
        "entry_price": float(body.get("entry_price") or body.get("price") or 0),
        "quantity": float(body.get("quantity") or body.get("qty") or 1),
        "status": "OPEN",
        "entry_date": body.get("entry_date") or datetime.now().strftime("%Y-%m-%d"),
        **body,
    }
    STATE.positions.insert(0, pos)
    STATE.save_user_state()
    return {"status": "success", "position": pos}


@app.post("/api/portfolio_close")
@app.post("/api/portfolio_modify")
@app.post("/api/portfolio_partial_exit")
async def api_portfolio_mutate(request: Request):
    body = await request.json()
    pid = body.get("id")
    sym = str(body.get("symbol", "")).upper().strip()
    for p in STATE.positions:
        if (pid is not None and str(p.get("id")) == str(pid)) or (sym and str(p.get("symbol", "")).upper() == sym):
            if request.url.path.endswith("portfolio_close"):
                p["status"] = "CLOSED"
                p["exit_price"] = float(body.get("exit_price") or p.get("entry_price") or 0)
            else:
                p.update({k: v for k, v in body.items() if k != "id"})
            break
    STATE.save_user_state()
    return {"status": "success", "positions": STATE.positions}


@app.api_route("/api/{rest:path}", methods=["GET", "POST"])
async def fallback_api(rest: str):
    return JSONResponse({"status": "ok", "mode": "cloud_lite", "endpoint": f"/api/{rest}", "data": []})


# ── SERVE COMPILED CODE-SPLIT REACT SPA ──────────────────────────────────────
if STATIC_UI_DIR.exists():
    assets_dir = STATIC_UI_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str):
        candidate = STATIC_UI_DIR / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(STATIC_UI_DIR / "index.html"))
