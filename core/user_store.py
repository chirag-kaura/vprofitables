"""
core/user_store.py — Dedicated Multi-Tenant User OLTP Store (SQLite `app_users.db` & PostgreSQL)
=================================================================================================
Solves Cardinal System Design Flaw #5 (mixing 2.55 GB replaceable market data with irreplaceable
user accounts, portfolios, trades, risk profiles, and notification outbox).

- Local / Laptop mode : Uses dedicated `app_users.db` (NEVER overwritten by market Lakehouse syncs).
- Cloud / Render mode : Automatically connects to PostgreSQL when `DATABASE_URL` is set
                        (supports free zero-card Neon / Supabase PostgreSQL).
- Transparent DB wrapper adapts `?` placeholders -> `%s` for PostgreSQL cleanly.
"""

from datetime import datetime, timezone
import os
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from core.paths import BASE_DIR, DB_PATH

USER_DB_PATH = str(Path(os.environ.get("V2_USER_DB_PATH", str(Path(BASE_DIR) / "app_users.db"))))

USER_OLTP_TABLES = (
    "users",
    "portfolios",
    "positions",
    "position_audit_log",
    "risk_profiles",
    "risk_settings",
    "watchlists",
    "watchlist_stocks",
    "price_alerts",
    "user_mobile_pins",
    "user_safety_pings",
    "copilot_conversations",
)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def is_postgres_enabled() -> bool:
    url = (os.environ.get("DATABASE_URL") or "").strip().lower()
    return url.startswith(("postgres://", "postgresql://"))


class _PgCompatCursor:
    def __init__(self, cur):
        self._cur = cur

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    @property
    def description(self):
        return self._cur.description

    @property
    def rowcount(self):
        return self._cur.rowcount


class _PgCompatConnection:
    """Thin SQLite-compatible wrapper around psycopg3 PostgreSQL connections."""

    def __init__(self, pg_conn):
        self._conn = pg_conn
        self.is_postgres = True

    def _adapt_sql(self, sql: str) -> str:
        out = sql.replace("?", "%s")
        out = out.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
        out = out.replace("INSERT OR IGNORE INTO", "INSERT INTO")
        return out

    def execute(self, sql: str, params: Sequence[Any] = ()) -> _PgCompatCursor:
        cur = self._conn.cursor()
        adapted = self._adapt_sql(sql)
        if "INSERT OR IGNORE" in sql.upper() and "ON CONFLICT" not in adapted.upper():
            adapted = adapted.rstrip().rstrip(";") + " ON CONFLICT DO NOTHING"
        cur.execute(adapted, tuple(params) if params else None)
        return _PgCompatCursor(cur)

    def cursor(self):
        return self

    def commit(self) -> None:
        self._conn.commit()

    def rollback(self) -> None:
        self._conn.rollback()

    def close(self) -> None:
        self._conn.close()


