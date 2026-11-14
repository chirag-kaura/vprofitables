"""
core/pillar_engine.py — Unified 4-Pillar Feature Extractor & Confirmation Scorer
================================================================================
Implements the 4 orthogonal pillars defined in the 4-Stage Gated Architecture Blueprint:
  Pillar 1: Structure & Price Action (Weight: 2.0x) — 2000-2026 OHLCV + Gann + CWT
  Pillar 2: Derivatives / Options Flow (Weight: 2.0x) — 2004-2026 PCR + Max Pain + OI
  Pillar 3: Smart Money Flow (Weight: 1.5x) — 2007-2026 FII/DII + Bulk/Block Deals
  Pillar 4: Macro & Sentiment (Weight: 1.0x) — 2008-2026 Filings + News + HMM Regime

Provides:
  - extract_pillar_features(symbol, trade_date, conn): Complete raw feature vector
  - score_pillars(symbol, trade_date, conn): Pillar scores (+1, 0, -1) and weighted composite
  - extract_training_dataset(...): Fast vectorized feature extractor for model training
"""

import os
import sys
import math
import sqlite3
import logging
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Tuple, Any

import numpy as np
import pandas as pd
import pywt

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(BASE_DIR, "market_data_v2.db")
sys.path.insert(0, BASE_DIR)

from core.gann_math import nearest_sq9

logger = logging.getLogger("pillar_engine")
if not logger.handlers:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

# ─────────────────────────────────────────────────────────────────────────────
# 1. FEATURE NAMES & CONSTANTS
# ─────────────────────────────────────────────────────────────────────────────

PILLAR_1_FEATURES = [
    "dist_to_ema20_pct",
    "ema_spread_20_50",
    "ema_spread_50_200",
    "sq9_support_dist_pct",
    "sq9_resistance_dist_pct",
    "cwt_morlet_phase",
    "deliverable_pct",
    "delivery_surge_ratio",
    "atr_norm"
]

PILLAR_2_FEATURES = [
    "pcr_level",
    "pcr_3d_delta",
    "max_pain_diff_pct",
    "atm_vol_oi_ratio",
    "ce_pe_oi_skew"
]

PILLAR_3_FEATURES = [
    "fii_index_long_pct",
    "fii_net_futures_3d_delta",
    "client_call_put_imbalance",
    "bulk_buy_pressure",
    "bulk_net_capital_flow"
]

PILLAR_4_FEATURES = [
    "news_sentiment_score",
    "is_guidance_raised",
    "is_regulatory_risk",
    "is_management_change",
    "nifty_trend_5d",
    "regime_state_id",
    "regime_persistence"
]

ALL_PILLAR_FEATURES = PILLAR_1_FEATURES + PILLAR_2_FEATURES + PILLAR_3_FEATURES + PILLAR_4_FEATURES

PILLAR_WEIGHTS = {
    "structure": 2.0,
    "derivatives": 2.0,
    "smart_money": 1.5,
    "macro_sentiment": 1.0
}


def get_db(db_path: Optional[str] = None) -> sqlite3.Connection:
    target_path = db_path or DB_PATH
    conn = sqlite3.connect(target_path, timeout=30.0)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA busy_timeout=15000;")
    conn.row_factory = sqlite3.Row
    return conn


# ─────────────────────────────────────────────────────────────────────────────
# 2. FEATURE EXTRACTION HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def _compute_cwt_phase(closes: np.ndarray) -> float:
    """Computes Morlet Wavelet cycle phase normalized between -1.0 and 1.0."""
    n = len(closes)
    if n < 30:
        return 0.0
    prices = closes[-60:] if n >= 60 else closes
    m = len(prices)
    if np.any(np.isnan(prices)) or np.all(prices == prices[0]):
        return 0.0
    try:
        x = np.arange(m, dtype=float)
        x_mean = (m - 1.0) / 2.0
        y_mean = float(np.mean(prices))
        denom = float(np.sum((x - x_mean) ** 2))
        slope = float(np.sum((x - x_mean) * (prices - y_mean))) / max(1e-7, denom)
        trend = y_mean + slope * (x - x_mean)
        detrended = prices - trend

        scales = np.arange(10, 45, 2)
        coefs, _ = pywt.cwt(detrended, scales, 'cmor1.5-1.0', sampling_period=1)
        pwr = np.abs(coefs) ** 2
        best_scale_idx = int(np.argmax(pwr[:, -1]))
        phase = float(np.angle(coefs[best_scale_idx, -1]) / np.pi)
        return float(np.clip(phase, -1.0, 1.0))
    except Exception:
        return 0.0


