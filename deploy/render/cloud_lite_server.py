"""
deploy/render/cloud_lite_server.py — Multi-Tenant Cloud-Lite FastAPI Server (<150 MB RAM)
=========================================================================================
Purpose-built for Render Free Web Services (512 MB RAM, Zero Credit/Debit Card):
  - Shared Market Lakehouse (read-only): Pulls ONLY `cloud_snapshots.json.gz` (~150 KB, zero PII)
    + `daily_prices.parquet` (~81 MB) from Private HuggingFace Dataset (`HF_DATASET_REPO`).
  - Isolated User OLTP Store: Uses PostgreSQL (`DATABASE_URL`, e.g. free Neon/Supabase) or
    local `app_users.db` via `core/user_store.py` so every user has isolated portfolios,
    risk_settings, kill-switch, and notification preferences that survive restarts.
  - Strict JWT Auth & Tenant Isolation: Every portfolio, wealth audit, kill-switch, preference,
    and WebSocket route requires a valid JWT and isolates 100% of reads/writes by `user.id`.
"""

import asyncio
import base64
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import gzip
import json
import os
from pathlib import Path
import secrets
import threading
import time
from typing import Any, Dict, List, Optional
import uuid

import duckdb
from fastapi import Depends, FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from core.auth import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
    verify_unsubscribe_token,
)
from core.user_store import (
    _row_to_dict,
    get_user_db_connection,
    get_user_notification_prefs,
    init_user_oltp_schema,
    is_postgres_enabled,
    update_user_notification_prefs,
)

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get("V2_CLOUD_DATA_DIR", str(BASE_DIR / "data_lake")))
STATIC_UI_DIR = Path(os.environ.get("V2_STATIC_UI_DIR", str(BASE_DIR / "static_ui")))
if not STATIC_UI_DIR.exists() and (BASE_DIR / "frontend" / "dist").exists():
    STATIC_UI_DIR = BASE_DIR / "frontend" / "dist"

SNAPSHOT_PATH = DATA_DIR / "gold" / "cloud_snapshots.json.gz"
DAILY_PARQUET = DATA_DIR / "silver" / "daily_prices.parquet"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _user_db():
    return get_user_db_connection()


def _ensure_primary_portfolio(conn, user_id: str) -> str:
    row = conn.execute(
        "SELECT id FROM portfolios WHERE user_id = ? ORDER BY created_at ASC LIMIT 1", (user_id,)
    ).fetchone()
    if row:
        return str(_row_to_dict(row).get("id"))
    pf_id = str(uuid.uuid4())
    conn.execute(
        "INSERT INTO portfolios (id, user_id, name, created_at) VALUES (?, ?, 'Primary', ?)",
        (pf_id, user_id, _utc_now()),
    )
    conn.commit()
    return pf_id


def _get_user_risk(conn, user_id: str) -> Dict[str, Any]:
    row = conn.execute(
        "SELECT capital, max_risk_pct, max_positions, daily_loss_limit, max_sector_pct, kill_switch "
        "FROM risk_settings WHERE user_id = ? ORDER BY id DESC LIMIT 1",
        (user_id,),
    ).fetchone()
    if row:
        d = _row_to_dict(row)
        return {
            "capital": float(d.get("capital") or 100000.0),
            "max_risk_pct": float(d.get("max_risk_pct") or 1.5),
            "max_positions": int(d.get("max_positions") or 7),
            "daily_loss_limit": float(d.get("daily_loss_limit") or 3.0),
            "max_sector_pct": float(d.get("max_sector_pct") or 30.0),
            "kill_switch": bool(d.get("kill_switch")),
        }
    return {
        "capital": 100000.0,
        "max_risk_pct": 1.5,
        "max_positions": 7,
        "daily_loss_limit": 3.0,
        "max_sector_pct": 30.0,
        "kill_switch": False,
    }


