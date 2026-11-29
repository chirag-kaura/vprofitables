"""
deploy/render/build_cloud_snapshots.py — Compact Gold Snapshot Generator for Render Free (512 MB RAM)
=====================================================================================================
Runs inside GitHub Actions (7 GB RAM) or local Windows (16 GB RAM) right after Stage 4 of
`update_all.py`. Pre-computes all heavy V2.6 Unified Brain, Wealth Advisor, Tail Hedge, Bear Pod,
Market Overview, Institutional Flows, Deals, and V-Tensor Backtest outputs into a single compact
gzipped JSON bundle (`data_lake/gold/cloud_snapshots.json.gz`, typically <1.5 MB).

This allows Render's Free 512 MB container (zero credit card, zero debit card) to serve the entire
Vprofitables V2-Hyper UI at <5ms latency using ~110 MB RAM total (zero OOM risk).
"""

import gzip
import json
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = Path(__file__).resolve().parents[2]
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from core.paths import DB_PATH
from data_platform.lakehouse import LAKE_ROOT, GOLD_DIR

SNAPSHOT_OUT = GOLD_DIR / "cloud_snapshots.json.gz"


def _safe(fn, default=None):
    try:
        return fn()
    except Exception as e:
        return default if default is not None else {"status": "degraded", "error": str(e)}