def _compute_atr(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, period: int = 14) -> float:
    if len(closes) < 2:
        return 0.0
    tr1 = highs[1:] - lows[1:]
    tr2 = np.abs(highs[1:] - closes[:-1])
    tr3 = np.abs(lows[1:] - closes[:-1])
    tr = np.maximum(tr1, np.maximum(tr2, tr3))
    if len(tr) < period:
        return float(np.mean(tr)) if len(tr) > 0 else 0.0
    return float(pd.Series(tr).ewm(alpha=1.0 / period, adjust=False).mean().iloc[-1])


# ─────────────────────────────────────────────────────────────────────────────
# 3. CORE EXTRACTION PER PILLAR
# ─────────────────────────────────────────────────────────────────────────────

def extract_pillar_1_structure(symbol: str, trade_date: Optional[str] = None, conn: Optional[sqlite3.Connection] = None) -> Dict[str, Any]:
    """
    Pillar 1: Structure & Price Action (Weight: 2.0x)
    Extracts EMA spreads, Gann Sq9 support/resistance distance, CWT Morlet phase,
    and delivery volume surges.
    """
    should_close = False
    if conn is None:
        conn = get_db()
        should_close = True

    try:
        query = """
            SELECT trade_date, open, high, low, close, volume, vwap, deliverable_qty, deliverable_pct
            FROM daily_prices
            WHERE symbol = ?
        """
        params = [symbol]
        if trade_date:
            query += " AND trade_date <= ?"
            params.append(trade_date)
        query += " ORDER BY trade_date ASC"

        df = pd.read_sql_query(query, conn, params=params)
        if len(df) < 20:
            return {k: 0.0 for k in PILLAR_1_FEATURES}

        closes = df['close'].values.astype(float)
        highs = df['high'].values.astype(float)
        lows = df['low'].values.astype(float)
        volumes = df['volume'].values.astype(float)
        deliv_pct = df['deliverable_pct'].fillna(0.0).values.astype(float)
        deliv_qty = df['deliverable_qty'].fillna(0.0).values.astype(float)

        curr_close = closes[-1]
        ema20 = pd.Series(closes).ewm(span=20, adjust=False).mean().iloc[-1]
        ema50 = pd.Series(closes).ewm(span=50, adjust=False).mean().iloc[-1] if len(closes) >= 50 else ema20
        ema200 = pd.Series(closes).ewm(span=200, adjust=False).mean().iloc[-1] if len(closes) >= 200 else ema50

        dist_ema20 = (curr_close - ema20) / max(1e-4, ema20) * 100.0
        spread_20_50 = (ema20 - ema50) / max(1e-4, ema50) * 100.0
        spread_50_200 = (ema50 - ema200) / max(1e-4, ema200) * 100.0

        # Gann Square of 9 levels
        try:
            sq9_res = nearest_sq9(curr_close)
            support_level = float(sq9_res.get("nearest_support", curr_close * 0.95))
            resistance_level = float(sq9_res.get("nearest_resistance", curr_close * 1.05))
            sq9_sup_dist = (curr_close - support_level) / max(1e-4, curr_close) * 100.0
            sq9_res_dist = (resistance_level - curr_close) / max(1e-4, curr_close) * 100.0
        except Exception:
            sq9_sup_dist = 2.0
            sq9_res_dist = 2.0

        cwt_phase = _compute_cwt_phase(closes)
        atr_val = _compute_atr(highs, lows, closes, period=14)
        atr_norm = (atr_val / max(1e-4, curr_close)) * 100.0

        latest_deliv_pct = float(deliv_pct[-1]) if len(deliv_pct) > 0 else 0.0
        # Delivery surge vs 20-day mean
        if len(deliv_qty) >= 20 and np.mean(deliv_qty[-20:]) > 0:
            delivery_surge = float(deliv_qty[-1] / np.mean(deliv_qty[-20:]))
        else:
            delivery_surge = 1.0

        return {
            "dist_to_ema20_pct": round(float(dist_ema20), 4),
            "ema_spread_20_50": round(float(spread_20_50), 4),
            "ema_spread_50_200": round(float(spread_50_200), 4),
            "sq9_support_dist_pct": round(float(sq9_sup_dist), 4),
            "sq9_resistance_dist_pct": round(float(sq9_res_dist), 4),
            "cwt_morlet_phase": round(float(cwt_phase), 4),
            "deliverable_pct": round(float(latest_deliv_pct), 2),
            "delivery_surge_ratio": round(float(delivery_surge), 3),
            "atr_norm": round(float(atr_norm), 4)
        }
    finally:
        if should_close:
            conn.close()


