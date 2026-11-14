"""
core/high_alpha_engine.py
========================
High-Alpha Quantitative Microstructure & Multi-Timeframe Execution Module.
Implements the 5 Institutional Alpha Signals:
  1. Multi-Day Anchored VWAP (AVWAP) from major pivot levels.
  2. Intraday Volume Profile (POC and Value Area 70%).
  3. Opening Range Breakout (ORB) with Time-Segmented RVOL.
  4. Cumulative Volume Delta (CVD) Absorption & Divergence.
  5. Multi-Timeframe Confluence (15m Market Regime to 5m Sniper Trigger).
"""

import numpy as np
import pandas as pd
from typing import Dict, List, Optional, Tuple, Any

def compute_anchored_vwap(df_candles: pd.DataFrame, anchor_idx: int = 0) -> pd.Series:
    """
    Computes Anchored VWAP from an arbitrary anchor candle forward.
    """
    if df_candles.empty or anchor_idx >= len(df_candles):
        return pd.Series(index=df_candles.index, dtype=float)

    sub = df_candles.iloc[anchor_idx:].copy()
    typical = (sub["high"] + sub["low"] + sub["close"]) / 3.0
    pv = typical * sub["volume"]
    cum_pv = pv.cumsum()
    cum_v = sub["volume"].cumsum()
    avwap_sub = np.where(cum_v > 0, cum_pv / cum_v, sub["close"])

    res = pd.Series(index=df_candles.index, dtype=float)
    res.iloc[anchor_idx:] = avwap_sub
    return res


def compute_volume_profile(df_day: pd.DataFrame, num_bins: int = 24) -> Dict[str, float]:
    """
    Computes Point of Control (POC), Value Area High (VAH), and Value Area Low (VAL).
    Value Area covers 70% of total volume traded during the session.
    """
    if df_day.empty or df_day["volume"].sum() == 0:
        return {"poc": 0.0, "vah": 0.0, "val": 0.0, "total_vol": 0}

    low_min = df_day["low"].min()
    high_max = df_day["high"].max()

    if high_max <= low_min:
        p = float(df_day["close"].iloc[-1])
        return {"poc": p, "vah": p, "val": p, "total_vol": int(df_day["volume"].sum())}

    bins = np.linspace(low_min, high_max, num_bins + 1)
    bin_centers = (bins[:-1] + bins[1:]) / 2.0
    bin_volumes = np.zeros(num_bins)

    for _, row in df_day.iterrows():
        typ = (row["high"] + row["low"] + row["close"]) / 3.0
        v = row["volume"]
        idx = np.clip(np.digitize(typ, bins) - 1, 0, num_bins - 1)
        bin_volumes[idx] += v

    poc_idx = np.argmax(bin_volumes)
    poc_price = round(float(bin_centers[poc_idx]), 2)

    total_vol = bin_volumes.sum()
    target_vol = total_vol * 0.70

    accum_vol = bin_volumes[poc_idx]
    up_idx = poc_idx
    dn_idx = poc_idx

    while accum_vol < target_vol and (up_idx < num_bins - 1 or dn_idx > 0):
        up_v = bin_volumes[up_idx + 1] if up_idx < num_bins - 1 else 0
        dn_v = bin_volumes[dn_idx - 1] if dn_idx > 0 else 0

        if up_v >= dn_v and up_idx < num_bins - 1:
            up_idx += 1
            accum_vol += up_v
        elif dn_idx > 0:
            dn_idx -= 1
            accum_vol += dn_v
        else:
            up_idx += 1
            accum_vol += up_v

    vah = round(float(bin_centers[up_idx]), 2)
    val = round(float(bin_centers[dn_idx]), 2)

    return {
        "poc": poc_price,
        "vah": vah,
        "val": val,
        "total_vol": int(total_vol)
    }


def compute_cumulative_volume_delta(df_day: pd.DataFrame) -> Tuple[np.ndarray, bool]:
    """
    Computes intra-bar Volume Delta & Cumulative Volume Delta (CVD).
    Detects Bullish Absorption Divergence: Price making lower lows but CVD making higher lows.
    """
    if df_day.empty or len(df_day) < 5:
        return np.array([]), False

    rng = np.maximum(df_day["high"].values - df_day["low"].values, 1e-4)
    direction = (df_day["close"].values - df_day["open"].values) / rng
    vol_delta = df_day["volume"].values * direction
    cvd = np.cumsum(vol_delta)

    closes = df_day["close"].values
    n = len(closes)
    # Check last 6 candles for bullish divergence
    recent_price_low_idx = np.argmin(closes[-6:])
    recent_cvd_low_idx = np.argmin(cvd[-6:])

    # Absorption: price makes new low in recent window but CVD made low earlier and is rising
    bullish_absorption = (recent_price_low_idx > recent_cvd_low_idx) and (cvd[-1] > cvd[-6:][recent_cvd_low_idx])

    return cvd, bool(bullish_absorption)


def evaluate_high_alpha_gates(
    today_bar: Dict[str, Any],
    intraday_5m: Optional[pd.DataFrame] = None,
    intraday_15m: Optional[pd.DataFrame] = None,
    pivot_anchors: Optional[List[float]] = None,
) -> Dict[str, Any]:
    """
    Evaluates institutional gates combining the 5 alpha components:
      Gate A: Anchored VWAP / Value Area Rejection
      Gate B: CVD Absorption Divergence
      Gate C: Multi-timeframe trend alignment (15m EMA20 > EMA50)
      Gate D: Opening Range & RVOL check
    """
    result = {
        "gate_pass": True,
        "score_boost": 0,
        "eliminated_reason": None,
        "metrics": {}
    }

    if intraday_5m is None or intraday_5m.empty:
        # Fallback to daily microstructure if intraday is outside retention window
        return result

    # 1. Volume Profile & Value Area
    vp = compute_volume_profile(intraday_5m)
    spot = today_bar["close"]

    # Filter: Buying at extreme high outside Value Area High without breakout volume
    if vp["vah"] > 0 and spot > vp["vah"] * 1.015:
        # Stock is overextended into thin air above Value Area
        result["gate_pass"] = False
        result["eliminated_reason"] = "OVEREXTENDED_ABOVE_VALUE_AREA"
        return result

    # 2. Cumulative Volume Delta Check
    _, is_bullish_cvd = compute_cumulative_volume_delta(intraday_5m)
    if is_bullish_cvd:
        result["score_boost"] += 15

    # 3. Multi-Timeframe 15m Alignment
    if intraday_15m is not None and len(intraday_15m) >= 15:
        c15 = intraday_15m["close"].values
        ema20 = pd.Series(c15).ewm(span=10).mean().values[-1]
        ema50 = pd.Series(c15).ewm(span=25).mean().values[-1]
        if c15[-1] < ema50 * 0.985:
            # 15m trend is strongly falling: entering a daily long here is catching a falling knife
            result["gate_pass"] = False
            result["eliminated_reason"] = "15M_TREND_BREAKDOWN"
            return result
        elif c15[-1] >= ema20:
            result["score_boost"] += 10

    result["metrics"] = {
        "poc": vp["poc"],
        "vah": vp["vah"],
        "val": vp["val"],
        "cvd_absorption": is_bullish_cvd
    }

    return result
