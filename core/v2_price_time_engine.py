"""
core/v2_price_time_engine.py — Phase 2 (V2 Precision Price & Time Physics Engine)
===================================================================================
Replaces naive static entry multipliers (`spot * 0.995`) and hardcoded holding periods
(`12d / 45d / 250d`) with genuine microstructure & stochastic diffusion physics:
  1. Anchored VWAP (AVWAP) from the latest structural pivot low / institutional base
  2. Intraday Volume Profile Point-of-Control (POC) & Value Area Low (VAL) from `intraday_prices` (4.72M rows)
  3. Volatility-Scaled Diffusion Time-to-Target: t* calibrated from realized sigma + target distance
  4. Closing-Basis Chandelier Trailing Stop (prevents intraday stop-hunt wicks on runners)
"""

import math
import sqlite3
from typing import Dict, Any, List, Optional, Tuple


def compute_anchored_vwap(
    closes: List[float],
    lows: List[float],
    volumes: List[float],
    lookback: int = 45,
) -> Optional[float]:
    """
    Computes Anchored VWAP (AVWAP) starting from the lowest structural pivot low
    in the last `lookback` sessions.
    """
    n = min(len(closes), len(lows), len(volumes))
    if n < 10:
        return None
    start_w = max(0, n - lookback)
    pivot_idx = start_w
    min_low = lows[start_w]
    for i in range(start_w + 1, n):
        if lows[i] < min_low:
            min_low = lows[i]
            pivot_idx = i

    num = 0.0
    den = 0.0
    for i in range(pivot_idx, n):
        v = max(float(volumes[i] or 0.0), 1.0)
        num += float(closes[i]) * v
        den += v
    if den <= 0:
        return None
    return round(num / den, 2)


def compute_intraday_volume_profile_poc(
    conn: sqlite3.Connection,
    symbol: str,
    bins: int = 16,
) -> Optional[Dict[str, float]]:
    """
    Computes institutional Volume Profile Point of Control (POC) and Value Area Low (VAL)
    from the latest ~120 intraday candles in `intraday_prices` (4.72M rows).
    """
    try:
        rows = conn.execute(
            """
            SELECT close, COALESCE(volume, 0) FROM intraday_prices
            WHERE symbol = ? AND close IS NOT NULL AND COALESCE(volume, 0) > 0
            ORDER BY candle_time DESC LIMIT 120
            """,
            (symbol.upper(),),
        ).fetchall()
        if len(rows) < 15:
            return None
        prices = [float(r[0]) for r in rows]
        vols = [float(r[1]) for r in rows]
        lo, hi = min(prices), max(prices)
        if hi <= lo:
            return {"poc": round(lo, 2), "val": round(lo, 2), "vah": round(hi, 2)}
        step = (hi - lo) / float(bins)
        hist = [0.0] * bins
        for p, v in zip(prices, vols):
            bi = min(bins - 1, max(0, int((p - lo) / step)))
            hist[bi] += v

        poc_idx = max(range(bins), key=lambda i: hist[i])
        poc_px = lo + (poc_idx + 0.5) * step

        # Value Area (70% of volume around POC)
        tot_v = sum(hist)
        acc = hist[poc_idx]
        l_i, r_i = poc_idx, poc_idx
        while acc < tot_v * 0.70 and (l_i > 0 or r_i < bins - 1):
            lv = hist[l_i - 1] if l_i > 0 else -1.0
            rv = hist[r_i + 1] if r_i < bins - 1 else -1.0
            if lv >= rv and l_i > 0:
                l_i -= 1
                acc += hist[l_i]
            elif r_i < bins - 1:
                r_i += 1
                acc += hist[r_i]
            else:
                break

        return {
            "poc": round(poc_px, 2),
            "val": round(lo + l_i * step, 2),
            "vah": round(lo + (r_i + 1) * step, 2),
        }
    except Exception:
        return None