def extract_pillar_2_derivatives(symbol: str, trade_date: Optional[str] = None, conn: Optional[sqlite3.Connection] = None) -> Dict[str, Any]:
    """
    Pillar 2: Derivatives / Options Flow (Weight: 2.0x)
    Extracts PCR level, 3-day PCR delta, Max Pain deviation from spot, ATM Vol/OI ratio,
    and Call/Put OI skew.
    """
    should_close = False
    if conn is None:
        conn = get_db()
        should_close = True

    try:
        # Match symbol or underlying (e.g. NIFTY50 -> NIFTY)
        clean_sym = symbol.replace("50", "") if symbol in ["NIFTY50", "NIFTY_50"] else symbol

        query = """
            SELECT trade_date, pcr, max_pain, spot_price, total_ce_oi, total_pe_oi, atm_vol_oi_ratio
            FROM pcr_summary
            WHERE symbol IN (?, ?) AND pcr > 0 AND max_pain > 0
        """
        params = [symbol, clean_sym]
        if trade_date:
            query += " AND trade_date <= ?"
            params.append(trade_date)
        query += " ORDER BY trade_date ASC, (total_ce_oi + total_pe_oi) ASC"

        df = pd.read_sql_query(query, conn, params=params)
        if len(df) == 0:
            # Fallback for non-F&O equities: neutral baseline
            return {
                "pcr_level": 1.0,
                "pcr_3d_delta": 0.0,
                "max_pain_diff_pct": 0.0,
                "atm_vol_oi_ratio": 0.0,
                "ce_pe_oi_skew": 0.0
            }

        latest = df.iloc[-1]
        pcr_curr = float(latest['pcr']) if pd.notnull(latest['pcr']) else 1.0

        pcr_prev = float(df.iloc[-3]['pcr']) if len(df) >= 3 and pd.notnull(df.iloc[-3]['pcr']) else pcr_curr
        pcr_3d_delta = pcr_curr - pcr_prev

        spot = float(latest['spot_price']) if pd.notnull(latest['spot_price']) and latest['spot_price'] > 0 else 1.0
        max_pain = float(latest['max_pain']) if pd.notnull(latest['max_pain']) else spot
        max_pain_diff = (max_pain - spot) / spot * 100.0

        ce_oi = float(latest['total_ce_oi']) if pd.notnull(latest['total_ce_oi']) else 0.0
        pe_oi = float(latest['total_pe_oi']) if pd.notnull(latest['total_pe_oi']) else 0.0
        denom = ce_oi + pe_oi
        skew = (ce_oi - pe_oi) / denom if denom > 0 else 0.0

        vol_oi_ratio = float(latest['atm_vol_oi_ratio']) if pd.notnull(latest['atm_vol_oi_ratio']) else 0.0

        return {
            "pcr_level": round(float(pcr_curr), 3),
            "pcr_3d_delta": round(float(pcr_3d_delta), 3),
            "max_pain_diff_pct": round(float(max_pain_diff), 3),
            "atm_vol_oi_ratio": round(float(vol_oi_ratio), 4),
            "ce_pe_oi_skew": round(float(skew), 4)
        }
    finally:
        if should_close:
            conn.close()


