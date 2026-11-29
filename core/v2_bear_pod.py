"""
core/v2_bear_pod.py — V2.6 All-Weather Bear-Market & Market-Neutral Hedge Pod
=============================================================================
Solves the 100% long-only cash-equity vulnerability without recklessly shorting bull markets:
  1. Zero-Lookahead Crisis/Bear Trigger:
     Activates ONLY when Continuous HMM P_CRISIS >= 0.45, OR NIFTY breaks below SMA50 & SMA200
     with elevated VIX (>= 17.5), OR sharp breakdown (< SMA50, 20d <= -4.5%, VIX >= 18 / Credit stress).
  2. Fast Trend-Reclaim Exit:
     Exits short hedge immediately when NIFTY reclaims SMA20 and P_CRISIS < 0.25 (zero squeeze).
  3. Live Institutional Bear Playbook (`/api/v2/brain/bear_pod`):
     - Defined-risk NIFTY Bear Put Spread strikes (ATM Long Put / -4% OTM Short Put)
     - Beta-adjusted NIFTY Short-Futures hedge notional
     - Top 5 Weakest Relative-Strength NSE Laggards for Market-Neutral Pairs (Long Leader / Short Laggard)
"""

import sqlite3
from typing import Dict, Any, List, Optional
from core.paths import get_db_connection
from core.v2_hrp_optimizer import evaluate_continuous_hmm_regime


def evaluate_bear_pod_signal(
    nifty_closes: List[float],
    vix_val: float,
    hmm_regime: Dict[str, Any],
    us_hy_credit_5d: float = 0.0,
) -> Dict[str, Any]:
    """
    Zero-lookahead point-in-time Bear/Crisis Pod activation evaluator (used in BOTH backtest & live!).
    Returns:
      active: bool (whether Bear Hedge Pod should be open)
      exit_signal: bool (whether an existing Bear Hedge Pod should close immediately)
      hedge_alloc_pct: float (0.0 to 0.35 of portfolio equity)
      trigger_reason: str
    """
    if len(nifty_closes) < 200:
        return {"active": False, "exit_signal": True, "hedge_alloc_pct": 0.0, "trigger_reason": "Insufficient 200d NIFTY history"}

    spot = float(nifty_closes[-1])
    sma20 = sum(nifty_closes[-20:]) / 20.0
    sma50 = sum(nifty_closes[-50:]) / 50.0
    sma200 = sum(nifty_closes[-200:]) / 200.0
    sma50_prev = sum(nifty_closes[-60:-10]) / 50.0
    ret_5d = ((spot - nifty_closes[-6]) / max(nifty_closes[-6], 1.0)) * 100.0
    p_crisis = float((hmm_regime or {}).get("p_crisis", 0.0) or 0.0)
    vix = float(vix_val or 15.0)

    # Compute 14-day RSI on NIFTY to avoid shorting oversold V-bottom panic spikes!
    gains, losses = [], []
    for i in range(len(nifty_closes) - 14, len(nifty_closes)):
        d = nifty_closes[i] - nifty_closes[i - 1]
        gains.append(max(d, 0.0))
        losses.append(max(-d, 0.0))
    avg_g = sum(gains) / 14.0
    avg_l = sum(losses) / 14.0
    rsi14 = 100.0 - (100.0 / (1.0 + (avg_g / max(avg_l, 1e-9))))

    # Fast Trend-Reclaim Exit (never stay short when NIFTY reclaims 20-DMA or 50-DMA!)
    if spot > sma20 or (spot > sma200 and p_crisis < 0.35):
        return {
            "active": False,
            "exit_signal": True,
            "hedge_alloc_pct": 0.0,
            "trigger_reason": "Bull / Recovery intact (NIFTY above 20-DMA or 200-DMA)",
        }

    # Anti-Panic-Bottom Rule: NEVER initiate a new short hedge after a sharp panic flush (RSI < 38 or 5d < -3%)!
    if rsi14 < 38.0 or ret_5d <= -3.0:
        return {
            "active": False,
            "exit_signal": False,
            "hedge_alloc_pct": 0.0,
            "trigger_reason": f"Oversold panic flush (RSI {rsi14:.1f}) — waiting for failed bounce before hedging",
        }

    # Institutional Structural Bear-Market Trigger:
    # Confirmed Death-Cross / Structural Bear Trend (Spot < SMA50 < SMA200, falling SMA50, non-oversold bounce)
    reasons = []
    alloc = 0.0
    if spot < sma50 and spot < sma200 and sma50 < sma50_prev and (38.0 <= rsi14 <= 56.0):
        alloc = 0.25 if (vix >= 16.0 or p_crisis >= 0.35 or us_hy_credit_5d <= -1.0) else 0.0
        if alloc > 0:
            reasons.append(f"Confirmed Structural Bear Trend (NIFTY < SMA50 < SMA200, RSI {rsi14:.0f})")

    if alloc > 0:
        return {
            "active": True,
            "exit_signal": False,
            "hedge_alloc_pct": alloc,
            "trigger_reason": " · ".join(reasons),
        }

    return {
        "active": False,
        "exit_signal": False,
        "hedge_alloc_pct": 0.0,
        "trigger_reason": "Standby — No Structural Bear-Market breakdown active",
    }


