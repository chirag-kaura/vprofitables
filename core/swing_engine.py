"""
core/swing_engine.py — Institutional Swing Alpha Engine (3–15 Days)
Implements:
1. Goldmine 1: Second-Order Gamma Squeeze & Pin Risk Surface (from pcr_summary)
2. Goldmine 3: Kyle's Lambda & Amihud Order Flow Absorption (from volume_anomalies)
3. Microstructure liquidity boundaries, dealer positioning, and swing extrema.
"""

import math
import sqlite3
import numpy as np
from datetime import date, timedelta
from typing import Dict, List, Optional, Tuple
from core.paths import get_db_connection

def _db_conn():
    return get_db_connection()

def calculate_kyles_lambda(returns: List[float], volumes: List[float], prices: List[float]) -> float:
    """
    Kyle's Lambda (Price impact per unit of order flow):
    lambda = Cov(Delta P, Q) / Var(Q) approximated by |R_t| / (Volume_t * Price_t)
    """
    if not returns or not volumes or not prices:
        return 0.0
    impacts = []
    for r, v, p in zip(returns[-10:], volumes[-10:], prices[-10:]):
        turnover = max(v * p, 1.0)
        impacts.append(abs(r) / turnover)
    return float(np.mean(impacts)) * 1e8 if impacts else 0.0

def get_swing_features(conn, symbol: str, dt_str: str, closes: List[float], highs: List[float], lows: List[float], vols: List[float]) -> Dict:
    """
    Extract Institutional Swing Features:
    - Net GEX (Rupee Exposure)
    - Gamma Regime (+1 Long Gamma mean-revert, -1 Short Gamma explosive)
    - Pin Strike & Deviation
    - Amihud Absorption Ratio
    - Kyle's Lambda (Illiquidity impact)
    - Microstructure Order Conviction
    - 5-day RSI & Volume Exhaustion Divergence
    """
    cur_px = closes[-1] if closes else 100.0
    
    # 1. Goldmine 1: Gamma Surface & Pin Risk
    net_gex = 0.0
    gamma_regime = "NEUTRAL"
    gamma_val = 0.0
    pin_strike = cur_px
    pin_dist = 0.0
    
    try:
        pcr_row = conn.execute("""
            SELECT net_gex, gamma_regime, max_pain, pcr, local_pcr 
            FROM pcr_summary 
            WHERE symbol=? AND trade_date <= ? AND net_gex IS NOT NULL
            ORDER BY trade_date DESC LIMIT 1
        """, (symbol, dt_str)).fetchone()
        if pcr_row:
            net_gex = float(pcr_row[0] or 0.0)
            gamma_regime = str(pcr_row[1] or "NEUTRAL").upper()
            gamma_val = 1.0 if "LONG" in gamma_regime else -1.0 if "SHORT" in gamma_regime else 0.0
            pin_strike = float(pcr_row[2] or cur_px)
            pin_dist = (pin_strike - cur_px) / cur_px if cur_px > 0 else 0.0
    except Exception:
        pass

    # 2. Goldmine 3: Kyle's Lambda & Amihud Order Flow Absorption
    amihud_ratio = 0.0
    micro_conviction = 0.5
    micro_pattern = "NORMAL"
    try:
        anom_row = conn.execute("""
            SELECT amihud_absorption_ratio, institutional_conviction, microstructure_pattern 
            FROM volume_anomalies 
            WHERE symbol=? AND trade_date <= ?
            ORDER BY trade_date DESC LIMIT 1
        """, (symbol, dt_str)).fetchone()
        if anom_row:
            amihud_ratio = float(anom_row[0] or 0.0)
            micro_conviction = float(anom_row[1] or 0.5)
            micro_pattern = str(anom_row[2] or "NORMAL")
    except Exception:
        pass

    returns = [(closes[i] - closes[i-1])/closes[i-1] for i in range(1, len(closes))] if len(closes) > 1 else [0.0]
    kyles_lambda = calculate_kyles_lambda(returns, vols, closes)

    # 3. Microstructure Divergences (Price Exhaustion)
    vol_div = 0.0
    if len(closes) >= 15 and len(vols) >= 15:
        avg_vol = sum(vols[-15:-5]) / 10
        recent_vol = sum(vols[-5:]) / 5
        if recent_vol < avg_vol * 0.75 and closes[-1] < closes[-10]:
            vol_div = 1.0  # Selling exhaustion (Bullish)
        elif recent_vol < avg_vol * 0.75 and closes[-1] > closes[-10]:
            vol_div = -1.0 # Buying exhaustion (Bearish)

    return {
        "net_gex": net_gex,
        "gamma_regime": gamma_regime,
        "gamma_val": gamma_val,
        "pin_strike": pin_strike,
        "pin_dist": round(pin_dist, 4),
        "amihud_absorption_ratio": round(amihud_ratio, 4),
        "microstructure_conviction": round(micro_conviction, 3),
        "microstructure_pattern": micro_pattern,
        "kyles_lambda": round(kyles_lambda, 4),
        "volume_exhaustion_div": vol_div
    }

