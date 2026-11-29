"""
core/v2_tail_hedge.py — Upgrade #4: Options IV Percentile & Bear-Market Tail-Hedge Shield
==========================================================================================
Eliminates 100% long-only vulnerability by monitoring:
  1. India VIX 1-Year IV Percentile (IVP) & IV Rank (IVR) from `daily_prices`
  2. NIFTY 50 Structural Extension vs. 200-DMA
  3. Gold 60-Day Safe-Haven Trend
Emits exact institutional hedge posture:
  - CHEAP_TAIL_HEDGE: VIX IVP <= 25% & NIFTY extended > +5% above 200-DMA
  - ACTIVE_BEAR_SHIELD: VIX >= 22 OR NIFTY < 200-DMA
  - NORMAL_RISK_BUDGET: Standard disciplined risk allocation
"""

import sqlite3
from typing import Dict, Any, Optional
from core.paths import get_db_connection


def evaluate_tail_hedge_shield(db_path: Optional[str] = None) -> Dict[str, Any]:
    conn = sqlite3.connect(db_path) if db_path else get_db_connection()
    try:
        vix_rows = conn.execute(
            "SELECT trade_date, close FROM daily_prices WHERE symbol = 'INDIAVIX' AND close IS NOT NULL ORDER BY trade_date DESC LIMIT 252"
        ).fetchall()
        nifty_rows = conn.execute(
            "SELECT trade_date, close FROM daily_prices WHERE symbol = 'NIFTY50' AND close IS NOT NULL ORDER BY trade_date DESC LIMIT 210"
        ).fetchall()
        gold_rows = conn.execute(
            "SELECT trade_date, close FROM daily_prices WHERE symbol = 'GOLD' AND close IS NOT NULL ORDER BY trade_date DESC LIMIT 65"
        ).fetchall()

        if not vix_rows or not nifty_rows:
            return {"status": "error", "message": "Insufficient VIX or NIFTY50 data"}

        vix_now = float(vix_rows[0][1])
        vix_date = str(vix_rows[0][0])
        vix_vals = [float(r[1]) for r in vix_rows]
        vix_min = min(vix_vals)
        vix_max = max(vix_vals)
        iv_percentile = round((sum(1 for v in vix_vals if v <= vix_now) / len(vix_vals)) * 100.0, 1)
        iv_rank = round(((vix_now - vix_min) / max(vix_max - vix_min, 0.01)) * 100.0, 1)

        nifty_now = float(nifty_rows[0][1])
        nifty_closes = [float(r[1]) for r in nifty_rows]
        sma200 = sum(nifty_closes[:200]) / min(len(nifty_closes), 200)
        nifty_ext_200_pct = round(((nifty_now - sma200) / max(sma200, 1.0)) * 100.0, 2)

        gold_60d_pct = 0.0
        if len(gold_rows) >= 60:
            g_now = float(gold_rows[0][1])
            g_60 = float(gold_rows[59][1])
            gold_60d_pct = round(((g_now - g_60) / max(g_60, 1.0)) * 100.0, 2)

        if vix_now >= 22.0 or nifty_ext_200_pct < 0.0:
            posture = "ACTIVE_BEAR_SHIELD"
            hedge_budget_pct = 35.0
            action = "Raise defensive Liquid Debt / Gold buffer to 35% of portfolio; tighten trailing stops and avoid leveraged breakouts."
        elif iv_percentile <= 25.0 and nifty_ext_200_pct >= 5.0:
            posture = "CHEAP_TAIL_HEDGE"
            hedge_budget_pct = 1.0
            action = f"Option protection is historically cheap (VIX IVP {iv_percentile}%). Allocate 0.5%–1.0% to 2-month 5% OTM NIFTY Put or 10% Gold ETF."
        elif iv_percentile >= 75.0:
            posture = "ELEVATED_VOL_CAUTION"
            hedge_budget_pct = 15.0
            action = f"India VIX is in the {iv_percentile}th percentile (expensive puts). Use 15% Cash/Gold cushion instead of overpaying for options."
        else:
            posture = "NORMAL_RISK_BUDGET"
            hedge_budget_pct = 0.0
            action = "Normal volatility regime — standard 1.5% max risk per trade and structural stop discipline."

        return {
            "status": "success",
            "as_of_date": vix_date,
            "posture": posture,
            "india_vix": round(vix_now, 2),
            "vix_iv_percentile_1y": iv_percentile,
            "vix_iv_rank_1y": iv_rank,
            "vix_52w_range": [round(vix_min, 2), round(vix_max, 2)],
            "nifty_spot": round(nifty_now, 2),
            "nifty_200dma": round(sma200, 2),
            "nifty_ext_200dma_pct": nifty_ext_200_pct,
            "gold_60d_trend_pct": gold_60d_pct,
            "recommended_defensive_pct": hedge_budget_pct,
            "guidance": action,
        }
    finally:
        conn.close()