def extract_pillar_3_smart_money(symbol: str, trade_date: Optional[str] = None, conn: Optional[sqlite3.Connection] = None) -> Dict[str, Any]:
    """
    Pillar 3: Smart Money Flow (Weight: 1.5x)
    Extracts FII Index Long %, FII Net Futures 3d delta, Client Call/Put imbalance,
    and Bulk/Block deal institutional buy pressure.
    """
    should_close = False
    if conn is None:
        conn = get_db()
        should_close = True

    try:
        # 1. Participant sentiment summary
        q_part = "SELECT trade_date, fii_index_long_pct, fii_net_index_futures, client_net_index_calls, client_net_index_puts FROM participant_sentiment_summary"
        p_part = []
        if trade_date:
            q_part += " WHERE trade_date <= ?"
            p_part.append(trade_date)
        q_part += " ORDER BY trade_date ASC"

        df_part = pd.read_sql_query(q_part, conn, params=p_part)

        if len(df_part) > 0:
            lat = df_part.iloc[-1]
            fii_long_pct = float(lat['fii_index_long_pct']) if pd.notnull(lat['fii_index_long_pct']) else 50.0
            fii_fut_curr = float(lat['fii_net_index_futures']) if pd.notnull(lat['fii_net_index_futures']) else 0.0
            fii_fut_prev = float(df_part.iloc[-3]['fii_net_index_futures']) if len(df_part) >= 3 else fii_fut_curr
            fii_delta = fii_fut_curr - fii_fut_prev

            client_calls = float(lat['client_net_index_calls']) if pd.notnull(lat['client_net_index_calls']) else 0.0
            client_puts = float(lat['client_net_index_puts']) if pd.notnull(lat['client_net_index_puts']) else 0.0
            client_imbalance = (client_calls - client_puts) / max(1.0, abs(client_calls) + abs(client_puts))
        else:
            fii_long_pct = 50.0
            fii_delta = 0.0
            client_imbalance = 0.0

        # 2. Bulk/block deals for the specific symbol
        q_bulk = "SELECT deal_date, institutional_buy_pressure, net_capital_flow FROM daily_bulk_summary WHERE symbol = ?"
        p_bulk = [symbol]
        if trade_date:
            q_bulk += " AND deal_date <= ?"
            p_bulk.append(trade_date)
        q_bulk += " ORDER BY deal_date ASC"

        df_bulk = pd.read_sql_query(q_bulk, conn, params=p_bulk)
        if len(df_bulk) > 0:
            lat_b = df_bulk.iloc[-1]
            buy_press = float(lat_b['institutional_buy_pressure']) if pd.notnull(lat_b['institutional_buy_pressure']) else 0.5
            cap_flow = float(lat_b['net_capital_flow']) if pd.notnull(lat_b['net_capital_flow']) else 0.0
            # Normalize capital flow to [-1, 1] range (cap at +/- 50 Cr)
            cap_flow_norm = float(np.clip(cap_flow / 5e7, -1.0, 1.0))
        else:
            buy_press = 0.5
            cap_flow_norm = 0.0

        return {
            "fii_index_long_pct": round(float(fii_long_pct), 2),
            "fii_net_futures_3d_delta": round(float(fii_delta), 1),
            "client_call_put_imbalance": round(float(client_imbalance), 4),
            "bulk_buy_pressure": round(float(buy_press), 3),
            "bulk_net_capital_flow": round(float(cap_flow_norm), 4)
        }
    finally:
        if should_close:
            conn.close()