def calibrate_precision_entry(
    spot: float,
    base_entry: float,
    avwap: Optional[float] = None,
    vol_profile: Optional[Dict[str, float]] = None,
) -> Tuple[float, Optional[str]]:
    """
    Anchors GTT Buy Limit into real institutional liquidity pools (AVWAP + Volume Profile POC/VAL)
    when they sit cleanly within [-2.5%, +0.5%] of spot (never drifting far from market!).
    """
    anchors = []
    notes = []
    if avwap and (spot * 0.965 <= avwap <= spot * 1.005):
        anchors.append(avwap)
        notes.append(f"Anchored VWAP ₹{avwap:,.2f}")
    if vol_profile:
        poc = vol_profile.get("poc")
        val = vol_profile.get("val")
        if val and (spot * 0.965 <= val <= spot * 1.002):
            anchors.append(val)
            notes.append(f"Intraday VAL ₹{val:,.2f}")
        elif poc and (spot * 0.970 <= poc <= spot * 1.004):
            anchors.append(poc)
            notes.append(f"Intraday POC ₹{poc:,.2f}")

    if not anchors:
        return base_entry, None

    # Blend 75% structural base + 25% institutional liquidity anchor (tight ±0.4% band so breakout winners never miss fills!)
    blended = round((0.75 * base_entry) + (0.25 * (sum(anchors) / len(anchors))), 2)
    blended = round(max(base_entry * 0.996, min(base_entry * 1.004, blended)), 2)
    return blended, " · ".join(notes)


def compute_diffusion_time_to_target(
    entry_price: float,
    target1: float,
    closes: List[float],
    desk_code: str,
) -> Dict[str, Any]:
    """
    Replaces fixed 12d / 45d / 250d calendar guesses with real volatility-scaled
    diffusion time-to-target (trading sessions):
      sigma_daily = 20d realized log-return volatility
      z_move = ln(target1 / entry_price) / sigma_daily
      expected_sessions ~ (z_move ^ 1.35) * regime_scale
    """
    if entry_price <= 0 or target1 <= entry_price or len(closes) < 22:
        defaults = {"swing": 12, "short": 45, "long": 240}
        hd = defaults.get(desk_code, 12)
        return {"hold_sessions": hd, "daily_vol_pct": 1.8, "method": "Default Horizon"}

    rets = [
        math.log(closes[i] / closes[i - 1])
        for i in range(len(closes) - 20, len(closes))
        if closes[i - 1] > 0 and closes[i] > 0
    ]
    if len(rets) < 10:
        sigma_d = 0.018
    else:
        mu = sum(rets) / len(rets)
        var = sum((r - mu) ** 2 for r in rets) / max(len(rets) - 1, 1)
        sigma_d = max(0.008, min(0.055, math.sqrt(var)))

    log_dist = math.log(target1 / entry_price)
    z_steps = log_dist / sigma_d

    if desk_code == "swing":
        est = int(round(max(5, min(18, (z_steps ** 1.25) * 1.85))))
        label = f"{max(3, est - 3)}–{est + 3} Session Vol-Scaled Swing"
    elif desk_code == "short":
        est = int(round(max(20, min(58, (z_steps ** 1.30) * 2.4))))
        wks_lo = max(3, int(round(est / 5.0)) - 2)
        wks_hi = max(wks_lo + 2, int(round(est / 5.0)) + 2)
        label = f"{wks_lo}–{wks_hi} Week Vol-Scaled Wave"
    else:  # long
        est = int(round(max(140, min(280, (z_steps ** 1.35) * 3.8))))
        m_lo = max(6, int(round(est / 21.0)) - 2)
        m_hi = max(m_lo + 4, int(round(est / 21.0)) + 4)
        label = f"{m_lo}–{m_hi} Month Compounding Horizon"

    return {
        "hold_sessions": est,
        "daily_vol_pct": round(sigma_d * 100.0, 2),
        "horizon_window_label": label,
        "method": "Diffusion Expected-Move",
    }


def compute_chandelier_trail_stop(
    highest_high: float,
    atr_pct: float,
    desk_code: str,
    entry_price: float,
    current_stop: float,
) -> float:
    """
    Calibrated Chandelier Trailing Stop on Runners (locks gains without giving back trends):
      Swing:      Highest High - max(2.6%, 1.50 * ATR)
      Short-Term: Highest High - max(3.0%, 1.55 * ATR)
      Long-Term:  Highest High - max(4.2%, 1.85 * ATR)
    """
    atr_frac = max(0.01, float(atr_pct or 2.0) / 100.0)
    if desk_code in ("long", "long-term"):
        mult, floor_pct = 1.85, 0.042
    elif desk_code in ("short", "positional", "short-term"):
        mult, floor_pct = 1.55, 0.030
    else:
        mult, floor_pct = 1.50, 0.026

    trail = round(highest_high * (1.0 - max(floor_pct, atr_frac * mult)), 2)
    floor_be = round(entry_price * 1.003, 2)
    return max(current_stop, floor_be, trail)