def require_user(request: Request) -> Dict[str, Any]:
    raw_tok = request.headers.get("Authorization") or ""
    if not raw_tok and request.query_params.get("token"):
        raw_tok = "Bearer " + request.query_params["token"]
    claims = decode_access_token(raw_tok) if raw_tok else None
    uid = (claims.get("user_id") or claims.get("id")) if isinstance(claims, dict) else None
    if not uid:
        raise HTTPException(status_code=401, detail="Authentication required")
    conn = _user_db()
    try:
        row = conn.execute(
            "SELECT id, email, display_name, role, auth_method FROM users WHERE id = ?", (uid,)
        ).fetchone()
        if not row:
            raise HTTPException(status_code=401, detail="User account not found")
        u = _row_to_dict(row)
        u["role"] = str(u.get("role") or "FREE").upper()
        if u["role"] == "USER":
            u["role"] = "FREE"
        return u
    finally:
        conn.close()


class _CloudLiteState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.snap: Dict[str, Any] = {}
        self.loaded_at: str = ""
        self.duck: Optional[duckdb.DuckDBPyConnection] = None
        # Authenticated sockets mapped strictly to user_id
        self.ws_clients: Dict[WebSocket, str] = {}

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

    async def broadcast(self, subject: str, data: Dict[str, Any], target_user_id: Optional[str] = None) -> None:
        if not self.ws_clients:
            return
        msg = json.dumps({"subject": subject, "ts_ms": int(time.time() * 1000), "data": data}, default=str)
        dead = []
        for ws, uid in list(self.ws_clients.items()):
            if target_user_id and uid != target_user_id:
                continue
            try:
                await ws.send_text(msg)
            except Exception:
                dead.append(ws)
        for d in dead:
            self.ws_clients.pop(d, None)


STATE = _CloudLiteState()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await asyncio.to_thread(init_user_oltp_schema)
    if not SNAPSHOT_PATH.exists() and os.environ.get("HF_DATASET_REPO"):
        res = await asyncio.to_thread(STATE.pull_from_hf, True)
        print(f"[CLOUD-LITE] Initial HF pull: {res}", flush=True)
    ok = await asyncio.to_thread(STATE.load_snapshot)
    print(
        f"[CLOUD-LITE] Multi-tenant boot complete | snapshot={ok} | user_oltp={'postgres' if is_postgres_enabled() else 'sqlite'}",
        flush=True,
    )
    if not DAILY_PARQUET.exists() and os.environ.get("HF_DATASET_REPO"):
        async def _bg_pq():
            await asyncio.to_thread(STATE.pull_from_hf, True)
            await asyncio.to_thread(STATE._init_duckdb)
        asyncio.create_task(_bg_pq())
    yield