def get_user_db_connection(db_path: Optional[str] = None):
    """
    Returns an OLTP connection dedicated to user/account/portfolio/notification data.
    Uses PostgreSQL when `DATABASE_URL` is configured (unless explicit `db_path` is passed for tests).
    """
    if not db_path and is_postgres_enabled():
        import psycopg
        from psycopg.rows import dict_row

        url = os.environ["DATABASE_URL"].strip()
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://") :]
        pg_conn = psycopg.connect(url, row_factory=dict_row)
        return _PgCompatConnection(pg_conn)

    target = db_path or USER_DB_PATH
    Path(target).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(target, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=15000;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def _row_to_dict(row: Any, description: Any = None) -> Dict[str, Any]:
    if row is None:
        return {}
    if isinstance(row, dict):
        return dict(row)
    if isinstance(row, sqlite3.Row):
        return dict(row)
    if description:
        return {d[0]: row[i] for i, d in enumerate(description)}
    return {}


def init_user_oltp_schema(db_path: Optional[str] = None) -> None:
    """Idempotently creates all multi-tenant user, portfolio, risk, and notification tables."""
    conn = get_user_db_connection(db_path=db_path)
    try:
        ddl_statements = [
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT,
                google_sub TEXT UNIQUE,
                display_name TEXT,
                auth_method TEXT NOT NULL DEFAULT 'password',
                created_at TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'FREE'
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS portfolios (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                name TEXT NOT NULL DEFAULT 'Primary',
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS positions (
                id TEXT PRIMARY KEY,
                portfolio_id TEXT NOT NULL,
                symbol TEXT NOT NULL,
                inv_type TEXT NOT NULL DEFAULT 'swing',
                entry_price REAL NOT NULL,
                shares INTEGER NOT NULL,
                stop_loss REAL,
                target1 REAL,
                target2 REAL,
                status TEXT NOT NULL DEFAULT 'OPEN',
                entry_date TEXT NOT NULL,
                exit_date TEXT,
                exit_price REAL,
                realized_pnl REAL,
                created_at TEXT NOT NULL,
                exit_reason TEXT,
                updated_at TEXT,
                source_signal_id INTEGER,
                lifecycle_state TEXT DEFAULT 'OPEN',
                atr_multiplier REAL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS position_audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                position_id TEXT NOT NULL,
                field TEXT NOT NULL,
                old_value TEXT,
                new_value TEXT,
                changed_at TEXT NOT NULL,
                change_reason TEXT
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS risk_profiles (
                id TEXT PRIMARY KEY,
                user_id TEXT UNIQUE NOT NULL,
                primary_goal TEXT NOT NULL DEFAULT 'growth',
                horizon_weights TEXT NOT NULL DEFAULT '{"swing":40,"short":35,"long":25}',
                drawdown_reaction TEXT NOT NULL DEFAULT 'hold',
                experience_level TEXT NOT NULL DEFAULT 'some',
                starting_capital REAL NOT NULL DEFAULT 100000.0,
                excluded_sectors TEXT DEFAULT '[]',
                max_position_pct REAL NOT NULL DEFAULT 15.0,
                max_sector_pct REAL NOT NULL DEFAULT 30.0,
                onboarding_version INTEGER NOT NULL DEFAULT 2,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                age_range TEXT,
                occupation TEXT,
                location TEXT,
                experience_duration TEXT,
                primary_goals TEXT DEFAULT '[]',
                risk_comfort TEXT DEFAULT 'balanced',
                risk_scenario_answer TEXT,
                preferred_markets TEXT DEFAULT '[]',
                trading_styles TEXT DEFAULT '[]',
                preferred_sectors TEXT DEFAULT '[]',
                investment_horizon TEXT DEFAULT 'all'
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS risk_settings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                capital REAL DEFAULT 100000.0,
                max_risk_pct REAL DEFAULT 1.5,
                max_positions INTEGER DEFAULT 7,
                daily_loss_limit REAL DEFAULT 3.0,
                max_sector_pct REAL DEFAULT 30.0,
                kill_switch INTEGER DEFAULT 0,
                updated_at TEXT,
                max_position_pct REAL DEFAULT 15.0,
                max_correlation_exposure REAL DEFAULT 0.7,
                user_id TEXT
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS watchlists (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                name TEXT NOT NULL DEFAULT 'My Watchlist',
                created_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS watchlist_stocks (
                id TEXT PRIMARY KEY,
                watchlist_id TEXT NOT NULL,
                symbol TEXT NOT NULL,
                added_at TEXT NOT NULL,
                view_count INTEGER DEFAULT 0,
                last_viewed_at TEXT
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS price_alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                condition TEXT NOT NULL,
                threshold REAL NOT NULL,
                notify_browser INTEGER DEFAULT 1,
                notify_whatsapp INTEGER DEFAULT 0,
                status TEXT DEFAULT 'ACTIVE',
                triggered_at TEXT,
                created_at TEXT NOT NULL,
                user_id TEXT
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS user_mobile_pins (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                symbol TEXT NOT NULL,
                source_device TEXT NOT NULL DEFAULT 'mobile',
                note TEXT,
                pinned_at TEXT NOT NULL,
                UNIQUE(user_id, symbol)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS user_safety_pings (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                symbol TEXT NOT NULL,
                trigger_type TEXT NOT NULL DEFAULT 'SAFE_ENTRY',
                target_price REAL,
                note TEXT,
                status TEXT NOT NULL DEFAULT 'ACTIVE',
                created_at TEXT NOT NULL,
                triggered_at TEXT,
                UNIQUE(user_id, symbol, trigger_type)
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS copilot_conversations (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                sender TEXT NOT NULL,
                message TEXT NOT NULL,
                card_json TEXT,
                input_mode TEXT NOT NULL DEFAULT 'text',
                created_at TEXT NOT NULL
            )
            """,
            # ── NEW MULTI-TENANT NOTIFICATION PREFERENCES & DECOUPLED OUTBOX ──
            """
            CREATE TABLE IF NOT EXISTS notification_preferences (
                user_id TEXT PRIMARY KEY,
                email_enabled INTEGER NOT NULL DEFAULT 1,
                daily_brief INTEGER NOT NULL DEFAULT 1,
                execution_triggers INTEGER NOT NULL DEFAULT 1,
                portfolio_exits INTEGER NOT NULL DEFAULT 1,
                earnings_alerts INTEGER NOT NULL DEFAULT 1,
                sunday_review INTEGER NOT NULL DEFAULT 1,
                tier1_flashes INTEGER NOT NULL DEFAULT 1,
                quiet_hours_start TEXT DEFAULT '22:30',
                quiet_hours_end TEXT DEFAULT '07:30',
                max_emails_per_day INTEGER NOT NULL DEFAULT 5,
                unsubscribed_at TEXT,
                updated_at TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS notification_outbox (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                recipient_email TEXT NOT NULL,
                email_type TEXT NOT NULL,
                dedup_key TEXT UNIQUE NOT NULL,
                subject TEXT NOT NULL,
                html_body TEXT NOT NULL,
                attachment_name TEXT,
                attachment_b64 TEXT,
                status TEXT NOT NULL DEFAULT 'PENDING',
                attempts INTEGER NOT NULL DEFAULT 0,
                last_error TEXT,
                provider TEXT,
                created_at TEXT NOT NULL,
                sent_at TEXT
            )
            """,
            "CREATE INDEX IF NOT EXISTS idx_outbox_status ON notification_outbox(status, created_at)",
            "CREATE INDEX IF NOT EXISTS idx_outbox_user ON notification_outbox(user_id, created_at)",
            "CREATE INDEX IF NOT EXISTS idx_risk_settings_user ON risk_settings(user_id)",
            "CREATE INDEX IF NOT EXISTS idx_portfolios_user ON portfolios(user_id)",
            "CREATE INDEX IF NOT EXISTS idx_positions_pf ON positions(portfolio_id, status)",
        ]
        for stmt in ddl_statements:
            conn.execute(stmt)
        conn.commit()
    finally:
        conn.close()


def migrate_users_from_market_db(
    source_market_db: Optional[str] = None,
    target_user_db: Optional[str] = None,
) -> Dict[str, int]:
    """
    Non-destructively migrates all user/account/portfolio/risk tables from `market_data_v2.db`
    into the dedicated User OLTP store (`app_users.db` or PostgreSQL) and seeds default
    `notification_preferences` for every user. Idempotent (INSERT OR IGNORE).
    """
    src_path = source_market_db or DB_PATH
    init_user_oltp_schema(db_path=target_user_db)
    if not Path(src_path).exists():
        return {}

    src = sqlite3.connect(src_path)
    src.row_factory = sqlite3.Row
    dst = get_user_db_connection(db_path=target_user_db)
    counts: Dict[str, int] = {}
    try:
        # Disable FK temporarily during bulk SQLite copy to avoid ordering edge cases
        if not getattr(dst, "is_postgres", False):
            dst.execute("PRAGMA foreign_keys=OFF;")
        for tbl in USER_OLTP_TABLES:
            exists = src.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (tbl,)
            ).fetchone()
            if not exists:
                continue
            rows = src.execute(f'SELECT * FROM "{tbl}"').fetchall()
            if not rows:
                counts[tbl] = 0
                continue
            cols = list(rows[0].keys())
            col_sql = ", ".join(f'"{c}"' for c in cols)
            ph = ", ".join("?" for _ in cols)
            sql = f'INSERT OR IGNORE INTO "{tbl}" ({col_sql}) VALUES ({ph})'
            for r in rows:
                dst.execute(sql, tuple(r[c] for c in cols))
            counts[tbl] = len(rows)

        # Ensure every migrated user has a notification_preferences row
        now = _utc_now()
        user_rows = dst.execute("SELECT id FROM users").fetchall()
        for ur in user_rows:
            uid = ur["id"] if isinstance(ur, (dict, sqlite3.Row)) else ur[0]
            dst.execute(
                """
                INSERT OR IGNORE INTO notification_preferences
                (user_id, email_enabled, daily_brief, execution_triggers, portfolio_exits,
                 earnings_alerts, sunday_review, tier1_flashes, max_emails_per_day, updated_at)
                VALUES (?, 1, 1, 1, 1, 1, 1, 1, 5, ?)
                """,
                (uid, now),
            )
        dst.commit()
        if not getattr(dst, "is_postgres", False):
            dst.execute("PRAGMA foreign_keys=ON;")
    finally:
        src.close()
        dst.close()

    return counts


def get_user_notification_prefs(conn, user_id: str) -> Dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM notification_preferences WHERE user_id = ?", (user_id,)
    ).fetchone()
    if row:
        d = _row_to_dict(row)
        return {
            "user_id": user_id,
            "email_enabled": bool(d.get("email_enabled", 1)),
            "daily_brief": bool(d.get("daily_brief", 1)),
            "execution_triggers": bool(d.get("execution_triggers", 1)),
            "portfolio_exits": bool(d.get("portfolio_exits", 1)),
            "earnings_alerts": bool(d.get("earnings_alerts", 1)),
            "sunday_review": bool(d.get("sunday_review", 1)),
            "tier1_flashes": bool(d.get("tier1_flashes", 1)),
            "quiet_hours_start": d.get("quiet_hours_start") or "22:30",
            "quiet_hours_end": d.get("quiet_hours_end") or "07:30",
            "max_emails_per_day": int(d.get("max_emails_per_day") or 5),
            "unsubscribed_at": d.get("unsubscribed_at"),
        }
    now = _utc_now()
    conn.execute(
        """
        INSERT OR IGNORE INTO notification_preferences
        (user_id, email_enabled, daily_brief, execution_triggers, portfolio_exits,
         earnings_alerts, sunday_review, tier1_flashes, max_emails_per_day, updated_at)
        VALUES (?, 1, 1, 1, 1, 1, 1, 1, 5, ?)
        """,
        (user_id, now),
    )
    conn.commit()
    return {
        "user_id": user_id,
        "email_enabled": True,
        "daily_brief": True,
        "execution_triggers": True,
        "portfolio_exits": True,
        "earnings_alerts": True,
        "sunday_review": True,
        "tier1_flashes": True,
        "quiet_hours_start": "22:30",
        "quiet_hours_end": "07:30",
        "max_emails_per_day": 5,
        "unsubscribed_at": None,
    }


def update_user_notification_prefs(conn, user_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
    cur = get_user_notification_prefs(conn, user_id)
    now = _utc_now()
    allowed_bools = (
        "email_enabled",
        "daily_brief",
        "execution_triggers",
        "portfolio_exits",
        "earnings_alerts",
        "sunday_review",
        "tier1_flashes",
    )
    for k in allowed_bools:
        if k in updates:
            cur[k] = bool(updates[k])
    if "max_emails_per_day" in updates:
        cur["max_emails_per_day"] = max(1, min(20, int(updates["max_emails_per_day"])))
    if "quiet_hours_start" in updates:
        cur["quiet_hours_start"] = str(updates["quiet_hours_start"])[:5]
    if "quiet_hours_end" in updates:
        cur["quiet_hours_end"] = str(updates["quiet_hours_end"])[:5]
    unsub_at = None if cur["email_enabled"] else (cur.get("unsubscribed_at") or now)

    conn.execute(
        """
        UPDATE notification_preferences
        SET email_enabled = ?, daily_brief = ?, execution_triggers = ?, portfolio_exits = ?,
            earnings_alerts = ?, sunday_review = ?, tier1_flashes = ?,
            quiet_hours_start = ?, quiet_hours_end = ?, max_emails_per_day = ?,
            unsubscribed_at = ?, updated_at = ?
        WHERE user_id = ?
        """,
        (
            1 if cur["email_enabled"] else 0,
            1 if cur["daily_brief"] else 0,
            1 if cur["execution_triggers"] else 0,
            1 if cur["portfolio_exits"] else 0,
            1 if cur["earnings_alerts"] else 0,
            1 if cur["sunday_review"] else 0,
            1 if cur["tier1_flashes"] else 0,
            cur["quiet_hours_start"],
            cur["quiet_hours_end"],
            cur["max_emails_per_day"],
            unsub_at,
            now,
            user_id,
        ),
    )
    conn.commit()
    return get_user_notification_prefs(conn, user_id)