def extract_pillar_4_macro_sentiment(symbol: str, trade_date: Optional[str] = None, conn: Optional[sqlite3.Connection] = None) -> Dict[str, Any]:
    """
    Pillar 4: Macro & Sentiment (Weight: 1.0x)
    Extracts material event flags, calibrated media sentiment, NIFTY 5d trend,
    and HMM 3-State Market Regime.
    """
    should_close = False
    if conn is None:
        conn = get_db()
        should_close = True

    try:
        # 1. News sentiment and material flags
        q_news = """
            SELECT published_at, calibrated_score, is_guidance_raised, is_regulatory_risk, is_management_change
            FROM news_sentiment
            WHERE symbol = ?
        """
        p_news = [symbol]
        if trade_date:
            q_news += " AND published_at <= ?"
            p_news.append(trade_date + " 23:59:59")
        q_news += " ORDER BY published_at DESC LIMIT 10"

        df_news = pd.read_sql_query(q_news, conn, params=p_news)
        if len(df_news) > 0:
            avg_score = float(df_news['calibrated_score'].fillna(0.0).mean())
            has_guidance = int(df_news['is_guidance_raised'].fillna(0).max())
            has_reg_risk = int(df_news['is_regulatory_risk'].fillna(0).max())
            has_mgmt_chg = int(df_news['is_management_change'].fillna(0).max())
        else:
            avg_score = 0.0
            has_guidance = 0
            has_reg_risk = 0
            has_mgmt_chg = 0

        # 2. Benchmark NIFTY50 trend
        q_nifty = "SELECT trade_date, close FROM daily_prices WHERE symbol IN ('NIFTY50', 'NIFTY') "
        p_nifty = []
        if trade_date:
            q_nifty += "AND trade_date <= ? "
            p_nifty.append(trade_date)
        q_nifty += "ORDER BY trade_date ASC"

        df_nifty = pd.read_sql_query(q_nifty, conn, params=p_nifty)
        if len(df_nifty) >= 5:
            nifty_closes = df_nifty['close'].values.astype(float)
            nifty_5d = (nifty_closes[-1] - nifty_closes[-5]) / nifty_closes[-5] * 100.0
        else:
            nifty_5d = 0.0

        # 3. Macro regime from HMM model
        try:
            from core.regime_model import get_market_regime
            regime = get_market_regime("NIFTY50")
            regime_id = int(regime.get("state_id", 0))
            regime_pers = float(regime.get("persistence", 0.85))
        except Exception:
            regime_id = 0
            regime_pers = 0.85

        return {
            "news_sentiment_score": round(float(avg_score), 3),
            "is_guidance_raised": int(has_guidance),
            "is_regulatory_risk": int(has_reg_risk),
            "is_management_change": int(has_mgmt_chg),
            "nifty_trend_5d": round(float(nifty_5d), 3),
            "regime_state_id": int(regime_id),
            "regime_persistence": round(float(regime_pers), 3)
        }
    finally:
        if should_close:
            conn.close()


def extract_pillar_features(symbol: str, trade_date: Optional[str] = None, conn: Optional[sqlite3.Connection] = None) -> Dict[str, Any]:
    """Unified extractor returning raw features grouped by the 4 pillars."""
    should_close = False
    if conn is None:
        conn = get_db()
        should_close = True

    try:
        p1 = extract_pillar_1_structure(symbol, trade_date=trade_date, conn=conn)
        p2 = extract_pillar_2_derivatives(symbol, trade_date=trade_date, conn=conn)
        p3 = extract_pillar_3_smart_money(symbol, trade_date=trade_date, conn=conn)
        p4 = extract_pillar_4_macro_sentiment(symbol, trade_date=trade_date, conn=conn)

        merged = {}
        merged.update(p1)
        merged.update(p2)
        merged.update(p3)
        merged.update(p4)

        return {
            "symbol": symbol,
            "trade_date": trade_date,
            "pillar_1_structure": p1,
            "pillar_2_derivatives": p2,
            "pillar_3_smart_money": p3,
            "pillar_4_macro_sentiment": p4,
            "all_features": merged
        }
    finally:
        if should_close:
            conn.close()


# ─────────────────────────────────────────────────────────────────────────────
# 4. CONFIRMATION SCORING & GATING LOGIC
# ─────────────────────────────────────────────────────────────────────────────

