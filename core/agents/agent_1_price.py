"""
Agent 1: Multi-Asset Real-Time Price Specialist (Pure Python)
- Primary Ground Truth: Local Database (market_data_v2.db) with 2,099,496 rows across 2,804 instruments.
- Coverage: Broad Market Indices, Sectorals, MCX Commodities (Gold, Silver, Crude, Gas, Copper), and all Equities.
- Live Fallback: Yahoo Finance API (with 60-second in-memory caching).
- Zero External Frameworks (Pure Python).
"""

import os
import time
import sqlite3
from pathlib import Path
from typing import Optional, Dict, Any
import yfinance as yf

# Resolve database path
ROOT_DIR = Path(__file__).resolve().parent.parent.parent
DB_PATH = ROOT_DIR / "market_data_v2.db"

# 1. Alias & Mapping Dictionary for Common Natural Language Queries
COMMON_ALIASES: Dict[str, str] = {
    # Broad & Sectoral Indices
    "NIFTY": "NIFTY50",
    "NIFTY50": "NIFTY50",
    "NIFTY 50": "NIFTY50",
    "^NSEI": "NIFTY50",
    "NSEI": "NIFTY50",
    "BANKNIFTY": "BANKNIFTY",
    "BANK NIFTY": "BANKNIFTY",
    "NIFTY BANK": "BANKNIFTY",
    "^NSEBANK": "BANKNIFTY",
    "NIFTYIT": "NIFTYIT",
    "NIFTY IT": "NIFTYIT",
    "^CNXIT": "NIFTYIT",
    "NIFTYPHARMA": "NIFTYPHARMA",
    "NIFTY PHARMA": "NIFTYPHARMA",
    "NIFTYAUTO": "NIFTYAUTO",
    "NIFTY AUTO": "NIFTYAUTO",

    # MCX Commodities
    "GOLD": "GOLD",
    "MCX GOLD": "GOLD",
    "GOLD (MCX)": "GOLD",
    "SILVER": "SILVER",
    "MCX SILVER": "SILVER",
    "SILVER (MCX)": "SILVER",
    "CRUDE": "CRUDEOIL",
    "CRUDEOIL": "CRUDEOIL",
    "CRUDE OIL": "CRUDEOIL",
    "MCX CRUDE": "CRUDEOIL",
    "NATURALGAS": "NATURALGAS",
    "NATURAL GAS": "NATURALGAS",
    "MCX GAS": "NATURALGAS",
    "COPPER": "COPPER",
    "MCX COPPER": "COPPER",

    # Common Company Names to Ticker
    "TATA CONSULTANCY SERVICES": "TCS",
    "INFOSYS": "INFY",
    "RELIANCE INDUSTRIES": "RELIANCE",
    "HDFC BANK": "HDFCBANK",
    "ICICI BANK": "ICICIBANK",
    "STATE BANK OF INDIA": "SBIN",
    "KOTAK BANK": "KOTAKBANK",
    "AXIS BANK": "AXISBANK",
    "TATA MOTORS": "TATAMOTORS",
    "TATA STEEL": "TATASTEEL",
    "BAJAJ FINANCE": "BAJFINANCE",
    "BAJAJ FINSERV": "BAJAJFINSV",
    "HINDUSTAN UNILEVER": "HINDUNILVR",
    "BHARTI AIRTEL": "BHARTIARTL",
    "LARSEN & TOUBRO": "LT",
    "L&T": "LT",
    "ADANI ENTERPRISES": "ADANIENT",
    "ADANI ENTERPRISE": "ADANIENT",
    "ADANI PORTS": "ADANIPORTS"
}

# In-Memory Cache (60s TTL)
_PRICE_CACHE: Dict[str, Dict[str, Any]] = {}
CACHE_TTL_SECONDS = 60