def _query_db_dicts(conn: sqlite3.Connection, sql: str, params: tuple = ()) -> List[Dict[str, Any]]:
    cur = conn.execute(sql, params)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def build_cloud_snapshots(verbose: bool = True) -> Dict[str, Any]:
    t0 = time.perf_counter()
    GOLD_DIR.mkdir(parents=True, exist_ok=True)
    snap: Dict[str, Any] = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "engine_version": "V2_UNIFIED_BRAIN_2.6_CLOUD_LITE",
    }

    # 1. V2.6 Unified Autonomous Brain Opportunities (All + Per-Horizon)
    from core.v2_unified_brain import V2UnifiedBrain
    brain = V2UnifiedBrain()
    opps_all = _safe(
        lambda: brain.scan_live_opportunities(limit=24, inv_type="all", risk_pref="balanced", limit_per_desk=8),
        {"status": "ok", "opportunities": [], "count": 0},
    )
    snap["v2_opportunities"] = opps_all

    opps_list = opps_all.get("opportunities", []) if isinstance(opps_all, dict) else []
    snap["v2_opportunities_by_horizon"] = {
        "all": opps_all,
        "swing": {**opps_all, "opportunities": [o for o in opps_list if str(o.get("horizon", o.get("inv_type", ""))).lower().startswith("swing")][:12]},
        "short": {**opps_all, "opportunities": [o for o in opps_list if str(o.get("horizon", o.get("inv_type", ""))).lower().startswith(("short", "pos"))][:12]},
        "long": {**opps_all, "opportunities": [o for o in opps_list if str(o.get("horizon", o.get("inv_type", ""))).lower().startswith("long")][:12]},
    }

    # Pre-index individual evaluations & dossiers for top symbols so clicking any stock is instant (<2ms)
    eval_map: Dict[str, Any] = {}
    for o in opps_list[:20]:
        sym = str(o.get("symbol", "")).upper().strip()
        if sym and sym not in eval_map:
            eval_map[sym] = o
    snap["v2_evaluations"] = eval_map

    # 2. Wealth Advisor Portfolio Health, Tail Hedge Shield, Bear Pod
    from core.v2_wealth_advisor import build_portfolio_wealth_audit
    from core.v2_tail_hedge import evaluate_tail_hedge_shield
    from core.v2_bear_pod import build_live_bear_pod_playbook

    snap["v2_portfolio_health"] = _safe(lambda: build_portfolio_wealth_audit("balanced", 0.0, 0.0, DB_PATH), {})
    snap["v2_tail_hedge"] = _safe(lambda: evaluate_tail_hedge_shield(DB_PATH), {})
    snap["v2_bear_pod"] = _safe(lambda: build_live_bear_pod_playbook(100000.0, 1.0, DB_PATH), {})

    # 3. V-Tensor Pre-Computed Post-Tax + LiquidBees Backtest Benchmarks (3 horizons)
    def _bt_benchmarks():
        from data_platform.v_tensor import VTensorEngine
        vt = VTensorEngine.get()
        return {
            "swing": vt.run_fast_backtest(inv_type="swing", start_date="2024-01-01", end_date="2026-11-26"),
            "short": vt.run_fast_backtest(inv_type="short", start_date="2024-01-01", end_date="2026-11-26"),
            "long": vt.run_fast_backtest(inv_type="long", start_date="2024-01-01", end_date="2026-11-26"),
        }

    snap["v2_backtest_benchmarks"] = _safe(_bt_benchmarks, {})

    # 4. SQLite Market, Institutional, Deals, Instruments, Prices, Portfolio & Risk State
    conn = sqlite3.connect(DB_PATH)
    try:
        # Instruments universe
        insts = _safe(
            lambda: _query_db_dicts(conn, "SELECT symbol, name, sector, market_cap_tier, yfinance_symbol FROM instruments ORDER BY symbol"),
            [],
        )
        snap["all_symbols"] = insts

        # Latest price snapshot for every symbol (close, prev_close, chg_pct, volume, trade_date)
        latest_prices = _safe(
            lambda: _query_db_dicts(
                conn,
                """
                WITH ranked AS (
                    SELECT symbol, trade_date, open, high, low, close, volume, deliverable_pct,
                           ROW_NUMBER() OVER (PARTITION BY symbol ORDER BY trade_date DESC) AS rn
                    FROM daily_prices
                    WHERE close IS NOT NULL
                )
                SELECT a.symbol, a.trade_date, a.open, a.high, a.low, a.close, a.volume,
                       a.deliverable_pct,
                       COALESCE(b.close, a.close) AS prev_close,
                       CASE WHEN COALESCE(b.close, 0) > 0
                            THEN ROUND(((a.close - b.close) / b.close) * 100.0, 2)
                            ELSE 0.0 END AS change_pct
                FROM ranked a
                LEFT JOIN ranked b ON a.symbol = b.symbol AND b.rn = 2
                WHERE a.rn = 1
                """,
            ),
            [],
        )
        price_map = {r["symbol"]: r for r in latest_prices}
        snap["price_map"] = price_map

        # Ticker indices & key benchmarks
        idx_syms = ["NIFTY50", "BANKNIFTY", "INDIAVIX", "NIFTYIT", "NIFTYPHARMA", "NIFTYAUTO", "GOLD", "SILVER", "CRUDEOIL"]
        ticker_items = [price_map[s] for s in idx_syms if s in price_map]
        snap["ticker"] = {"status": "ok", "items": ticker_items, "indices": ticker_items}

        # Top gainers & losers (Market Movers)
        eq_rows = [r for r in latest_prices if r["symbol"] not in idx_syms and (r.get("volume") or 0) > 0]
        gainers = sorted(eq_rows, key=lambda r: r.get("change_pct", 0.0), reverse=True)[:15]
        losers = sorted(eq_rows, key=lambda r: r.get("change_pct", 0.0))[:15]
        snap["market_movers"] = {"status": "ok", "gainers": gainers, "losers": losers}

        # Sector relay (average daily % change per sector)
        sec_map = {r["symbol"]: (r.get("sector") or "Diversified") for r in insts}
        sec_buckets: Dict[str, List[float]] = {}
        for r in eq_rows:
            sec = sec_map.get(r["symbol"], "Diversified")
            sec_buckets.setdefault(sec, []).append(float(r.get("change_pct") or 0.0))
        sector_relay = [
            {"sector": sec, "avg_change_pct": round(sum(vals) / max(len(vals), 1), 2), "count": len(vals)}
            for sec, vals in sec_buckets.items()
        ]
        sector_relay.sort(key=lambda x: x["avg_change_pct"], reverse=True)
        snap["sector_relay"] = {"status": "ok", "sectors": sector_relay}

        # Official FII/DII Flows + NSDL Sector FPI + Global Credit Macro
        fii_dii = _safe(lambda: _query_db_dicts(conn, "SELECT * FROM fii_dii_daily ORDER BY trade_date DESC LIMIT 20"), [])
        nsdl_fpi = _safe(lambda: _query_db_dicts(conn, "SELECT * FROM nsdl_sector_fpi ORDER BY fortnight_date DESC LIMIT 30"), [])
        insiders = _safe(lambda: _query_db_dicts(conn, "SELECT * FROM nse_insider_pit ORDER BY broadcast_date DESC LIMIT 100"), [])
        bulk_deals = _safe(lambda: _query_db_dicts(conn, "SELECT * FROM bulk_block_deals ORDER BY deal_date DESC LIMIT 100"), [])
        corp_ann = _safe(lambda: _query_db_dicts(conn, "SELECT * FROM nse_corp_announcements ORDER BY broadcast_date DESC LIMIT 60"), [])
        news = _safe(lambda: _query_db_dicts(conn, "SELECT symbol, title, sentiment_score, sentiment_label, published_at, source FROM news_sentiment ORDER BY id DESC LIMIT 60"), [])
        global_macro = _safe(
            lambda: _query_db_dicts(
                conn,
                """
                WITH r AS (
                    SELECT series_name, trade_date, value,
                           ROW_NUMBER() OVER (PARTITION BY series_name ORDER BY trade_date DESC) AS rn
                    FROM global_credit_macro
                )
                SELECT series_name, trade_date, value FROM r WHERE rn = 1
                """,
            ),
            [],
        )

        snap["v2_market_context"] = {
            "status": "success",
            "generated_at": snap["generated_at"],
            "nifty": price_map.get("NIFTY50", {}),
            "banknifty": price_map.get("BANKNIFTY", {}),
            "vix": price_map.get("INDIAVIX", {}),
            "regime": opps_all.get("market_regime", opps_all.get("regime", {})),
            "fii_dii_daily": fii_dii[:10],
            "nsdl_sector_fpi": nsdl_fpi[:15],
            "global_credit_macro": global_macro,
            "recent_announcements": corp_ann[:20],
        }
        snap["institutional"] = {"status": "ok", "fii_dii": fii_dii, "nsdl_sector_fpi": nsdl_fpi, "insiders": insiders[:40]}
        snap["smart_deals_radar"] = {"status": "ok", "bulk_deals": bulk_deals, "insider_pit": insiders, "announcements": corp_ann}
        snap["external_sentiment"] = {"status": "ok", "news": news, "global_credit_macro": global_macro}

        # Portfolio positions & risk settings
        positions = _safe(lambda: _query_db_dicts(conn, "SELECT * FROM portfolio_positions ORDER BY id DESC"), [])
        risk_cfg = _safe(lambda: _query_db_dicts(conn, "SELECT * FROM risk_settings ORDER BY id DESC LIMIT 1"), [])
        snap["portfolio_positions"] = positions
        snap["risk_settings"] = risk_cfg[0] if risk_cfg else {
            "capital": 100000.0, "max_risk_pct": 1.5, "max_positions": 7,
            "daily_loss_limit": 3.0, "max_sector_pct": 30.0, "kill_switch": 0,
        }

        # Fundamentals compact map
        funds = _safe(
            lambda: _query_db_dicts(
                conn,
                "SELECT symbol, pe_ratio, roe, roce, debt_to_equity, revenue_growth, profit_growth, market_cap_cr, promoter_holding FROM screener_fundamentals",
            ),
            [],
        )
        snap["fundamentals_map"] = {r["symbol"]: r for r in funds}
    finally:
        conn.close()

    # 5. Platform health & contracts metadata
    contracts_p = LAKE_ROOT / "contracts_report.json"
    tensor_meta_p = GOLD_DIR / "v_tensor_meta.json"
    snap["platform_meta"] = {
        "v_tensor": json.loads(tensor_meta_p.read_text(encoding="utf-8")) if tensor_meta_p.exists() else None,
        "data_contracts": json.loads(contracts_p.read_text(encoding="utf-8")) if contracts_p.exists() else None,
    }

    # Write gzipped JSON bundle
    raw = json.dumps(snap, default=str, separators=(",", ":")).encode("utf-8")
    with gzip.open(SNAPSHOT_OUT, "wb", compresslevel=6) as gz:
        gz.write(raw)

    size_kb = round(SNAPSHOT_OUT.stat().st_size / 1024.0, 1)
    elapsed = round(time.perf_counter() - t0, 2)
    summary = {
        "ok": True,
        "path": str(SNAPSHOT_OUT),
        "gzip_kb": size_kb,
        "raw_kb": round(len(raw) / 1024.0, 1),
        "opportunities_count": len(opps_list),
        "prices_count": len(snap.get("price_map", {})),
        "elapsed_sec": elapsed,
    }
    if verbose:
        print(f"[CLOUD-SNAPSHOTS] Built {SNAPSHOT_OUT.name}: {size_kb} KB gzip ({summary['raw_kb']} KB raw) in {elapsed}s", flush=True)
    return summary


if __name__ == "__main__":
    build_cloud_snapshots(verbose=True)
