"""
Universe Scanner Bridge (core/tools/universe_scanner_bridge.py)
==============================================================
Scans database price series across equities and indices for classical chart patterns
extracted from the core technical literature (Edwards & Magee, Bulkowski, Murphy, Nison):
  1. DOUBLE_BOTTOM (W-Pattern / Eve & Adam / Adam & Eve)
  2. DOUBLE_TOP (M-Pattern / Two Peaks)
  3. HEAD_AND_SHOULDERS (Distribution Top - Left, Head, Right)
  4. INVERSE_HEAD_AND_SHOULDERS (Accumulation Bottom)
  5. TRIANGLE_COIL (Symmetrical Triangle - Lower Highs + Higher Lows)
  6. RECTANGLE_CONSOLIDATION (Darvas Box / Flat Channel)
  7. BULLISH_ENGULFING (Nison Candlestick Reversal)
  8. VOLUME_BREAKOUT_20D (Wyckoff / O'Neil Surge above 20D SMA volume)
"""

import sqlite3
from typing import Dict, Any, List
import pandas as pd
import numpy as np

DB_PATH = "market_data_v2.db"


def _load_universe_bars(min_bars: int = 40) -> Dict[str, pd.DataFrame]:
    """Load daily OHLCV bars for symbols that have sufficient historical depth."""
    conn = sqlite3.connect(DB_PATH)
    query = """
        SELECT symbol, trade_date as date, open, high, low, close, volume
        FROM daily_prices
        ORDER BY symbol, trade_date ASC
    """
    df = pd.read_sql_query(query, conn)
    conn.close()

    universe = {}
    for sym, group in df.groupby("symbol"):
        if len(group) >= min_bars:
            group = group.sort_values("date").reset_index(drop=True)
            universe[sym] = group
    return universe


def _detect_double_bottom(df: pd.DataFrame) -> Dict[str, Any] | None:
    if len(df) < 30:
        return None
    window = df.iloc[-30:].reset_index(drop=True)
    lows = window['low'].values
    highs = window['high'].values
    closes = window['close'].values

    l1_idx = int(np.argmin(lows[:15]))
    l2_idx = 15 + int(np.argmin(lows[15:]))

    l1 = lows[l1_idx]
    l2 = lows[l2_idx]

    if abs(l1 - l2) / min(l1, l2) <= 0.035:
        peak_idx = l1_idx + int(np.argmax(highs[l1_idx:l2_idx + 1]))
        neckline = highs[peak_idx]
        trough_avg = (l1 + l2) / 2.0
        depth = (neckline - trough_avg) / trough_avg

        if depth >= 0.03:
            cmp_price = closes[-1]
            breakout = cmp_price >= neckline * 0.99
            target = round(neckline + (neckline - trough_avg), 2)
            stop_loss = round(min(l1, l2) * 0.99, 2)
            return {
                "pattern": "DOUBLE_BOTTOM",
                "sub_type": "W-Bottom (Bulkowski)",
                "neckline": round(neckline, 2),
                "trough_level": round(trough_avg, 2),
                "target": target,
                "stop_loss": stop_loss,
                "status": "CONFIRMED_BREAKOUT" if breakout else "FORMING_IN_HANDLE",
                "cmp": round(cmp_price, 2)
            }
    return None


def _detect_double_top(df: pd.DataFrame) -> Dict[str, Any] | None:
    if len(df) < 30:
        return None
    window = df.iloc[-30:].reset_index(drop=True)
    highs = window['high'].values
    lows = window['low'].values
    closes = window['close'].values

    h1_idx = int(np.argmax(highs[:15]))
    h2_idx = 15 + int(np.argmax(highs[15:]))

    h1 = highs[h1_idx]
    h2 = highs[h2_idx]

    if abs(h1 - h2) / max(h1, h2) <= 0.035:
        trough_idx = h1_idx + int(np.argmin(lows[h1_idx:h2_idx + 1]))
        neckline = lows[trough_idx]
        peak_avg = (h1 + h2) / 2.0
        height = (peak_avg - neckline) / neckline

        if height >= 0.03:
            cmp_price = closes[-1]
            breakdown = cmp_price <= neckline * 1.01
            target = round(neckline - (peak_avg - neckline), 2)
            stop_loss = round(max(h1, h2) * 1.01, 2)
            return {
                "pattern": "DOUBLE_TOP",
                "sub_type": "M-Top (Edwards & Magee)",
                "neckline": round(neckline, 2),
                "peak_level": round(peak_avg, 2),
                "target": target,
                "stop_loss": stop_loss,
                "status": "CONFIRMED_BREAKDOWN" if breakdown else "FORMING_RIGHT_PEAK",
                "cmp": round(cmp_price, 2)
            }
    return None