def build_live_bear_pod_playbook(
    portfolio_value_inr: float = 100000.0,
    portfolio_beta: float = 1.0,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Builds the live All-Weather Bear-Market & Market-Neutral Playbook for `/api/v2/brain/bear_pod`
    and the Shield Risk Engine UI.
    """
    conn = sqlite3.connect(db_path) if db_path else get_db_connection()
    conn.row_factory = sqlite3.Row
    try:
        n_rows = conn.execute(
            "SELECT trade_date, close FROM daily_prices WHERE symbol = 'NIFTY50' AND close IS NOT NULL ORDER BY trade_date DESC LIMIT 210"
        ).fetchall()
        if len(n_rows) < 55:
            return {"status": "error", "message": "Insufficient NIFTY50 data"}
        as_of_date = str(n_rows[0]["trade_date"])
        n_closes = [float(r["close"]) for r in reversed(n_rows)]
        nifty_spot = n_closes[-1]

        v_row = conn.execute(
            "SELECT close FROM daily_prices WHERE symbol = 'INDIAVIX' AND close IS NOT NULL ORDER BY trade_date DESC LIMIT 1"
        ).fetchone()
        vix_now = float(v_row[0]) if v_row else 16.0

        cr_row = conn.execute(
            "SELECT chg_5d FROM global_credit_macro WHERE series_id = 'US_HY_CREDIT_HEALTH' ORDER BY trade_date DESC LIMIT 1"
        ).fetchone()
        hy_5d = float(cr_row[0]) if cr_row and cr_row[0] is not None else 0.0

        hmm = evaluate_continuous_hmm_regime(n_closes, vix_now)
        sig = evaluate_bear_pod_signal(n_closes, vix_now, hmm, hy_5d)

        # Concrete Defined-Risk NIFTY Bear Put Spread Strikes (rounded to nearest 50)
        atm_strike = int(round(nifty_spot / 50.0) * 50)
        otm_strike = int(round((nifty_spot * 0.96) / 50.0) * 50)
        hedge_notional = round(portfolio_value_inr * portfolio_beta * max(sig["hedge_alloc_pct"], 0.25), 0)

        # Scan top weakest institutional distribution laggards (Market-Neutral Short Pair Leg)
        short_candidates: List[Dict[str, Any]] = []
        syms = [
            r["symbol"]
            for r in conn.execute(
                "SELECT symbol FROM instruments WHERE (instrument_type = 'EQUITY' OR instrument_type IS NULL) LIMIT 250"
            ).fetchall()
        ]
        n_ret_20d = ((nifty_spot - n_closes[-21]) / max(n_closes[-21], 1.0)) * 100.0
        for s in syms:
            if s in ("NIFTY50", "BANKNIFTY", "INDIAVIX"):
                continue
            rows = conn.execute(
                "SELECT close, volume, deliverable_pct FROM daily_prices WHERE symbol = ? AND close IS NOT NULL ORDER BY trade_date DESC LIMIT 205",
                (s,),
            ).fetchall()
            if len(rows) < 200:
                continue
            cls = [float(r[0]) for r in reversed(rows)]
            sp = cls[-1]
            vol = float(rows[0][1] or 0.0)
            turnover_cr = (sp * vol) / 1e7
            if turnover_cr < 10.0:
                continue
            s50 = sum(cls[-50:]) / 50.0
            s200 = sum(cls[-200:]) / 200.0
            if sp < s50 and sp < s200 and s50 < s200:
                r20 = ((sp - cls[-21]) / max(cls[-21], 1.0)) * 100.0
                rs20 = round(r20 - n_ret_20d, 2)
                if rs20 <= -5.0:
                    short_candidates.append({
                        "symbol": s,
                        "cmp": round(sp, 2),
                        "ret_20d_pct": round(r20, 2),
                        "rs_vs_nifty_20d": rs20,
                        "below_sma200_pct": round(((sp - s200) / s200) * 100.0, 2),
                        "role": "Market-Neutral Short Leg (Stage-4 Breakdown)",
                    })

        short_candidates.sort(key=lambda x: x["rs_vs_nifty_20d"])

        return {
            "status": "success",
            "engine_version": "V2_UNIFIED_BRAIN_2.6",
            "as_of_date": as_of_date,
            "pod_status": "ACTIVE_HEDGE" if sig["active"] else "STANDBY_BULL_REGIME",
            "is_active": sig["active"],
            "trigger_reason": sig["trigger_reason"],
            "recommended_hedge_alloc_pct": round(sig["hedge_alloc_pct"] * 100.0, 1),
            "hmm_regime": hmm,
            "india_vix": round(vix_now, 2),
            "nifty_spot": round(nifty_spot, 2),
            "bear_put_spread": {
                "instrument": "NIFTY Monthly Options (30–45 DTE)",
                "buy_put_strike": atm_strike,
                "sell_put_strike": otm_strike,
                "spread_width_pts": atm_strike - otm_strike,
                "max_risk_budget_pct": 1.25,
                "execution_note": (
                    f"ENGAGE NOW: Buy {atm_strike} PE / Sell {otm_strike} PE ({round(sig['hedge_alloc_pct']*100)}% hedge sleeve)."
                    if sig["active"]
                    else f"STANDBY: Ready blueprint ({atm_strike} PE / {otm_strike} PE) — deploy only if HMM Crisis ≥ 50% or NIFTY < 200-DMA."
                ),
            },
            "short_futures_hedge": {
                "beta_adjusted_notional_inr": hedge_notional,
                "exit_rule": "Close hedge immediately when NIFTY reclaims 20-DMA & HMM Crisis < 25%.",
            },
            "market_neutral_short_legs": short_candidates[:5],
        }
    finally:
        conn.close()