app = FastAPI(title="Vprofitables V2-Hyper Multi-Tenant Cloud-Lite", version="2.6.1-cloud-lite", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def _optional_gate_and_metrics(request: Request, call_next):
    pwd = os.environ.get("V2_ACCESS_PASSWORD", "").strip()
    exempt = ("/api/v2/platform/health", "/api/v2/platform/hf/reload", "/api/v2/notifications/unsubscribe", "/health")
    if pwd and request.url.path not in exempt:
        auth = request.headers.get("Authorization", "")
        ok = auth.startswith("Bearer ")
        if not ok and auth.startswith("Basic "):
            try:
                _, got_pw = base64.b64decode(auth[6:]).decode("utf-8", errors="ignore").split(":", 1)
                ok = secrets.compare_digest(got_pw, pwd)
            except Exception:
                ok = False
        if not ok:
            return Response(
                content="Authentication required",
                status_code=401,
                headers={"WWW-Authenticate": 'Basic realm="Vprofitables V2-Hyper"'},
            )
    t0 = time.perf_counter()
    resp = await call_next(request)
    resp.headers["X-V2-Engine"] = "V2_CLOUD_LITE_MULTI_TENANT"
    resp.headers["X-V2-Latency-Ms"] = f"{(time.perf_counter() - t0) * 1000.0:.2f}"
    return resp


# ── MULTI-TENANT JWT AUTH ROUTES ─────────────────────────────────────────────
@app.post("/api/auth/register")
@app.post("/api/v2/auth/signup")
@app.post("/api/v3/auth/signup")
async def cloud_signup(request: Request):
    body = await request.json()
    email = str(body.get("email", "")).strip().lower()
    password = str(body.get("password", ""))
    display_name = str(body.get("display_name") or email.split("@")[0]).strip()
    if "@" not in email or len(password) < 8:
        raise HTTPException(status_code=400, detail="Valid email and password (>=8 chars) required")

    def _create():
        conn = _user_db()
        try:
            exists = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
            if exists:
                raise HTTPException(status_code=409, detail="Email already registered")
            uid = str(uuid.uuid4())
            now = _utc_now()
            conn.execute(
                "INSERT INTO users (id, email, password_hash, display_name, auth_method, created_at, role) "
                "VALUES (?, ?, ?, ?, 'password', ?, 'FREE')",
                (uid, email, hash_password(password), display_name, now),
            )
            _ensure_primary_portfolio(conn, uid)
            conn.execute(
                "INSERT INTO risk_settings (user_id, capital, max_risk_pct, max_positions, daily_loss_limit, max_sector_pct, kill_switch, updated_at) "
                "VALUES (?, 100000, 1.5, 7, 3.0, 30.0, 0, ?)",
                (uid, now),
            )
            get_user_notification_prefs(conn, uid)
            conn.commit()
            return {"id": uid, "email": email, "display_name": display_name, "role": "FREE"}
        finally:
            conn.close()

    u = await asyncio.to_thread(_create)
    token = create_access_token(u["id"], u["email"], u["role"])
    return {"status": "success", "token": token, "access_token": token, "user": u}


@app.post("/api/auth/login")
@app.post("/api/v2/auth/login")
@app.post("/api/v3/auth/login")
async def cloud_login(request: Request):
    body = await request.json()
    email = str(body.get("email") or body.get("username") or "").strip().lower()
    password = str(body.get("password") or "")
    def _auth():
        conn = _user_db()
        try:
            row = conn.execute(
                "SELECT id, email, password_hash, display_name, role FROM users WHERE LOWER(email) = ?", (email,)
            ).fetchone()
            if not row:
                return None
            u = _row_to_dict(row)
            if not u.get("password_hash") or not verify_password(password, str(u["password_hash"])):
                return None
            role = str(u.get("role") or "FREE").upper()
            if role == "USER":
                role = "FREE"
            return {"id": u["id"], "email": u["email"], "display_name": u.get("display_name") or email.split("@")[0], "role": role}
        finally:
            conn.close()

    u = await asyncio.to_thread(_auth)
    if not u:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    token = create_access_token(u["id"], u["email"], u["role"])
    return {"status": "success", "token": token, "access_token": token, "user": u}


@app.get("/api/auth/me")
@app.get("/api/v2/auth/me")
@app.get("/api/v3/auth/me")
async def cloud_me(user: Dict[str, Any] = Depends(require_user)):
    return {"status": "success", "user": user}


# ── HEALTH, HOT-RELOAD, UNSUBSCRIBE & AUTHENTICATED WEBSOCKETS ───────────────
@app.get("/health")
@app.get("/api/v2/platform/health")
async def platform_health():
    s = STATE.snap
    return {
        "status": "success",
        "engine_version": "V2_UNIFIED_BRAIN_2.6_CLOUD_LITE",
        "multi_tenant": True,
        "user_oltp_backend": "postgresql" if is_postgres_enabled() else "sqlite_isolated",
        "snapshot_generated_at": s.get("generated_at", ""),
        "snapshot_loaded_at": STATE.loaded_at,
        "daily_parquet_ready": DAILY_PARQUET.exists(),
        "opportunities_cached": len((s.get("v2_opportunities") or {}).get("opportunities", [])),
        "symbols_cached": len(s.get("price_map", {})),
        "ws_active_clients": len(STATE.ws_clients),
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


@app.get("/api/v2/notifications/preferences")
async def cloud_get_notif_prefs(user: Dict[str, Any] = Depends(require_user)):
    def _read():
        c = _user_db()
        try:
            return get_user_notification_prefs(c, user["id"])
        finally:
            c.close()
    return {"status": "success", "preferences": await asyncio.to_thread(_read)}


@app.put("/api/v2/notifications/preferences")
async def cloud_put_notif_prefs(request: Request, user: Dict[str, Any] = Depends(require_user)):
    body = await request.json()
    def _write():
        c = _user_db()
        try:
            return update_user_notification_prefs(c, user["id"], body)
        finally:
            c.close()
    return {"status": "success", "preferences": await asyncio.to_thread(_write)}


@app.get("/api/v2/notifications/unsubscribe")
async def cloud_unsubscribe(uid: str = "", sig: str = ""):
    if not verify_unsubscribe_token(uid, sig):
        return JSONResponse({"status": "error", "message": "Invalid unsubscribe signature"}, status_code=403)
    def _unsub():
        c = _user_db()
        try:
            return update_user_notification_prefs(c, uid, {"email_enabled": False})
        finally:
            c.close()
    prefs = await asyncio.to_thread(_unsub)
    return {"status": "success", "message": "Unsubscribed cleanly.", "preferences": prefs}


@app.websocket("/ws/v2/stream")
async def ws_stream(ws: WebSocket):
    raw_tok = ws.query_params.get("token") or ws.headers.get("authorization") or ""
    claims = decode_access_token(raw_tok) if raw_tok else None
    uid = (claims.get("user_id") or claims.get("id")) if isinstance(claims, dict) else None
    if not uid:
        await ws.close(code=4401)
        return
    await ws.accept()
    STATE.ws_clients[ws] = str(uid)
    try:
        await ws.send_text(json.dumps({
            "subject": "system.connected",
            "ts_ms": int(time.time() * 1000),
            "data": {"engine": "V2_CLOUD_LITE_MULTI_TENANT", "user_id": str(uid)},
        }))
        while True:
            msg = await ws.receive_text()
            if msg == "ping":
                await ws.send_text(json.dumps({"subject": "system.pong", "ts_ms": int(time.time() * 1000)}))
    except WebSocketDisconnect:
        pass
    finally:
        STATE.ws_clients.pop(ws, None)


# ── TENANT-ISOLATED PORTFOLIO, WEALTH AUDIT & RISK KILL-SWITCH ───────────────
@app.get("/api/portfolio")
@app.get("/api/portfolio_get")
async def api_portfolio_get(user: Dict[str, Any] = Depends(require_user)):
    pm = STATE.snap.get("price_map") or {}
    def _load():
        conn = _user_db()
        try:
            pf_id = _ensure_primary_portfolio(conn, user["id"])
            rows = conn.execute(
                "SELECT * FROM positions WHERE portfolio_id = ? ORDER BY created_at DESC", (pf_id,)
            ).fetchall()
            risk = _get_user_risk(conn, user["id"])
            out = []
            for r in rows:
                p = _row_to_dict(r)
                sym = str(p.get("symbol", "")).upper()
                ltp = float((pm.get(sym) or {}).get("close") or p.get("entry_price") or 0)
                ep = float(p.get("entry_price") or ltp or 0)
                qty = int(p.get("shares") or 0)
                out.append({**p, "quantity": qty, "current_price": ltp, "ltp": ltp, "pnl": round((ltp - ep) * qty, 2)})
            return out, risk
        finally:
            conn.close()

    positions, risk = await asyncio.to_thread(_load)
    return {"status": "ok", "user_id": user["id"], "positions": positions, "risk_settings": risk}


@app.post("/api/portfolio_add")
async def api_portfolio_add(request: Request, user: Dict[str, Any] = Depends(require_user)):
    body = await request.json()
    sym = str(body.get("symbol", "")).upper().strip()
    ep = float(body.get("entry_price") or body.get("price") or 0)
    qty = int(body.get("shares") or body.get("quantity") or body.get("qty") or 1)
    if not sym or ep <= 0 or qty <= 0:
        raise HTTPException(status_code=400, detail="Valid symbol, entry_price, and shares required")

    def _insert():
        conn = _user_db()
        try:
            pf_id = _ensure_primary_portfolio(conn, user["id"])
            pid = str(uuid.uuid4())
            now = _utc_now()
            ed = str(body.get("entry_date") or datetime.now().strftime("%Y-%m-%d"))
            sl = float(body.get("stop_loss") or round(ep * 0.94, 2))
            t1 = float(body.get("target1") or round(ep * 1.12, 2))
            t2 = float(body.get("target2") or round(ep * 1.22, 2))
            inv = str(body.get("inv_type") or "swing")
            conn.execute(
                "INSERT INTO positions (id, portfolio_id, symbol, inv_type, entry_price, shares, stop_loss, target1, target2, status, entry_date, created_at, lifecycle_state) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', ?, ?, 'OPEN')",
                (pid, pf_id, sym, inv, ep, qty, sl, t1, t2, ed, now),
            )
            conn.commit()
            return {"id": pid, "portfolio_id": pf_id, "symbol": sym, "entry_price": ep, "shares": qty, "stop_loss": sl, "target1": t1, "status": "OPEN"}
        finally:
            conn.close()

    pos = await asyncio.to_thread(_insert)
    return {"status": "success", "position": pos}


@app.post("/api/portfolio_close")
@app.post("/api/portfolio_modify")
@app.post("/api/portfolio_partial_exit")
async def api_portfolio_mutate(request: Request, user: Dict[str, Any] = Depends(require_user)):
    body = await request.json()
    pid = str(body.get("id") or "")
    def _mut():
        conn = _user_db()
        try:
            pf_id = _ensure_primary_portfolio(conn, user["id"])
            row = conn.execute(
                "SELECT * FROM positions WHERE id = ? AND portfolio_id = ?", (pid, pf_id)
            ).fetchone()
            if not row:
                raise HTTPException(status_code=404, detail="Position not found in your portfolio")
            p = _row_to_dict(row)
            now = _utc_now()
            if request.url.path.endswith("portfolio_close"):
                ex_px = float(body.get("exit_price") or p["entry_price"])
                pnl = round((ex_px - float(p["entry_price"])) * int(p["shares"]), 2)
                conn.execute(
                    "UPDATE positions SET status = 'CLOSED', exit_price = ?, exit_date = ?, realized_pnl = ?, updated_at = ? WHERE id = ? AND portfolio_id = ?",
                    (ex_px, datetime.now().strftime("%Y-%m-%d"), pnl, now, pid, pf_id),
                )
            else:
                sl = float(body.get("stop_loss") or p.get("stop_loss") or 0)
                t1 = float(body.get("target1") or p.get("target1") or 0)
                conn.execute(
                    "UPDATE positions SET stop_loss = ?, target1 = ?, updated_at = ? WHERE id = ? AND portfolio_id = ?",
                    (sl, t1, now, pid, pf_id),
                )
            conn.commit()
            return True
        finally:
            conn.close()

    await asyncio.to_thread(_mut)
    return {"status": "success", "id": pid}


@app.get("/api/v2/advisor/portfolio_health")
async def v2_portfolio_health(user: Dict[str, Any] = Depends(require_user)):
    pm = STATE.snap.get("price_map") or {}
    def _audit():
        conn = _user_db()
        try:
            pf_id = _ensure_primary_portfolio(conn, user["id"])
            rows = conn.execute(
                "SELECT * FROM positions WHERE portfolio_id = ? AND UPPER(COALESCE(status,'OPEN')) = 'OPEN'", (pf_id,)
            ).fetchall()
            risk = _get_user_risk(conn, user["id"])
            inv, mv = 0.0, 0.0
            holdings = []
            for r in rows:
                p = _row_to_dict(r)
                sym = str(p["symbol"]).upper()
                ep = float(p["entry_price"])
                qty = int(p["shares"])
                cmp_px = float((pm.get(sym) or {}).get("close") or ep)
                inv += ep * qty
                mv += cmp_px * qty
                holdings.append({"symbol": sym, "shares": qty, "entry_price": ep, "cmp": cmp_px, "pnl": round((cmp_px - ep) * qty, 2)})
            return {
                "status": "success",
                "user_id": user["id"],
                "open_positions_count": len(holdings),
                "total_invested": round(inv, 2),
                "total_market_value": round(mv, 2),
                "unrealized_pnl": round(mv - inv, 2),
                "unrealized_pnl_pct": round(((mv - inv) / inv) * 100.0, 2) if inv > 0 else 0.0,
                "holdings": holdings,
                "user_risk_settings": risk,
            }
        finally:
            conn.close()

    return await asyncio.to_thread(_audit)


@app.get("/api/v2/risk/kill_switch")
async def v2_kill_switch(enabled: str = "", user: Dict[str, Any] = Depends(require_user)):
    def _toggle():
        conn = _user_db()
        try:
            cur = _get_user_risk(conn, user["id"])
            req = enabled.strip().lower()
            new_ks = 1 if req in ("1", "true", "on") else (0 if req in ("0", "false", "off") else (0 if cur["kill_switch"] else 1))
            now = _utc_now()
            row = conn.execute("SELECT id FROM risk_settings WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user["id"],)).fetchone()
            if row:
                rid = _row_to_dict(row)["id"]
                conn.execute("UPDATE risk_settings SET kill_switch = ?, updated_at = ? WHERE id = ?", (new_ks, now, rid))
            else:
                conn.execute(
                    "INSERT INTO risk_settings (user_id, capital, max_risk_pct, max_positions, daily_loss_limit, max_sector_pct, kill_switch, updated_at) "
                    "VALUES (?, 100000, 1.5, 7, 3.0, 30.0, ?, ?)",
                    (user["id"], new_ks, now),
                )
            conn.commit()
            return bool(new_ks), _get_user_risk(conn, user["id"])
        finally:
            conn.close()

    ks_bool, updated = await asyncio.to_thread(_toggle)
    await STATE.broadcast(f"user.{user['id']}.risk.killswitch", {"kill_switch": ks_bool, "user_risk_settings": updated}, target_user_id=user["id"])
    return {"status": "success", "user_id": user["id"], "kill_switch": ks_bool, "user_risk_settings": updated}


# ── SHARED PUBLIC MARKET READ ENDPOINTS (<5ms FROM ZERO-PII GOLD SNAPSHOTS) ──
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
    return {"status": "success", "symbol": sym, "price": px.get("close", 0), "change_pct": px.get("change_pct", 0), "fundamentals": fn}


@app.get("/api/v2/brain/candles")
@app.get("/api/price_history")
async def v2_candles(symbol: str = "NIFTY50", limit: int = 250, days: int = 250):
    bars = await asyncio.to_thread(STATE.query_candles, symbol, max(limit, days))
    return {"status": "success", "symbol": symbol.upper(), "candles": bars, "history": bars, "count": len(bars)}


@app.get("/api/v2/brain/backtest")
@app.get("/api/v2/brain/fast_backtest")
async def v2_backtest(type: str = "swing", horizon: str = "swing", inv_type: str = ""):
    h = (inv_type or horizon or type or "swing").lower().strip()
    key = "swing" if h.startswith("swing") else ("short" if h.startswith(("short", "pos")) else "long")
    bms = STATE.snap.get("v2_backtest_benchmarks") or {}
    return bms.get(key) or bms.get("swing") or {"status": "ok"}


@app.get("/api/v2/brain/tail_hedge")
async def v2_tail_hedge():
    return STATE.snap.get("v2_tail_hedge") or {"status": "ok"}


@app.get("/api/v2/brain/bear_pod")
async def v2_bear_pod():
    return STATE.snap.get("v2_bear_pod") or {"status": "ok"}


@app.get("/api/v2/market_context")
async def v2_market_context():
    return STATE.snap.get("v2_market_context") or {"status": "ok"}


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


@app.api_route("/api/{rest:path}", methods=["GET", "POST"])
async def fallback_api(rest: str):
    return JSONResponse({"status": "ok", "mode": "cloud_lite_multi_tenant", "endpoint": f"/api/{rest}", "data": []})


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