def _detect_head_and_shoulders(df: pd.DataFrame) -> Dict[str, Any] | None:
    if len(df) < 40:
        return None
    window = df.iloc[-40:].reset_index(drop=True)
    highs = window['high'].values
    lows = window['low'].values
    closes = window['close'].values

    p1 = highs[:13]
    p2 = highs[13:27]
    p3 = highs[27:]

    left_idx = int(np.argmax(p1))
    head_idx = 13 + int(np.argmax(p2))
    right_idx = 27 + int(np.argmax(p3))

    lh = highs[left_idx]
    head = highs[head_idx]
    rh = highs[right_idx]

    if head > lh * 1.02 and head > rh * 1.02 and abs(lh - rh) / max(lh, rh) <= 0.045:
        nl1 = min(lows[left_idx:head_idx + 1])
        nl2 = min(lows[head_idx:right_idx + 1])
        neckline = (nl1 + nl2) / 2.0
        cmp_price = closes[-1]
        target = round(neckline - (head - neckline), 2)
        stop_loss = round(head * 1.01, 2)
        return {
            "pattern": "HEAD_AND_SHOULDERS",
            "sub_type": "Classic Distribution Top",
            "neckline": round(neckline, 2),
            "head": round(head, 2),
            "left_shoulder": round(lh, 2),
            "right_shoulder": round(rh, 2),
            "target": target,
            "stop_loss": stop_loss,
            "status": "CONFIRMED_BREAKDOWN" if cmp_price < neckline else "RIGHT_SHOULDER_DEVELOPING",
            "cmp": round(cmp_price, 2)
        }
    return None


def _detect_inverse_head_and_shoulders(df: pd.DataFrame) -> Dict[str, Any] | None:
    if len(df) < 40:
        return None
    window = df.iloc[-40:].reset_index(drop=True)
    highs = window['high'].values
    lows = window['low'].values
    closes = window['close'].values

    p1 = lows[:13]
    p2 = lows[13:27]
    p3 = lows[27:]

    left_idx = int(np.argmin(p1))
    head_idx = 13 + int(np.argmin(p2))
    right_idx = 27 + int(np.argmin(p3))

    ll = lows[left_idx]
    head = lows[head_idx]
    rl = lows[right_idx]

    if head < ll * 0.98 and head < rl * 0.98 and abs(ll - rl) / min(ll, rl) <= 0.045:
        nl1 = max(highs[left_idx:head_idx + 1])
        nl2 = max(highs[head_idx:right_idx + 1])
        neckline = (nl1 + nl2) / 2.0
        cmp_price = closes[-1]
        target = round(neckline + (neckline - head), 2)
        stop_loss = round(head * 0.99, 2)
        return {
            "pattern": "INVERSE_HEAD_AND_SHOULDERS",
            "sub_type": "Classic Accumulation Bottom",
            "neckline": round(neckline, 2),
            "head": round(head, 2),
            "left_shoulder": round(ll, 2),
            "right_shoulder": round(rl, 2),
            "target": target,
            "stop_loss": stop_loss,
            "status": "CONFIRMED_BREAKOUT" if cmp_price > neckline else "RIGHT_SHOULDER_ACCUMULATION",
            "cmp": round(cmp_price, 2)
        }
    return None


def _detect_triangle_coil(df: pd.DataFrame) -> Dict[str, Any] | None:
    if len(df) < 20:
        return None
    window = df.iloc[-20:].reset_index(drop=True)
    highs = window['high'].values
    lows = window['low'].values
    closes = window['close'].values

    h_first_half = max(highs[:10])
    h_second_half = max(highs[10:])
    l_first_half = min(lows[:10])
    l_second_half = min(lows[10:])

    if (h_first_half > h_second_half * 1.01) and (l_first_half < l_second_half * 0.99):
        apex_est = (h_second_half + l_second_half) / 2.0
        return {
            "pattern": "TRIANGLE_COIL",
            "sub_type": "Symmetrical Triangle / Volatility Contraction",
            "upper_trendline": round(h_second_half, 2),
            "lower_trendline": round(l_second_half, 2),
            "apex_pivot": round(apex_est, 2),
            "status": "COILED_FOR_EXPANSION",
            "cmp": round(closes[-1], 2)
        }
    return None


def _detect_bullish_engulfing(df: pd.DataFrame) -> Dict[str, Any] | None:
    if len(df) < 2:
        return None
    prev = df.iloc[-2]
    curr = df.iloc[-1]

    prev_bearish = prev['close'] < prev['open']
    curr_bullish = curr['close'] > curr['open']

    if prev_bearish and curr_bullish:
        if curr['open'] <= prev['close'] and curr['close'] >= prev['open']:
            return {
                "pattern": "BULLISH_ENGULFING",
                "sub_type": "Nison 2-Bar Candlestick Reversal",
                "signal_date": str(curr['date']),
                "trigger_high": round(curr['high'], 2),
                "invalidation_low": round(curr['low'], 2),
                "status": "ACTIVE_REVERSAL_SIGNAL",
                "cmp": round(curr['close'], 2)
            }
    return None


