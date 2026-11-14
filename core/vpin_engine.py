"""
core/vpin_engine.py
===================
Institutional Bulk-Volume Probability of Toxicity (BV-VPIN) Engine.
Goldmine 1: Real-Time Order Flow Toxicity & Toxic Imbalance Identification.

Based on Easley, Lopez de Prado, and O'Hara (2012):
  "Flow Toxicity and Liquidity in a High Frequency World"

Algorithm:
  1. Partitions intraday price & volume bars into constant-volume buckets of size V = ADV / 50.
  2. Applies the Lee-Ready Tick Rule (or price delta distribution) to determine buyer vs seller signed volume:
       b_t = +1 if Close_t > Close_{t-1} (Buyer-initiated volume)
       b_t = -1 if Close_t < Close_{t-1} (Seller-initiated volume)
       b_t = b_{t-1} if Close_t == Close_{t-1}
  3. Evaluates Volume-Synchronized Order Flow Imbalance over N rolling buckets (default N=50):
       VPIN = sum_{tau=1}^N |V_tau^B - V_tau^S| / (N * V)
  4. Regime Classification:
       VPIN < 0.25: Low Toxicity (Healthy Institutional Accumulation / Safe Entry Corridor)
       0.25 <= VPIN <= 0.45: Moderate Order Flow
       VPIN > 0.45: High Toxicity (Aggressive Institutional Dumping / Toxic Liquidation Cascades)
"""

import math
import sqlite3
import numpy as np
import pandas as pd
from typing import Dict, Any, Optional, Tuple
from core.paths import DB_PATH

def compute_symbol_vpin(
    symbol: str,
    as_of_date: Optional[str] = None,
    num_buckets: int = 50,
    conn: Optional[sqlite3.Connection] = None
) -> Dict[str, Any]:
    """
    Computes Volume-Synchronized Probability of Toxicity (VPIN) using intraday candles.
    """
    should_close = False
    if conn is None:
        conn = sqlite3.connect(DB_PATH, timeout=20.0)
        should_close = True

    try:
        # 1. Fetch recent intraday bars for symbol
        query = """
            SELECT candle_time, open, high, low, close, volume, vwap
            FROM intraday_prices
            WHERE symbol = ?
        """
        params = [symbol.upper().strip()]
        if as_of_date:
            query += " AND candle_time <= ? || ' 16:00:00'"
            params.append(as_of_date[:10])
        query += " ORDER BY candle_time DESC LIMIT 2500"

        df = pd.read_sql(query, conn, params=params)
        if df.empty or len(df) < 50:
            return {
                "ok": False,
                "symbol": symbol,
                "vpin": 0.25,
                "regime": "MODERATE_LIQUIDITY",
                "toxicity_status": "DATA_DEFICIT",
                "buy_safe": True
            }

        # Chronological order
        df = df.sort_values("candle_time").reset_index(drop=True)
        closes = df['close'].values
        volumes = df['volume'].values

        # 2. Lee-Ready Signed Trade Direction
        price_diff = np.diff(closes)
        signs = np.zeros(len(closes))
        current_sign = 1.0
        for i in range(len(price_diff)):
            if price_diff[i] > 0:
                current_sign = 1.0
            elif price_diff[i] < 0:
                current_sign = -1.0
            signs[i + 1] = current_sign

        # 3. Bucket sizing: V = Total_Volume / num_buckets
        total_vol = np.sum(volumes)
        if total_vol <= 0:
            return {
                "ok": False,
                "symbol": symbol,
                "vpin": 0.25,
                "regime": "ZERO_VOLUME",
                "buy_safe": True
            }

        bucket_size = max(100.0, total_vol / float(num_buckets))

        # 4. Fill constant volume buckets
        buy_volumes = []
        sell_volumes = []
        
        cur_buy = 0.0
        cur_sell = 0.0
        cur_bucket_vol = 0.0

        for i in range(len(volumes)):
            vol_i = volumes[i]
            sign_i = signs[i]
            
            # Approximate buyer vs seller volume per candle
            v_buy = vol_i if sign_i > 0 else (vol_i * 0.25 if sign_i == 0 else 0.0)
            v_sell = vol_i if sign_i < 0 else (vol_i * 0.25 if sign_i == 0 else 0.0)

            cur_buy += v_buy
            cur_sell += v_sell
            cur_bucket_vol += vol_i

            if cur_bucket_vol >= bucket_size:
                buy_volumes.append(cur_buy)
                sell_volumes.append(cur_sell)
                cur_buy = 0.0
                cur_sell = 0.0
                cur_bucket_vol = 0.0

        if len(buy_volumes) < 5:
            # Fallback for few buckets
            vpin = 0.25
        else:
            # VPIN over available buckets (up to num_buckets)
            b_arr = np.array(buy_volumes[-num_buckets:])
            s_arr = np.array(sell_volumes[-num_buckets:])
            imbalances = np.abs(b_arr - s_arr)
            total_bucketed_vol = np.sum(b_arr + s_arr)
            vpin = float(np.sum(imbalances) / max(total_bucketed_vol, 1.0))

        vpin = round(float(np.clip(vpin, 0.05, 0.95)), 4)

        if vpin > 0.45:
            regime = "HIGH_TOXICITY"
            status_desc = "Institutional Liquidation Cascade / High Toxicity"
            buy_safe = False
        elif vpin > 0.28:
            regime = "MODERATE_TOXICITY"
            status_desc = "Normal Active Order Flow"
            buy_safe = True
        else:
            regime = "LOW_TOXICITY"
            status_desc = "Clean Liquidity / Safe Accumulation Corridor"
            buy_safe = True

        return {
            "ok": True,
            "symbol": symbol,
            "vpin": vpin,
            "regime": regime,
            "toxicity_status": status_desc,
            "buy_safe": buy_safe,
            "buckets_evaluated": len(buy_volumes),
            "as_of": df['candle_time'].iloc[-1]
        }
    finally:
        if should_close:
            conn.close()