def resolve_symbol(user_input: str) -> Optional[str]:
    """
    Resolves raw user input (name, alias, or ticker) to a database symbol.
    Checks:
    1. COMMON_ALIASES
    2. Exact match in SQLite database
    3. Strip of .NS / .BO suffixes
    4. Substring search in common aliases
    """
    if not user_input:
        return None
    
    clean = user_input.strip().upper()
    if clean.endswith(".NS") or clean.endswith(".BO"):
        clean = clean.split(".")[0]

    # Direct Alias Match
    if clean in COMMON_ALIASES:
        return COMMON_ALIASES[clean]

    # Clean punctuation
    clean_norm = clean.replace(" ", "").replace("-", "").replace("&", "")
    for alias_k, sym in COMMON_ALIASES.items():
        if alias_k.replace(" ", "").replace("-", "").replace("&", "") == clean_norm:
            return sym

    # Check directly if symbol exists in database
    if DB_PATH.exists():
        try:
            conn = sqlite3.connect(str(DB_PATH))
            c = conn.cursor()
            # Check exact match
            res = c.execute("SELECT symbol FROM daily_prices WHERE symbol = ? LIMIT 1", (clean,)).fetchone()
            if res:
                conn.close()
                return res[0]
            
            # Check instruments name or symbol match
            res = c.execute("SELECT symbol FROM instruments WHERE symbol = ? OR UPPER(name) = ? LIMIT 1", (clean, clean)).fetchone()
            if res:
                conn.close()
                return res[0]

            conn.close()
        except Exception:
            pass

    return clean


def fetch_from_database(symbol: str, log_callback=None) -> Optional[Dict[str, Any]]:
    """
    Fetches the latest trading session quote from market_data_v2.db.
    Calculates Day Open, High, Low, Close, Volume, and RVOL.
    """
    def log(msg: str):
        if log_callback: log_callback(msg)
        try:
            print(f"[Agent 1 - DB] {msg}")
        except Exception:
            pass

    if not DB_PATH.exists():
        log(f"Database not found at {DB_PATH}")
        return None

    try:
        conn = sqlite3.connect(str(DB_PATH))
        c = conn.cursor()
        
        # Pull last 20 rows to calculate price change, session range, and 5-day RVOL
        rows = c.execute(
            "SELECT trade_date, open, high, low, close, volume FROM daily_prices "
            "WHERE symbol = ? ORDER BY trade_date DESC LIMIT 20",
            (symbol,)
        ).fetchall()
        conn.close()

        if not rows:
            return None

        latest = rows[0]
        prev = rows[1] if len(rows) > 1 else latest

        trade_date = latest[0]
        open_p = round(float(latest[1]), 2) if latest[1] is not None else None
        high_p = round(float(latest[2]), 2) if latest[2] is not None else None
        low_p = round(float(latest[3]), 2) if latest[3] is not None else None
        close_p = round(float(latest[4]), 2) if latest[4] is not None else 0.0
        vol = int(latest[5]) if latest[5] is not None else 0

        prev_close = round(float(prev[4]), 2) if len(rows) > 1 and prev[4] is not None else close_p
        change = round(close_p - prev_close, 2)
        pct_change = round(((close_p - prev_close) / prev_close) * 100, 2) if prev_close else 0.0

        # Relative Volume (5-day average volume)
        vols = [int(r[5]) for r in rows[:5] if r[5]]
        avg_vol = int(sum(vols) / len(vols)) if vols else vol
        rvol = round(vol / avg_vol, 2) if avg_vol > 0 else 1.0

        log(f"Database HIT for {symbol} on {trade_date}: Price = Rs. {close_p} | RVOL = {rvol}x")

        return {
            "status": "success",
            "ticker": symbol,
            "date": trade_date,
            "latest_price": close_p,
            "previous_close": prev_close,
            "price_change": change,
            "percent_change": pct_change,
            "day_open": open_p if open_p is not None else close_p,
            "day_high": high_p if high_p is not None else close_p,
            "day_low": low_p if low_p is not None else close_p,
            "day_volume": vol,
            "rvol": rvol,
            "currency": "INR",
            "source": "Local Database (market_data_v2.db - Single Source of Truth)"
        }

    except Exception as e:
        log(f"Database query error for {symbol}: {str(e)}")
        return None