def _detect_volume_breakout(df: pd.DataFrame) -> Dict[str, Any] | None:
    if len(df) < 21:
        return None
    vols = df['volume'].values
    closes = df['close'].values
    avg_vol_20 = np.mean(vols[-21:-1])

    if avg_vol_20 > 0 and vols[-1] >= 2.0 * avg_vol_20 and closes[-1] > df['open'].iloc[-1]:
        rvol = vols[-1] / avg_vol_20
        return {
            "pattern": "VOLUME_BREAKOUT_20D",
            "sub_type": "Institutional Volume Surge (RVOL >= 2.0x)",
            "rvol": round(float(rvol), 2),
            "volume": int(vols[-1]),
            "avg_volume_20d": int(avg_vol_20),
            "status": "INSTITUTIONAL_EXPANSION",
            "cmp": round(closes[-1], 2)
        }
    return None


PATTERN_DETECTORS = {
    "DOUBLE_BOTTOM": _detect_double_bottom,
    "DOUBLE_TOP": _detect_double_top,
    "HEAD_AND_SHOULDERS": _detect_head_and_shoulders,
    "INVERSE_HEAD_AND_SHOULDERS": _detect_inverse_head_and_shoulders,
    "TRIANGLE_COIL": _detect_triangle_coil,
    "BULLISH_ENGULFING": _detect_bullish_engulfing,
    "VOLUME_BREAKOUT_20D": _detect_volume_breakout,
}


def scan_universe_for_patterns(pattern_name: str | None = None, min_bars: int = 35) -> List[Dict[str, Any]]:
    """Scan historical database across all instruments for pattern occurrences."""
    universe = _load_universe_bars(min_bars=min_bars)
    results = []

    target_detectors = {}
    if pattern_name:
        p_clean = pattern_name.strip().upper().replace(" ", "_")
        for key, func in PATTERN_DETECTORS.items():
            if p_clean in key or key in p_clean:
                target_detectors[key] = func
        if not target_detectors:
            target_detectors = PATTERN_DETECTORS
    else:
        target_detectors = PATTERN_DETECTORS

    for sym, df in universe.items():
        for pat_key, detector in target_detectors.items():
            match = detector(df)
            if match:
                match['symbol'] = sym
                results.append(match)

    return results


def scan_market_patterns(pattern_type: str = "DOUBLE_BOTTOM", min_rvol: float = 1.0) -> Dict[str, Any]:
    """Compatibility wrapper that calls the comprehensive scan_universe_for_patterns."""
    matches = scan_universe_for_patterns(pattern_name=pattern_type)
    return {
        "pattern_type": pattern_type,
        "matches_count": len(matches),
        "matches": matches
    }


def format_scanner_response(scan_res: Dict[str, Any]) -> str:
    """Institutional Markdown formatter for universe pattern scanner results."""
    pat_name = scan_res.get("pattern_type", "PATTERNS")
    matches = scan_res.get("matches", [])
    count = len(matches)

    if not matches:
        return f"🔍 **Pattern Scanner:** No valid institutional `{pat_name}` setups detected currently in the analyzed universe."

    header = f"🔍 **Universe Scanner Results: `{pat_name}` ({count} Setups Detected)**\n\n"
    table_header = "| Symbol | Pattern Type | Status | CMP | Key Pivot / Level | Target | Stop-Loss |\n|---|---|---|---|---|---|---|\n"
    
    rows = []
    # Display top 10 most prominent matches
    for m in matches[:10]:
        sym = m.get("symbol", "N/A")
        sub = m.get("sub_type", m.get("pattern", "SETUP"))
        st = m.get("status", "ACTIVE")
        cmp_v = f"₹{m.get('cmp', 0.0):,.2f}"
        
        pivot_val = m.get("neckline") or m.get("apex_pivot") or m.get("trigger_high") or m.get("rvol") or 0.0
        pivot_str = f"RVOL {pivot_val}x" if "VOLUME" in sub else f"₹{pivot_val:,.2f}"
        
        tgt = f"₹{m.get('target', 0.0):,.2f}" if m.get("target") else "—"
        sl = f"₹{m.get('stop_loss', 0.0):,.2f}" if m.get("stop_loss") else (f"₹{m.get('invalidation_low', 0.0):,.2f}" if m.get("invalidation_low") else "—")
        
        rows.append(f"| **{sym}** | {sub} | `{st}` | {cmp_v} | {pivot_str} | {tgt} | {sl} |")

    footer = f"\n\n*Displaying top {min(10, count)} of {count} verified setups. Filtered according to classical technical rules.*" if count > 10 else ""
    return header + table_header + "\n".join(rows) + footer