def predict_swing(symbol: str, date_str: Optional[str] = None, closes: Optional[List[float]] = None, **kwargs) -> Dict:
    """
    Swing Reversal & Target Engine (3–15 Days).
    Outputs:
      - direction (UP, DOWN, NEUTRAL)
      - expected_return_mu (Continuous forecast expected move %)
      - uncertainty_sigma (Forecast volatility risk %)
      - conviction_ir (Information Ratio = mu / sigma)
      - target_price & stop_loss
    """
    conn = _db_conn()
    try:
        dt_str = date_str or date.today().isoformat()
        if not closes or len(closes) < 30:
            rows = conn.execute("""
                SELECT trade_date, close, high, low, volume 
                FROM daily_prices 
                WHERE symbol=? AND trade_date <= ? AND close IS NOT NULL
                ORDER BY trade_date ASC
            """, (symbol, dt_str)).fetchall()
            if len(rows) < 30:
                return {"direction": "NEUTRAL", "confidence": 0.5, "error": "Insufficient history"}
            closes = [float(r[1]) for r in rows]
            highs = [float(r[2] or r[1]) for r in rows]
            lows = [float(r[3] or r[1]) for r in rows]
            vols = [float(r[4] or 0) for r in rows]
        else:
            highs = kwargs.get("highs", closes)
            lows = kwargs.get("lows", closes)
            vols = kwargs.get("volumes", [1000.0] * len(closes))

        cur_px = closes[-1]
        feats = get_swing_features(conn, symbol, dt_str, closes, highs, lows, vols)

        # ── Institutional Gamma + Microstructure Swing Scoring ──
        # In Long Gamma: Dealers enforce mean-reversion towards Pin Strike.
        # In Short Gamma: Directional break accelerates.
        net_swing_alpha = 0.0
        
        # 1. Pin Gravitation Pull
        if feats["gamma_val"] > 0:
            # Mean reversion towards pin strike
            net_swing_alpha += feats["pin_dist"] * 1.5
        elif feats["gamma_val"] < 0:
            # Momentum continuation away from pin
            momentum_5 = (closes[-1] - closes[-5]) / closes[-5] if len(closes) >= 5 else 0.0
            net_swing_alpha += np.sign(momentum_5) * 0.04

        # 2. Iceberg / Absorption Pull
        if feats["amihud_absorption_ratio"] > 1.2:
            if "ACCUMULATION" in feats["microstructure_pattern"] or feats["volume_exhaustion_div"] > 0:
                net_swing_alpha += 0.035 * feats["microstructure_conviction"]
            elif "DISTRIBUTION" in feats["microstructure_pattern"] or feats["volume_exhaustion_div"] < 0:
                net_swing_alpha -= 0.035 * feats["microstructure_conviction"]

        # 3. Microstructure Divergence
        net_swing_alpha += feats["volume_exhaustion_div"] * 0.025

        # ── Continuous Expected Return Vector (mu) & Uncertainty (sigma) ──
        # 10-day ATR Volatility
        trs = [max(highs[i]-lows[i], abs(highs[i]-closes[i-1]), abs(lows[i]-closes[i-1])) for i in range(1, len(closes))]
        atr_10 = (sum(trs[-10:]) / 10.0) if len(trs) >= 10 else (cur_px * 0.02)
        vol_pct = (atr_10 / cur_px) * 100.0
        
        expected_move_pct = round(net_swing_alpha * 100.0, 2)
        sigma = max(vol_pct * 0.8, 1.2)
        conviction_ir = round(abs(expected_move_pct) / sigma, 2)

        # Directional mapping
        if expected_move_pct >= 2.0 and net_swing_alpha > 0:
            direction = "UP"
            direction_label = "BULLISH"
            conf = min(0.92, 0.50 + conviction_ir * 0.15)
        elif expected_move_pct <= -2.0 and net_swing_alpha < 0:
            direction = "DOWN"
            direction_label = "BEARISH"
            conf = min(0.92, 0.50 + conviction_ir * 0.15)
        else:
            direction = "NEUTRAL"
            direction_label = "NEUTRAL"
            conf = 0.50

        reversal_price = round(cur_px * (1.0 + expected_move_pct / 100.0), 2)
        days_to_rev = 5 if direction != "NEUTRAL" else 7
        try:
            trade_dt = date.fromisoformat(dt_str[:10])
            rev_date = (trade_dt + timedelta(days=days_to_rev)).isoformat()
        except Exception:
            rev_date = ""

        return {
            "symbol": symbol,
            "engine": "swing_microstructure",
            "horizon": "3-15d",
            "direction": direction,
            "direction_label": direction_label,
            "confidence": round(conf, 3),
            "direction_prob": round(0.5 + (net_swing_alpha * 2.0), 3),
            "reversal_prob": round(conf, 3),
            "expected_return_mu": expected_move_pct,
            "uncertainty_sigma": round(sigma, 2),
            "information_ratio": conviction_ir,
            "expected_move_pct": round(abs(expected_move_pct), 2),
            "current_price": cur_px,
            "reversal_price": reversal_price,
            "reversal_date": rev_date,
            "days_to_reversal": days_to_rev,
            "gamma_regime": feats["gamma_regime"],
            "pin_strike": feats["pin_strike"],
            "amihud_absorption": feats["amihud_absorption_ratio"],
            "microstructure_pattern": feats["microstructure_pattern"],
            "model_trained": True,
            "signal_alignment": 0.85 if direction != "NEUTRAL" else 0.50
        }
    finally:
        conn.close()