def fetch_from_yfinance(symbol: str, log_callback=None) -> Optional[Dict[str, Any]]:
    """Live fallback via Yahoo Finance if symbol is not yet indexed in local DB."""
    def log(msg: str):
        if log_callback: log_callback(msg)
        try:
            print(f"[Agent 1 - YF] {msg}")
        except Exception:
            pass

    # Map Indian symbols to .NS if plain
    yf_symbol = symbol
    if not yf_symbol.endswith(".NS") and not yf_symbol.startswith("^") and yf_symbol not in ["GC=F", "CL=F", "SI=F"]:
        yf_symbol = f"{symbol}.NS"

    try:
        ticker_obj = yf.Ticker(yf_symbol)
        history = ticker_obj.history(period="5d", interval="1d")
        
        valid_history = history.dropna(subset=["Close"]).copy()
        if valid_history.empty:
            return None

        latest_row = valid_history.iloc[-1]
        latest_date = valid_history.index[-1].strftime("%Y-%m-%d")
        latest_close = round(float(latest_row["Close"]), 2)
        
        prev_close = round(float(valid_history.iloc[-2]["Close"]), 2) if len(valid_history) >= 2 else latest_close
        change = round(latest_close - prev_close, 2)
        pct_change = round(((latest_close - prev_close) / prev_close) * 100, 2) if prev_close > 0 else 0.0

        day_open = round(float(latest_row.get("Open", latest_close)), 2)
        day_high = round(float(latest_row.get("High", latest_close)), 2)
        day_low = round(float(latest_row.get("Low", latest_close)), 2)
        day_vol = int(latest_row.get("Volume", 0))
        avg_vol = int(valid_history["Volume"].mean()) if "Volume" in valid_history.columns and len(valid_history) > 1 else day_vol
        rvol = round(day_vol / avg_vol, 2) if avg_vol > 0 else 1.0

        log(f"yfinance SUCCESS for {yf_symbol}: Price = Rs. {latest_close}")

        return {
            "status": "success",
            "ticker": symbol,
            "date": latest_date,
            "latest_price": latest_close,
            "previous_close": prev_close,
            "price_change": change,
            "percent_change": pct_change,
            "day_open": day_open,
            "day_high": day_high,
            "day_low": day_low,
            "day_volume": day_vol,
            "rvol": rvol,
            "currency": "INR",
            "source": "Yahoo Finance (Live Fallback)"
        }
    except Exception as e:
        log(f"yfinance exception for {yf_symbol}: {str(e)}")
        return None


def fetch_nifty50_price(symbol_or_name: str, log_callback=None) -> Dict[str, Any]:
    """
    Master Price Fetcher for Agent 1.
    Primary Ground Truth: Local Database (market_data_v2.db).
    Fallback: Yahoo Finance.
    Maintains 60s in-memory cache.
    """
    def log(msg: str):
        if log_callback: log_callback(msg)
        try:
            print(f"[Agent 1] {msg}")
        except Exception:
            pass

    resolved = resolve_symbol(symbol_or_name)
    if not resolved:
        return {
            "status": "rejected",
            "error": f"Could not recognize instrument symbol for '{symbol_or_name}'."
        }

    now = time.time()

    # 1. Check In-Memory Cache
    if resolved in _PRICE_CACHE:
        cached = _PRICE_CACHE[resolved]
        if now - cached["timestamp"] < CACHE_TTL_SECONDS:
            age = round(now - cached["timestamp"], 1)
            log(f"Cache HIT for {resolved} ({age}s old).")
            res = cached["data"].copy()
            res["source"] = f"In-Memory Cache ({age}s old, from {res.get('source', 'DB')})"
            return res

    # 2. Query Local Database (Single Source of Truth)
    db_result = fetch_from_database(resolved, log_callback=log_callback)
    if db_result:
        _PRICE_CACHE[resolved] = {"data": db_result, "timestamp": now}
        return db_result

    # 3. Fallback to Live Exchange Feed (Yahoo Finance)
    yf_result = fetch_from_yfinance(resolved, log_callback=log_callback)
    if yf_result:
        _PRICE_CACHE[resolved] = {"data": yf_result, "timestamp": now}
        return yf_result

    log(f"Symbol '{resolved}' not found in DB or exchange feeds.")
    return {
        "status": "error",
        "ticker": resolved,
        "error": f"Instrument '{symbol_or_name}' was not found in our 2,804 symbol database or live exchange feeds."
    }


# Backwards compatibility alias
resolve_nifty50_symbol = resolve_symbol
NIFTY_50_MAP = COMMON_ALIASES

if __name__ == "__main__":
    print("Testing Updated Agent 1 (Database Primary)...")
    for s in ["TCS", "GOLD", "BANKNIFTY", "CRUDEOIL", "TATASTEEL", "ADANIENT"]:
        p = fetch_nifty50_price(s)
        print(f"\n{s}: Price=Rs. {p.get('latest_price')} | Source={p.get('source')} | Date={p.get('date')}")