def score_pillars(symbol: str, trade_date: Optional[str] = None, conn: Optional[sqlite3.Connection] = None) -> Dict[str, Any]:
    """
    Computes confirmation scores (+1, 0, -1) across all pillars and calculates
    the weighted composite score (-6.5 to +6.5).
    
    Returns detailed confirmation reasons and kill flags.
    """
    feat = extract_pillar_features(symbol, trade_date=trade_date, conn=conn)
    p1 = feat["pillar_1_structure"]
    p2 = feat["pillar_2_derivatives"]
    p3 = feat["pillar_3_smart_money"]
    p4 = feat["pillar_4_macro_sentiment"]

    reasons_confirm = []
    reasons_kill = []

    # ── Pillar 1 Scoring ──────────────────────────────────────────────
    p1_score = 0
    # Confirms: Holding above Sq9 support (within 3%), EMA20 above EMA50 or expanding delivery
    if p1["sq9_support_dist_pct"] >= 0 and p1["sq9_support_dist_pct"] <= 3.5 and p1["delivery_surge_ratio"] >= 1.2:
        p1_score = 1
        reasons_confirm.append("Structure: Price holding near Sq9 support with delivery surge (>1.2x)")
    elif p1["dist_to_ema20_pct"] >= -1.0 and p1["ema_spread_20_50"] > 0:
        p1_score = 1
        reasons_confirm.append("Structure: Bullish EMA 20/50 alignment and tight pullback")
    # Kills: Severe breakdown below support or massive bearish spread
    elif p1["sq9_support_dist_pct"] < -3.0 or p1["ema_spread_20_50"] < -3.5:
        p1_score = -1
        reasons_kill.append("Structure: Broken below Gann Sq9 support with widening EMA divergence")

    # ── Pillar 2 Scoring ──────────────────────────────────────────────
    p2_score = 0
    if p2["pcr_level"] >= 0.85 and p2["pcr_3d_delta"] > 0.05:
        p2_score = 1
        reasons_confirm.append(f"Derivatives: PCR rising ({p2['pcr_level']:.2f}, +{p2['pcr_3d_delta']:.2f} 3d)")
    elif p2["max_pain_diff_pct"] >= 1.0:
        p2_score = 1
        reasons_confirm.append(f"Derivatives: Max Pain is {p2['max_pain_diff_pct']:.1f}% above spot (upward magnet)")
    elif p2["pcr_level"] < 0.65 or p2["max_pain_diff_pct"] < -3.0:
        p2_score = -1
        reasons_kill.append(f"Derivatives: Bearish options skew (PCR={p2['pcr_level']:.2f}, Max Pain -{abs(p2['max_pain_diff_pct']):.1f}%)")

    # ── Pillar 3 Scoring ──────────────────────────────────────────────
    p3_score = 0
    if p3["bulk_buy_pressure"] >= 0.60 or p3["bulk_net_capital_flow"] > 0.2:
        p3_score = 1
        reasons_confirm.append("Smart Money: Institutional bulk deal accumulation detected")
    elif p3["fii_index_long_pct"] > 55.0 or p3["fii_net_futures_3d_delta"] > 5000:
        p3_score = 1
        reasons_confirm.append(f"Smart Money: FII long positioning expanding (+{p3['fii_net_futures_3d_delta']} contracts)")
    elif p3["bulk_buy_pressure"] < 0.35 or p3["fii_net_futures_3d_delta"] < -8000:
        p3_score = -1
        reasons_kill.append("Smart Money: Heavy institutional selling pressure")

    # ── Pillar 4 Scoring ──────────────────────────────────────────────
    p4_score = 0
    if p4["is_regulatory_risk"] == 1:
        p4_score = -1
        reasons_kill.append("Macro/Sentiment: HARD KILL — Regulatory action / probe flagged")
    elif p4["regime_state_id"] == 1 and p4["nifty_trend_5d"] < -2.0:
        p4_score = -1
        reasons_kill.append("Macro/Sentiment: Bearish high-vol market regime with negative market breadth")
    elif p4["is_guidance_raised"] == 1 or p4["news_sentiment_score"] > 0.35:
        p4_score = 1
        reasons_confirm.append("Macro/Sentiment: Raised earnings guidance / positive verified news flow")
    elif p4["regime_state_id"] == 0:
        p4_score = 1
        reasons_confirm.append("Macro/Sentiment: Favorable Bullish Low-Vol institutional macro regime")

    # Weighted Composite Score: weights sum to 6.5
    composite = (
        p1_score * PILLAR_WEIGHTS["structure"] +
        p2_score * PILLAR_WEIGHTS["derivatives"] +
        p3_score * PILLAR_WEIGHTS["smart_money"] +
        p4_score * PILLAR_WEIGHTS["macro_sentiment"]
    )

    # Gating verdict based on regime adaptive thresholds
    regime_id = p4["regime_state_id"]
    ready_threshold = 3.5 if regime_id == 0 else (4.5 if regime_id == 2 else 5.5)

    is_ready = composite >= ready_threshold and len(reasons_kill) == 0
    is_killed = composite <= -2.0 or p4["is_regulatory_risk"] == 1 or p1_score == -1

    return {
        "symbol": symbol,
        "trade_date": trade_date,
        "pillar_scores": {
            "structure": p1_score,
            "derivatives": p2_score,
            "smart_money": p3_score,
            "macro_sentiment": p4_score
        },
        "composite_score": round(float(composite), 2),
        "ready_threshold": ready_threshold,
        "is_ready": is_ready,
        "is_killed": is_killed,
        "reasons_confirm": reasons_confirm,
        "reasons_kill": reasons_kill,
        "raw_features": feat["all_features"]
    }
