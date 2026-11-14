"""
download_participant_oi.py — NSE Participant-Wise Open Interest Pipeline
=========================================================================
Downloads daily participant-wise derivative open interest (Client, DII, FII, Pro)
from official NSE archives to identify Smart Money vs. Retail positioning.

USAGE:
  python download_participant_oi.py                # fetches missing days in last 60 days
  python download_participant_oi.py --days 180     # backfill last 180 days
  python download_participant_oi.py --date 2026-10-08
"""

import os
import sys
import time
import io
import argparse
import sqlite3
import requests
import pandas as pd
import numpy as np
from datetime import datetime, date, timedelta
from typing import List, Dict, Optional, Tuple

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH  = os.path.join(BASE_DIR, "market_data_v2.db")

def init_participant_tables(conn: sqlite3.Connection):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS participant_oi (
            trade_date              TEXT NOT NULL,
            client_type             TEXT NOT NULL,
            future_index_long       INTEGER DEFAULT 0,
            future_index_short      INTEGER DEFAULT 0,
            future_stock_long       INTEGER DEFAULT 0,
            future_stock_short      INTEGER DEFAULT 0,
            option_index_call_long  INTEGER DEFAULT 0,
            option_index_put_long   INTEGER DEFAULT 0,
            option_index_call_short INTEGER DEFAULT 0,
            option_index_put_short  INTEGER DEFAULT 0,
            option_stock_call_long  INTEGER DEFAULT 0,
            option_stock_put_long   INTEGER DEFAULT 0,
            option_stock_call_short INTEGER DEFAULT 0,
            option_stock_put_short  INTEGER DEFAULT 0,
            total_long              INTEGER DEFAULT 0,
            total_short             INTEGER DEFAULT 0,
            fetched_at              TEXT DEFAULT (datetime('now','localtime')),
            PRIMARY KEY (trade_date, client_type)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS participant_sentiment_summary (
            trade_date                  TEXT PRIMARY KEY,
            fii_net_index_futures       INTEGER DEFAULT 0,
            fii_index_long_pct          REAL DEFAULT 50.0,
            client_net_index_calls      INTEGER DEFAULT 0,
            client_net_index_puts       INTEGER DEFAULT 0,
            pro_net_index_calls         INTEGER DEFAULT 0,
            smart_money_bias            TEXT DEFAULT 'NEUTRAL',
            reversal_setup              TEXT DEFAULT 'NONE',
            fii_net_stock_futures       INTEGER DEFAULT 0,
            fii_net_notional_delta_cr   REAL DEFAULT 0.0,
            pro_net_notional_delta_cr   REAL DEFAULT 0.0,
            client_net_notional_delta_cr REAL DEFAULT 0.0,
            fii_long_pct_60d_zscore     REAL DEFAULT 0.0,
            crowding_zscore             REAL DEFAULT 0.0,
            fii_fut_1d_change           INTEGER DEFAULT 0,
            fii_fut_5d_change           INTEGER DEFAULT 0,
            pro_fii_aligned             INTEGER DEFAULT 0,
            institutional_regime        TEXT DEFAULT 'NEUTRAL',
            computed_at                 TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS participant_oi_checked_dates (
            trade_date              TEXT PRIMARY KEY,
            status                  TEXT DEFAULT 'CHECKED',
            checked_at              TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    conn.commit()

def fetch_participant_csv(dt: date) -> Optional[pd.DataFrame]:
    d_str = dt.strftime("%d%m%Y")
    urls = [
        f"https://archives.nseindia.com/content/nsccl/fao_participant_oi_{d_str}.csv",
        f"https://nsearchives.nseindia.com/content/nsccl/fao_participant_oi_{d_str}.csv"
    ]
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
    }

    for url in urls:
        try:
            r = requests.get(url, headers=headers, timeout=12)
            if r.status_code == 200 and len(r.content) > 100:
                lines = r.text.splitlines()
                # Line 0 is often a title header, line 1 is the CSV header
                csv_lines = [l for l in lines if l.strip() and not l.startswith('""')]
                if not csv_lines:
                    continue
                df = pd.read_csv(io.StringIO("\n".join(csv_lines)))
                df.columns = [c.strip() for c in df.columns]
                return df
        except Exception:
            continue
    return None

def parse_and_save_participant_data(conn: sqlite3.Connection, dt: date, df: pd.DataFrame) -> bool:
    if df is None or df.empty:
        return False

    dt_str = dt.strftime("%Y-%m-%d")
    records = []
    summary_data = {}

    def clean_int(val):
        try:
            s = str(val).replace(",", "").strip()
            return int(float(s)) if s and s != "-" else 0
        except Exception:
            return 0

    for _, row in df.iterrows():
        c_type = str(row.get("Client Type", "")).strip()
        if not c_type or c_type.lower() == "nan":
            continue

        fi_long = clean_int(row.get("Future Index Long", 0))
        fi_short = clean_int(row.get("Future Index Short", 0))
        fs_long = clean_int(row.get("Future Stock Long", 0))
        fs_short = clean_int(row.get("Future Stock Short", 0))

        oic_long = clean_int(row.get("Option Index Call Long", 0))
        oip_long = clean_int(row.get("Option Index Put Long", 0))
        oic_short = clean_int(row.get("Option Index Call Short", 0))
        oip_short = clean_int(row.get("Option Index Put Short", 0))

        osc_long = clean_int(row.get("Option Stock Call Long", 0))
        osp_long = clean_int(row.get("Option Stock Put Long", 0))
        osc_short = clean_int(row.get("Option Stock Call Short", 0))
        osp_short = clean_int(row.get("Option Stock Put Short", 0))

        tot_long = clean_int(row.get("Total Long Contracts", 0))
        tot_short = clean_int(row.get("Total Short Contracts", 0))

        records.append((
            dt_str, c_type,
            fi_long, fi_short, fs_long, fs_short,
            oic_long, oip_long, oic_short, oip_short,
            osc_long, osp_long, osc_short, osp_short,
            tot_long, tot_short
        ))

        summary_data[c_type] = {
            "fi_long": fi_long, "fi_short": fi_short,
            "oic_long": oic_long, "oic_short": oic_short,
            "oip_long": oip_long, "oip_short": oip_short
        }

    if not records:
        return False

    conn.executemany("""
        INSERT OR REPLACE INTO participant_oi
            (trade_date, client_type,
             future_index_long, future_index_short, future_stock_long, future_stock_short,
             option_index_call_long, option_index_put_long, option_index_call_short, option_index_put_short,
             option_stock_call_long, option_stock_put_long, option_stock_call_short, option_stock_put_short,
             total_long, total_short)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, records)

    # ── Compute Institutional-Grade Smart Money Metrics ────────────────────────
    fii = summary_data.get("FII", {})
    client = summary_data.get("Client", {})
    pro = summary_data.get("Pro", {})
    dii = summary_data.get("DII", {})

    # 1. Futures Breakdown (Index + Stock Futures)
    fii_long = fii.get("fi_long", 0)
    fii_short = fii.get("fi_short", 0)
    fii_net_fut = fii_long - fii_short
    fii_long_pct = round((fii_long / (fii_long + fii_short) * 100), 2) if (fii_long + fii_short) > 0 else 50.0

    fii_net_stk_fut = fii.get("fs_long", 0) - fii.get("fs_short", 0)
    pro_net_fut = pro.get("fi_long", 0) - pro.get("fi_short", 0)
    pro_net_stk_fut = pro.get("fs_long", 0) - pro.get("fs_short", 0)
    client_net_fut = client.get("fi_long", 0) - client.get("fi_short", 0)
    client_net_stk_fut = client.get("fs_long", 0) - client.get("fs_short", 0)

    # 2. Options Net Positioning (Index + Stock Options)
    client_net_calls = client.get("oic_long", 0) - client.get("oic_short", 0)
    client_net_puts  = client.get("oip_long", 0) - client.get("oip_short", 0)
    pro_net_calls    = pro.get("oic_long", 0) - pro.get("oic_short", 0)
    pro_net_puts     = pro.get("oip_long", 0) - pro.get("oip_short", 0)
    fii_net_calls    = fii.get("oic_long", 0) - fii.get("oic_short", 0)
    fii_net_puts     = fii.get("oip_long", 0) - fii.get("oip_short", 0)

    # 3. Notional Rupee Delta Exposure (₹ Crore)
    # Assumed conservative average contract multipliers:
    # Index contract value ~ ₹12.5 Lakhs (0.125 Cr); Stock contract value ~ ₹10 Lakhs (0.10 Cr)
    # Delta weights: Futures = 1.0, Options = 0.45
    def calc_notional_delta_cr(net_idx_fut, net_stk_fut, net_calls, net_puts):
        fut_delta = (net_idx_fut * 0.125) + (net_stk_fut * 0.10)
        opt_delta = (net_calls * 0.125 * 0.45) - (net_puts * 0.125 * 0.45)
        return round(fut_delta + opt_delta, 2)

    fii_notional_cr = calc_notional_delta_cr(fii_net_fut, fii_net_stk_fut, fii_net_calls, fii_net_puts)
    pro_notional_cr = calc_notional_delta_cr(pro_net_fut, pro_net_stk_fut, pro_net_calls, pro_net_puts)
    client_notional_cr = calc_notional_delta_cr(client_net_fut, client_net_stk_fut, client_net_calls, client_net_puts)

    # 4. Multi-Day Flow Velocity (1-day & 5-day Δ FII Futures)
    prev_rows = conn.execute("""
        SELECT trade_date, fii_net_index_futures 
        FROM participant_sentiment_summary 
        WHERE trade_date < ? 
        ORDER BY trade_date DESC LIMIT 5
    """, (dt_str,)).fetchall()

    fii_fut_1d_change = 0
    fii_fut_5d_change = 0
    if len(prev_rows) >= 1:
        fii_fut_1d_change = fii_net_fut - int(prev_rows[0][1] or 0)
    if len(prev_rows) >= 5:
        fii_fut_5d_change = fii_net_fut - int(prev_rows[-1][1] or 0)
    elif len(prev_rows) > 1:
        fii_fut_5d_change = fii_net_fut - int(prev_rows[-1][1] or 0)

    # 5. Rolling 60-Day Z-Score for FII Index Long %
    hist_60d = conn.execute("""
        SELECT fii_index_long_pct 
        FROM participant_sentiment_summary 
        WHERE trade_date < ? 
        ORDER BY trade_date DESC LIMIT 60
    """, (dt_str,)).fetchall()

    fii_long_pct_zscore = 0.0
    if len(hist_60d) >= 15:
        vals = [r[0] for r in hist_60d if r[0] is not None]
        mean_val = float(np.mean(vals))
        std_val = float(np.std(vals))
        if std_val > 0.01:
            fii_long_pct_zscore = round((fii_long_pct - mean_val) / std_val, 2)

    # 6. Smart Money vs. Retail Crowding Z-Score
    # Crowding = (Client Net Long Notional - Smart Money (FII+Pro) Net Long Notional)
    crowding_val = client_notional_cr - (fii_notional_cr + pro_notional_cr)
    hist_crowd = conn.execute("""
        SELECT client_net_notional_delta_cr - (fii_net_notional_delta_cr + pro_net_notional_delta_cr)
        FROM participant_sentiment_summary 
        WHERE trade_date < ? 
        ORDER BY trade_date DESC LIMIT 60
    """, (dt_str,)).fetchall()

    crowd_zscore = 0.0
    if len(hist_crowd) >= 15:
        c_vals = [r[0] for r in hist_crowd if r[0] is not None]
        c_mean = float(np.mean(c_vals))
        c_std = float(np.std(c_vals))
        if c_std > 0.01:
            crowd_zscore = round((crowding_val - c_mean) / c_std, 2)

    # 7. Pro & FII Alignment Flag
    pro_fii_aligned = 1 if (fii_net_fut > 0 and pro_net_fut > 0) or (fii_net_fut < 0 and pro_net_fut < 0) else 0

    # 8. Adaptive Regime & Reversal Setup Detection
    smart_bias = "NEUTRAL"
    reversal_setup = "NONE"
    inst_regime = "BALANCED"

    if fii_long_pct_zscore <= -1.75 and crowd_zscore >= 1.5:
        smart_bias = "EXTREME_BULLISH_CONTRARIAN"
        reversal_setup = "CAPITULATION_BOTTOM_REVERSAL"
        inst_regime = "ACCUMULATION_SQUEEZE"
    elif fii_long_pct_zscore <= -1.0 or (fii_fut_1d_change > 15000 and fii_long_pct < 40.0):
        smart_bias = "BULLISH_ACCUMULATION"
        reversal_setup = "SHORT_COVERING_POTENTIAL"
        inst_regime = "BULLISH_EXPANSION"
    elif fii_long_pct_zscore >= 1.75 and crowd_zscore <= -1.5:
        smart_bias = "EXTREME_BEARISH_CONTRARIAN"
        reversal_setup = "EXHAUSTION_TOP_REVERSAL"
        inst_regime = "DISTRIBUTION_CASCADE"
    elif fii_long_pct_zscore >= 1.0 or (fii_fut_1d_change < -15000 and fii_long_pct > 60.0):
        smart_bias = "BEARISH_DISTRIBUTION"
        reversal_setup = "LONG_UNWINDING_POTENTIAL"
        inst_regime = "BEARISH_EXPANSION"
    elif fii_notional_cr > 2000.0 and pro_notional_cr > 1000.0:
        smart_bias = "BULLISH_CONTINUATION"
        inst_regime = "INSTITUTIONAL_BID"
    elif fii_notional_cr < -2000.0 and pro_notional_cr < -1000.0:
        smart_bias = "BEARISH_CONTINUATION"
        inst_regime = "INSTITUTIONAL_SUPPLY"

    # Static guardrails fallback if not enough history
    if smart_bias == "NEUTRAL":
        if fii_long_pct <= 20.0 and client_net_puts > 150000:
            smart_bias = "EXTREME_BULLISH_CONTRARIAN"
            reversal_setup = "CAPITULATION_BOTTOM_REVERSAL"
        elif fii_long_pct <= 25.0:
            smart_bias = "BULLISH_ACCUMULATION"
            reversal_setup = "SHORT_COVERING_POTENTIAL"
        elif fii_long_pct >= 75.0 and client_net_calls > 150000:
            smart_bias = "EXTREME_BEARISH_CONTRARIAN"
            reversal_setup = "EXHAUSTION_TOP_REVERSAL"
        elif fii_long_pct >= 70.0:
            smart_bias = "BEARISH_DISTRIBUTION"
            reversal_setup = "LONG_UNWINDING_POTENTIAL"

    conn.execute("""
        INSERT OR REPLACE INTO participant_sentiment_summary
            (trade_date, fii_net_index_futures, fii_index_long_pct,
             client_net_index_calls, client_net_index_puts, pro_net_index_calls,
             smart_money_bias, reversal_setup,
             fii_net_stock_futures, fii_net_notional_delta_cr, pro_net_notional_delta_cr, client_net_notional_delta_cr,
             fii_long_pct_60d_zscore, crowding_zscore, fii_fut_1d_change, fii_fut_5d_change, pro_fii_aligned, institutional_regime)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        dt_str, fii_net_fut, fii_long_pct,
        client_net_calls, client_net_puts, pro_net_calls,
        smart_bias, reversal_setup,
        fii_net_stk_fut, fii_notional_cr, pro_notional_cr, client_notional_cr,
        fii_long_pct_zscore, crowd_zscore, fii_fut_1d_change, fii_fut_5d_change, pro_fii_aligned, inst_regime
    ))

    conn.commit()
    try:
        from core.tracker import handle_participant_oi_drip
        handle_participant_oi_drip(dt_str, fii_long_pct, conn=conn)
    except Exception as _e:
        pass
    return True

def backfill_participant_oi(conn: sqlite3.Connection, lookback_days: int = 60) -> int:
    # Find active NSE Equity trading days in daily_prices using NIFTY50 anchor
    rows = conn.execute("""
        SELECT DISTINCT trade_date FROM daily_prices
        WHERE symbol = 'NIFTY50'
          AND trade_date >= date('now', ?)
        ORDER BY trade_date ASC
    """, (f"-{lookback_days} days",)).fetchall()

    existing = {r[0] for r in conn.execute(
        "SELECT DISTINCT trade_date FROM participant_oi UNION SELECT trade_date FROM participant_oi_checked_dates"
    ).fetchall()}

    today = date.today()
    now_hour_min = datetime.now().hour * 60 + datetime.now().minute
    # NSE releases participant OI ~19:15 IST; before that, today's file will 404
    can_fetch_today = now_hour_min >= (19 * 60 + 15)

    target_dates = []
    for r in rows:
        d = datetime.strptime(r[0], "%Y-%m-%d").date()
        if r[0] in existing:
            continue
        if d.weekday() >= 5:  # Skip weekends
            continue
        if d == today and not can_fetch_today:
            continue
        target_dates.append(d)

    if not target_dates:
        print("  [INFO] Participant OI is already up-to-date!", flush=True)
        return 0

    print(f"  [INFO] Found {len(target_dates)} missing trading days for Participant OI. Fetching from NSE...", flush=True)
    saved = 0
    for idx, d in enumerate(target_dates):
        df = fetch_participant_csv(d)
        d_str = d.strftime("%Y-%m-%d")
        if df is not None:
            ok = parse_and_save_participant_data(conn, d, df)
            if ok:
                saved += 1
                conn.execute("INSERT OR REPLACE INTO participant_oi_checked_dates (trade_date, status) VALUES (?, 'FOUND')", (d_str,))
                conn.commit()
                print(f"    [{idx+1}/{len(target_dates)}] {d_str}: Saved FII/DII/Client OI", flush=True)
        else:
            # If past date has no archive on NSE, mark as NO_ARCHIVE so we don't query 404 every day
            if d < today:
                conn.execute("INSERT OR REPLACE INTO participant_oi_checked_dates (trade_date, status) VALUES (?, 'NO_ARCHIVE')", (d_str,))
                conn.commit()
        time.sleep(0.4)
    return saved

def main():
    parser = argparse.ArgumentParser(description="Download NSE Participant-Wise Open Interest")
    parser.add_argument("--days", type=int, default=60, help="Days to check for missing participant OI")
    parser.add_argument("--date", type=str, help="Specific trade date (YYYY-MM-DD)")
    args = parser.parse_args()

    print("=" * 60)
    print("  NSE Participant-Wise Open Interest Downloader")
    print("=" * 60)

    conn = sqlite3.connect(DB_PATH, timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")
    init_participant_tables(conn)

    if args.date:
        d = datetime.strptime(args.date, "%Y-%m-%d").date()
        df = fetch_participant_csv(d)
        if df is not None:
            ok = parse_and_save_participant_data(conn, d, df)
            print(f"  Single Date {args.date}: {'SUCCESS' if ok else 'FAILED'}")
        else:
            print(f"  Single Date {args.date}: No data from NSE archives.")
    else:
        saved = backfill_participant_oi(conn, lookback_days=args.days)
        print(f"\n  Done: Backfilled {saved} trading days of Participant OI.")

    conn.close()
    print("=" * 60)

if __name__ == "__main__":
    main()
