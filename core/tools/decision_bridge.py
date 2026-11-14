"""
core/tools/decision_bridge.py
=============================
Stage 1: Unified Decision Bridge for Vprofitables Copilot.

Bridges the Chatbot directly into `core/unified_logic.py`, ensuring:
1. Exact gate checks: passes_gate() for Volatility, Regime, R:R, and Sq9 alignment.
2. Exact ATR-based Entry, SL, T1, T2 levels computed via compute_levels().
3. Exact Kelly capital position sizing.
4. Identical verdicts between Terminal UI Advisor and Chatbot.
"""

import math
import sqlite3
import numpy as np
from datetime import date
from typing import Dict, Any, Optional, List
from core.paths import get_db_connection
from core.agents.agent_1_price import resolve_nifty50_symbol
from core.gann_math import sq9_levels
import core.unified_logic as ul


def evaluate_institutional_trade_setup(
    symbol: str,
    investment_type: str = "SWING",
    risk_preference: str = "balanced"
) -> Dict[str, Any]:
    """
    Evaluates a stock against the strict unified_logic decision gates.
    Returns a deterministic decision package.
    """
    resolved = resolve_nifty50_symbol(symbol) or symbol.strip().upper()
    inv_type = investment_type.upper()
    if inv_type not in ["SWING", "SHORT", "LONG"]:
        inv_type = "SWING"

    risk_pref = risk_preference.lower()
    if risk_pref not in ["low", "balanced", "high"]:
        risk_pref = "balanced"

    conn = get_db_connection(readonly=True)
    c = conn.cursor()

    query = """
        SELECT trade_date, open, high, low, close, volume, vwap, deliverable_pct
        FROM daily_prices
        WHERE symbol = ?
        ORDER BY trade_date DESC
        LIMIT 60
    """
    rows = c.execute(query, (resolved,)).fetchall()
    conn.close()

    if not rows or len(rows) < 20:
        return {
            "status": "error",
            "symbol": resolved,
            "error": f"Insufficient historical bars for {resolved} to run institutional gates."
        }

    rows = rows[::-1]
    closes = np.array([float(r[4]) if r[4] is not None else 0.0 for r in rows])
    highs = np.array([float(r[2]) if r[2] is not None else 0.0 for r in rows])
    lows = np.array([float(r[3]) if r[3] is not None else 0.0 for r in rows])
    volumes = np.array([float(r[5]) if r[5] is not None else 0.0 for r in rows])
    latest_date = rows[-1][0]
    cmp_price = closes[-1]

    # Calculate ATR14
    tr = np.maximum(highs[1:] - lows[1:], np.maximum(np.abs(highs[1:] - closes[:-1]), np.abs(lows[1:] - closes[:-1])))
    atr14 = float(np.mean(tr[-14:])) if len(tr) >= 14 else float(np.mean(tr))

    # Moving averages & Indicators
    sma20 = float(np.mean(closes[-20:]))
    sma50 = float(np.mean(closes[-50:])) if len(closes) >= 50 else sma20
    vol_sma20 = float(np.mean(volumes[-20:]))
    vol_spike = float(round(volumes[-1] / vol_sma20, 2)) if vol_sma20 > 0 else 1.0

    # 14D RSI
    deltas = np.diff(closes[-15:])
    gains = np.maximum(deltas, 0)
    losses = np.abs(np.minimum(deltas, 0))
    avg_gain = np.mean(gains)
    avg_loss = np.mean(losses)
    rsi14 = 50.0
    if avg_loss > 0:
        rs = avg_gain / avg_loss
        rsi14 = round(100.0 - (100.0 / (1.0 + rs)), 1)
    elif avg_gain > 0:
        rsi14 = 100.0

    # Regime
    if cmp_price > sma20 > sma50:
        regime = "BULL"
    elif cmp_price < sma20 < sma50:
        regime = "BEAR"
    else:
        regime = "SIDEWAYS"

    # Gann Sq9 levels
    levels_list = sq9_levels(cmp_price)
    all_sup = []
    all_res = []
    for lvl in levels_list:
        if lvl.below < cmp_price:
            all_sup.append({"price": float(lvl.below)})
        if lvl.above > cmp_price:
            all_res.append({"price": float(lvl.above)})

    all_sup = sorted(all_sup, key=lambda x: abs(x["price"] - cmp_price))
    all_res = sorted(all_res, key=lambda x: abs(x["price"] - cmp_price))

    nearest_sup = all_sup[0]["price"] if all_sup else round(cmp_price * 0.98, 2)
    nearest_res = all_res[0]["price"] if all_res else round(cmp_price * 1.02, 2)
    sq9_prox = abs(cmp_price - nearest_sup) / cmp_price

    # Compute entry levels via unified_logic.compute_levels
    levels = ul.compute_levels(
        inv_type=inv_type,
        risk_pref=risk_pref,
        price=cmp_price,
        all_sup=all_sup,
        all_res=all_res,
        atr14=atr14
    )

    entry = float(levels.get("entry", cmp_price))
    sl = float(levels.get("sl", cmp_price - 1.5 * atr14))
    t1 = float(levels.get("t1", nearest_res))
    t2 = float(levels.get("t2", round(t1 * 1.03, 2)))

    # Calculate actual R:R
    risk = max(0.1, entry - sl)
    reward = max(0.1, t1 - entry)
    rr_ratio = round(reward / risk, 2)

    # Run passes_gate
    passed, reject_reason = ul.passes_gate(
        inv_type=inv_type,
        is_single_stock=True,
        rsi=rsi14,
        price=cmp_price,
        sma20=sma20,
        sma50=sma50,
        regime=regime,
        vol_spike=vol_spike,
        sq9_proximity=sq9_prox,
        entry_rr=rr_ratio,
        symbol=resolved
    )

    # Kelly Sizing
    if passed and rr_ratio >= 1.5:
        # Standard Half-Kelly: f* = (p(b+1) - 1) / b
        win_prob = 0.55 if rsi14 < 65 else 0.45
        b = max(1.0, rr_ratio)
        kelly_f = max(0.0, (win_prob * (b + 1) - 1.0) / b)
        half_kelly = min(0.20, max(0.03, round(kelly_f * 0.5, 3)))
        position_size_pct = f"{round(half_kelly * 100, 1)}%"
        verdict = "BUY"
    else:
        position_size_pct = "0.0%"
        verdict = "REJECTED (NO TRADE)" if not passed else "HOLD / WAIT"

    return {
        "status": "success",
        "symbol": resolved,
        "as_of_date": latest_date,
        "cmp": cmp_price,
        "investment_type": inv_type,
        "verdict": verdict,
        "passed_gates": passed,
        "rejection_reason": reject_reason if not passed else None,
        "regime": regime,
        "rsi_14": rsi14,
        "atr_14": round(atr14, 2),
        "rvol": vol_spike,
        "entry": entry,
        "stop_loss": sl,
        "target_1": t1,
        "target_2": t2,
        "risk_reward_ratio": rr_ratio,
        "recommended_kelly_position": position_size_pct,
        "nearest_sq9_support": nearest_sup,
        "nearest_sq9_resistance": nearest_res
    }


