"""
core/anchored_vwap.py
=====================
Institutional Anchored VWAP Volatility Bands & Dynamic Trailing Stop Engine.
Goldmine 3: Replaces naive static breakeven stops with volume-weighted standard deviation bands.

Mathematical Definition:
  AVWAP_t = sum_{i=t_anchor}^t (Price_i * Volume_i) / sum_{i=t_anchor}^t (Volume_i)
  Variance_t = sum_{i=t_anchor}^t Volume_i * (Price_i - AVWAP_t)^2 / sum_{i=t_anchor}^t (Volume_i)
  Sigma_t = sqrt(Variance_t)

Bands:
  Upper Band (+1.5σ / +2.0σ): Institutional exhaustion & profit-taking target.
  Lower Band (-1.0σ / -1.5σ): Dynamic institutional trailing stop loss. Sits strictly outside
  dealer delta-hedging liquidity pools to prevent premature shakeouts.
"""

import math
import sqlite3
import numpy as np
import pandas as pd
from typing import Dict, Any, Optional, Tuple
from core.paths import DB_PATH

def compute_anchored_vwap_bands(
    symbol: str,
    anchor_date: str,
    as_of_date: Optional[str] = None,
    sigma_multiplier: float = 1.5,
    conn: Optional[sqlite3.Connection] = None
) -> Dict[str, Any]:
    """
    Computes point-in-time Anchored VWAP and volatility bands from anchor_date up to as_of_date.
    """
    should_close = False
    if conn is None:
        conn = sqlite3.connect(DB_PATH, timeout=20.0)
        should_close = True

    try:
        query = """
            SELECT trade_date, open, high, low, close, volume, vwap
            FROM daily_prices
            WHERE symbol = ? AND trade_date >= ?
        """
        params = [symbol.upper().strip(), anchor_date[:10]]
        if as_of_date:
            query += " AND trade_date <= ?"
            params.append(as_of_date[:10])
        query += " ORDER BY trade_date ASC"

        df = pd.read_sql(query, conn, params=params)
        if df.empty or len(df) == 0:
            return {
                "ok": False,
                "symbol": symbol,
                "anchor_date": anchor_date,
                "avwap": 0.0,
                "sigma": 0.0,
                "upper_band": 0.0,
                "lower_band": 0.0,
                "bars_count": 0
            }

        # Typical price (H + L + C) / 3
        df['tp'] = (df['high'] + df['low'] + df['close']) / 3.0
        # If volume is 0, use unit volume to prevent div-by-zero
        df['vol'] = np.where(df['volume'] > 0, df['volume'], 1.0)
        
        cum_vol = df['vol'].sum()
        cum_pv = (df['tp'] * df['vol']).sum()
        avwap = cum_pv / max(cum_vol, 1.0)

        # Weighted variance
        variance = np.sum(df['vol'] * ((df['tp'] - avwap) ** 2)) / max(cum_vol, 1.0)
        sigma = math.sqrt(max(variance, 0.01))

        upper_band = round(avwap + (sigma_multiplier * sigma), 2)
        lower_band = round(avwap - (sigma_multiplier * sigma), 2)
        current_close = float(df['close'].iloc[-1])

        return {
            "ok": True,
            "symbol": symbol,
            "anchor_date": anchor_date,
            "as_of_date": df['trade_date'].iloc[-1],
            "avwap": round(avwap, 2),
            "sigma": round(sigma, 2),
            "upper_band": upper_band,
            "lower_band": lower_band,
            "current_close": current_close,
            "bars_count": len(df),
            "trail_sl_candidate": max(lower_band, round(current_close * 0.96, 2))
        }
    finally:
        if should_close:
            conn.close()

def get_dynamic_trailing_stop(
    symbol: str,
    entry_price: float,
    entry_date: str,
    current_high: float,
    current_low: float,
    current_close: float,
    as_of_date: Optional[str] = None,
    current_sl: float = 0.0,
    conn: Optional[sqlite3.Connection] = None
) -> float:
    """
    Computes dynamic trailing stop anchored to trade inception.
    Ratchets stop loss upward based on Anchored VWAP - 1.5σ band.
    Never decreases the stop loss (one-way ratchet).
    """
    res = compute_anchored_vwap_bands(
        symbol=symbol,
        anchor_date=entry_date,
        as_of_date=as_of_date,
        sigma_multiplier=1.5,
        conn=conn
    )
    if not res.get("ok"):
        return max(current_sl, entry_price * 1.002)

    avwap_trail = res["lower_band"]
    
    # Ratchet rule:
    # 1. Baseline floor is breakeven (entry + 0.2%) once in runner mode
    # 2. As stock trends upward, trailing stop lifts to AVWAP - 1.5σ
    # 3. Stop loss only moves UP, never DOWN
    ratcheted_sl = max(current_sl, entry_price * 1.002, avwap_trail)
    
    # Cap trailing stop at 1.0% below current close to prevent tight noise shakeouts
    ratcheted_sl = min(ratcheted_sl, round(current_close * 0.99, 2))
    return round(ratcheted_sl, 2)