def format_trade_setup_response(data: Dict[str, Any]) -> str:
    """Formats the decision package into an institutional trader advisory."""
    if data.get("status") == "error":
        return f"⚠️ **Data Notice:** {data.get('error')}"

    sym = data["symbol"]
    cmp_p = data["cmp"]
    inv_type = data["investment_type"]
    verdict = data["verdict"]
    passed = data["passed_gates"]
    entry = data["entry"]
    sl = data["stop_loss"]
    t1 = data["target_1"]
    t2 = data["target_2"]
    rr = data["risk_reward_ratio"]
    kelly = data["recommended_kelly_position"]
    regime = data["regime"]
    atr = data["atr_14"]
    rvol = data["rvol"]

    if passed:
        header_badge = f"### 🟢 Institutional Trade Advisory: **{sym}** ({inv_type})"
        gate_summary = f"**Status:** ✅ **PASSED ALL INSTITUTIONAL GATES**"
        action_text = f"**Action Plan:** **INITIATE BUY** at **₹{entry:,.2f}** (or on 15m pullback near support)"
    else:
        header_badge = f"### 🛑 Institutional Risk Advisory: **{sym}** ({inv_type})"
        gate_summary = f"**Status:** ❌ **REJECTED BY RISK GATES**\n- **Gate Veto:** {data.get('rejection_reason', 'Unfavorable Risk:Reward profile')}"
        action_text = f"**Action Plan:** **NO TRADE** — Capital preservation active. Do not chase."

    risk_pct = round(((entry - sl) / entry) * 100, 2)
    reward_pct = round(((t1 - entry) / entry) * 100, 2)

    return f"""{header_badge}

---

#### 1️⃣ Executive Decision & Gate Validation
- {gate_summary}
- **Market Regime:** **{regime}** (RSI: {data['rsi_14']} | RVOL: {rvol}x | ATR14: ₹{atr:,.2f})
- {action_text}

---

#### 2️⃣ Calculated Execution Box (Gann Sq9 + ATR Math)
- **Current Price (CMP):** ₹{cmp_p:,.2f}
- **Target Entry Zone:** **₹{entry:,.2f}**
- **Invalidation Stop-Loss (SL):** **₹{sl:,.2f}** (-{risk_pct}%) *[1.0× ATR14 below structure]*
- **Primary Target (T1):** **₹{t1:,.2f}** (+{reward_pct}%) *[Gann Sq9 Resistance]*
- **Extended Target (T2):** **₹{t2:,.2f}** (+{round(((t2 - entry) / entry) * 100, 2)}%)
- **Calculated Risk-to-Reward (R:R):** **{rr} : 1** *(Minimum required threshold: 1.50x)*

---

#### 3️⃣ Portfolio & Risk Management (Kelly Optimization)
- **Recommended Position Sizing:** **{kelly}** of active risk capital
- **Max Portfolio Risk Tolerance:** Strictly exit if daily close prints below ₹{sl:,.2f}.
- **Nearest Structural Pivot Support:** ₹{data['nearest_sq9_support']:,.2f}
"""


def scan_top_swing_trade_setups(top_n: int = 3, min_price: float = 30.0) -> List[Dict[str, Any]]:
    """
    Scans the institutional universe for the best swing trade setups that
    have PASSED all unified_logic risk and gate checks with favorable R:R (>= 1.5).
    """
    try:
        from data.instruments import ALL_INSTRUMENTS
        candidates = [s for s, inst in ALL_INSTRUMENTS.items() if getattr(inst, 'instrument_type', '') == 'EQUITY']
    except Exception:
        candidates = []

    if not candidates:
        conn = get_db_connection(readonly=True)
        candidates = [r[0] for r in conn.execute("SELECT DISTINCT symbol FROM daily_prices").fetchall()]
        conn.close()

    passed_setups = []
    for sym in candidates:
        try:
            res = evaluate_institutional_trade_setup(sym, investment_type="SWING")
            if (
                res.get("status") == "success"
                and res.get("passed_gates")
                and res.get("verdict") == "BUY"
                and res.get("cmp", 0) >= min_price
                and res.get("risk_reward_ratio", 0) >= 1.5
            ):
                passed_setups.append(res)
                # Optimization: stop scanning once we collect a strong pool of 15 candidates
                if len(passed_setups) >= 20:
                    break
        except Exception:
            continue

    # Rank by Risk-to-Reward ratio descending
    passed_setups.sort(key=lambda x: x.get("risk_reward_ratio", 0), reverse=True)
    return passed_setups[:top_n]


def format_top_swing_setups_response(setups: List[Dict[str, Any]]) -> str:
    """Formats the top ranked swing setups into an institutional comparison overview."""
    if not setups:
        return "⚠️ **Institutional Trade Advisory:** No equities currently pass all strict institutional risk and R:R gates (minimum R:R >= 1.50). Capital preservation active."

    n = len(setups)
    symbols_list = ", ".join([f"**{s['symbol']}**" for s in setups])
    out = [f"### 🎯 Institutional Top {n} Swing Trade Setups: {symbols_list}\n"]
    out.append("Ranked by calculated **Risk-to-Reward (R:R)** and validated by **Gann Square of 9**, **ATR-14**, and **Kelly Optimization**:\n")

    for idx, s in enumerate(setups, 1):
        sym = s["symbol"]
        cmp_p = s["cmp"]
        entry = s["entry"]
        sl = s["stop_loss"]
        t1 = s["target_1"]
        t2 = s["target_2"]
        rr = s["risk_reward_ratio"]
        kelly = s["recommended_kelly_position"]
        regime = s["regime"]
        risk_pct = round(((entry - sl) / entry) * 100, 2)
        gain_pct = round(((t1 - entry) / entry) * 100, 2)

        out.append(f"---")
        out.append(f"#### #{idx} 🟢 **{sym}** — R:R: **{rr}:1** | Kelly Allocation: **{kelly}**")
        out.append(f"- **Current Price (CMP):** ₹{cmp_p:,.2f} | **Target Entry Zone:** **₹{entry:,.2f}**")
        out.append(f"- **Invalidation Stop-Loss (SL):** **₹{sl:,.2f}** (-{risk_pct}%) *[Structure SL]*")
        out.append(f"- **Primary Target (T1):** **₹{t1:,.2f}** (+{gain_pct}%) *[Gann Sq9 Resistance]*")
        out.append(f"- **Extended Target (T2):** **₹{t2:,.2f}** (+{round(((t2 - entry) / entry) * 100, 2)}%)")
        out.append(f"- **Regime & Momentum:** Regime: **{regime}** | 14-RSI: **{s['rsi_14']}** | ATR14: **₹{s['atr_14']:,.2f}**\n")

    return "\n".join(out)

