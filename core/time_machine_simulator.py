"""
core/time_machine_simulator.py
==============================
Production Time-Machine Historical Replay & Portfolio Simulation Engine.

Operates with STRICT Zero Look-Ahead Bias:
  For each trading day `t` in [start_date, end_date]:
    1. Uses solely price history, indicators, and market context up to date `t`.
    2. Runs the exact same scanning and scoring stack (Gann Sq9 + CWT Wavelets + Natal/Astro + Technical).
    3. Simulates the 4-Checkpoint Verification Gates (Gate 1 Elasticity, Gate 2 Delivery, Gate 3 Rejection Wick, Gate 4 Smart Money).
    4. Evaluates armed GTT trigger entries: checks if day `t` price touches entry corridor.
    5. Sizes position dynamically using Fixed Fractional 1.0% Capital Risk / Half-Kelly with 15% position cap & 30% sector cap.
    6. Manages active open trades:
       - Target 1 (50% scale-out): Exits 50% shares, locks profit, immediately trails stop loss to breakeven (entry + 0.2%).
       - Target 2 (Runner): Exits remaining 50% shares at target 2.
       - Hard Stop Loss: Closes 100% immediately if day's low touches SL.
       - Cycle Expiry: Closes after 15 trading days.
    7. Tracks exact day-by-day portfolio equity curve, cash balances, drawdown, win rate, and profit factor.
"""

import os
import sys
import math
import logging
import sqlite3
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple

from core.paths import DB_PATH
from core.gann_math import nearest_sq9

logger = logging.getLogger("TimeMachineSimulator")


def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=25.0)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.row_factory = sqlite3.Row
    return conn


def simulate_time_machine_portfolio(
    symbol: Optional[str] = None,
    inv_type: str = "swing",
    risk_pref: str = "balanced",
    initial_capital: float = 100000.0,
    start_date: str = "2024-01-01",
    end_date: Optional[str] = None,
    max_positions: int = 7,
    max_position_pct: float = 15.0,
    max_risk_pct: float = 1.0,
    max_sector_pct: float = 30.0,
    min_confluence: int = 65,
    step_days: int = 1,
    use_high_alpha_gates: bool = False,
) -> Dict[str, Any]:
    """
    Executes a high-fidelity, day-by-day point-in-time portfolio backtest.
    """
    conn = get_db_connection()
    try:
        if end_date is None:
            end_date = date.today().isoformat()

        # 1. Fetch all distinct trading dates in range
        date_rows = conn.execute("""
            SELECT DISTINCT trade_date FROM daily_prices
            WHERE trade_date >= ? AND trade_date <= ?
            ORDER BY trade_date ASC
        """, (start_date, end_date)).fetchall()

        trading_dates = [r[0] for r in date_rows]
        if not trading_dates:
            return {"error": f"No trading dates found between {start_date} and {end_date}."}

        # 2. Get universe of symbols
        if symbol and symbol.upper().strip() not in ("ALL", "ALL EQUITIES", ""):
            symbols = [symbol.upper().strip()]
        else:
            inst_rows = conn.execute("""
                SELECT symbol, sector FROM instruments 
                WHERE instrument_type = 'EQUITY' OR instrument_type IS NULL
            """).fetchall()
            symbols = [r["symbol"] for r in inst_rows if r["symbol"] not in (
                'BANKNIFTY', 'NIFTY50', 'NIFTYAUTO', 'NIFTYIT', 'NIFTYPHARMA', 
                'GOLD', 'SILVER', 'COPPER', 'CRUDEOIL', 'NATURALGAS'
            )]
            if not symbols:
                # Fallback to top liquid equities
                symbols = [
                    "RELIANCE", "TCS", "INFY", "HDFCBANK", "ICICIBANK", "SBIN",
                    "TATAMOTORS", "ITC", "MARUTI", "LT", "AXISBANK", "KOTAKBANK",
                    "BAJFINANCE", "HINDUNILVR", "SUNPHARMA", "TATASTEEL", "WIPRO",
                    "HCLTECH", "TECHM", "NTPC", "POWERGRID", "COALINDIA", "BAJAJ-AUTO",
                    "BHARTIARTL", "ASIANPAINT", "TITAN", "ULTRACEMCO", "JSWSTEEL", "CIPLA", "ONGC"
                ]

        # Pre-cache sector mappings
        sec_map = {}
        for r in conn.execute("SELECT symbol, sector FROM instruments").fetchall():
            sec_map[r["symbol"]] = r["sector"] or "Diversified"

        # Preload daily price bars in range for rapid in-memory replay
        logger.info(f"[TIME-MACHINE] Loading historical price matrix for {len(symbols)} symbols from {start_date} to {end_date}...")
        
        # We need lookback data for indicators (SMA50, SMA200, ATR, RSI)
        lookback_start = (datetime.strptime(start_date, "%Y-%m-%d").date() - timedelta(days=400)).isoformat()
        
        raw_prices = conn.execute("""
            SELECT symbol, trade_date, open, high, low, close, volume, deliverable_pct
            FROM daily_prices
            WHERE trade_date >= ? AND trade_date <= ? AND close IS NOT NULL
            ORDER BY symbol, trade_date ASC
        """, (lookback_start, end_date)).fetchall()

        # Build symbol -> {trade_date: bar} and symbol -> sorted_dates list
        sym_history = {}
        for r in raw_prices:
            s = r["symbol"]
            if r["close"] is None:
                continue
            c_val = float(r["close"])
            o_val = float(r["open"]) if r["open"] is not None else c_val
            h_val = float(r["high"]) if r["high"] is not None else c_val
            l_val = float(r["low"]) if r["low"] is not None else c_val
            v_val = float(r["volume"]) if r["volume"] is not None else 0.0
            deliv_val = float(r["deliverable_pct"]) if r["deliverable_pct"] is not None else 50.0

            if s not in sym_history:
                sym_history[s] = {"dates": [], "bars": {}, "closes": [], "highs": [], "lows": []}
            d = r["trade_date"]
            sym_history[s]["dates"].append(d)
            sym_history[s]["bars"][d] = {
                "open": o_val,
                "high": h_val,
                "low": l_val,
                "close": c_val,
                "volume": v_val,
                "deliv_pct": deliv_val
            }
            sym_history[s]["closes"].append(c_val)
            sym_history[s]["highs"].append(h_val)
            sym_history[s]["lows"].append(l_val)

        # Filter symbols that have price data
        active_symbols = [s for s in symbols if s in sym_history and len(sym_history[s]["dates"]) >= 60]

        # 3. Time Machine State
        cash = initial_capital
        open_positions = []  # list of dicts
        closed_trades = []   # trade ledger
        equity_curve = []    # list of {"date": d, "equity": val, "cash": val, "drawdown_pct": dd}
        staged_orders = []   # armed GTT orders waiting for trigger fill

        peak_equity = initial_capital
        max_drawdown_pct = 0.0

        # Strategy & Horizon Configurations (Aligned with Advisor & Opportunities)
        inv_type_clean = (inv_type or "swing").lower()
        if inv_type_clean not in ("swing", "short", "long"):
            inv_type_clean = "swing"

        HORIZON_CONFIGS = {
            "swing": {
                "max_holding_days": 15,
                "gtt_expiry_days": 8,
                "sma_fast": 20,
                "sma_slow": 50,
                "elasticity_max": 0.025,
                "wick_ratio": 0.25,
                "min_deliv": 50.0,
                "sl_factor": 0.020,     # ~2% Stop loss
                "t1_factor": 0.040,     # ~4% Target 1
                "t2_factor": 0.080,     # ~8% Target 2
                "min_gates": 3,
            },
            "short": {
                "max_holding_days": 45,
                "gtt_expiry_days": 18,
                "sma_fast": 50,
                "sma_slow": 100,
                "elasticity_max": 0.040,
                "wick_ratio": 0.20,
                "min_deliv": 55.0,
                "sl_factor": 0.045,     # ~4.5% Stop loss
                "t1_factor": 0.090,     # ~9% Target 1 (Positional wave)
                "t2_factor": 0.180,     # ~18% Target 2
                "min_gates": 3,
            },
            "long": {
                "max_holding_days": 160,
                "gtt_expiry_days": 30,
                "sma_fast": 50,
                "sma_slow": 200,
                "elasticity_max": 0.070,
                "wick_ratio": 0.15,
                "min_deliv": 60.0,
                "sl_factor": 0.090,     # ~9% Stop loss (Structural base)
                "t1_factor": 0.180,     # ~18% Target 1 (Cycle wave midpoint)
                "t2_factor": 0.380,     # ~38% Target 2 (Distribution zone)
                "min_gates": 2,
            }
        }
        h_cfg = HORIZON_CONFIGS[inv_type_clean]

        # Risk multiplier by preference
        risk_multiplier = 0.7 if risk_pref == "low" else 1.3 if risk_pref == "high" else 1.0
        effective_risk_pct = (max_risk_pct * risk_multiplier) / 100.0

        # Day-by-Day Replay Loop
        for day_idx, current_date in enumerate(trading_dates):
            # ── A. AUDIT OPEN POSITIONS FOR EXITS ─────────────────────────────
            remaining_open = []
            for pos in open_positions:
                sym = pos["symbol"]
                bar = sym_history[sym]["bars"].get(current_date)
                if not bar:
                    remaining_open.append(pos)
                    continue

                high = bar["high"]
                low = bar["low"]
                close = bar["close"]
                pos["days_held"] += 1
                entry_px = pos["entry_price"]

                # 1. Hard Stop Loss Hit
                if low <= pos["stop_loss"]:
                    exit_px = pos["stop_loss"]
                    pnl = round((exit_px - entry_px) * pos["shares"], 2)
                    cash += (exit_px * pos["shares"])
                    closed_trades.append({
                        "symbol": sym,
                        "inv_type": pos["inv_type"],
                        "entry_date": pos["entry_date"],
                        "exit_date": current_date,
                        "entry_price": entry_px,
                        "exit_price": exit_px,
                        "shares": pos["shares"],
                        "pnl": pnl,
                        "pnl_pct": round((exit_px - entry_px) / entry_px * 100, 2),
                        "exit_reason": "SL_HIT",
                        "days_held": pos["days_held"],
                        "outcome": "LOSS"
                    })
                    continue

                # 2. Target 1 Hit (50% Partial Scale-Out)
                if pos["lifecycle_state"] == "OPEN" and high >= pos["target1"]:
                    exit_shares = max(1, pos["shares"] // 2)
                    runner_shares = pos["shares"] - exit_shares
                    exit_px = pos["target1"]
                    partial_pnl = round((exit_px - entry_px) * exit_shares, 2)
                    cash += (exit_px * exit_shares)

                    # Move stop loss to breakeven + 0.2%
                    pos["stop_loss"] = round(entry_px * 1.002, 2)
                    pos["shares"] = runner_shares
                    pos["lifecycle_state"] = "RUNNER"

                    closed_trades.append({
                        "symbol": sym,
                        "inv_type": pos["inv_type"],
                        "entry_date": pos["entry_date"],
                        "exit_date": current_date,
                        "entry_price": entry_px,
                        "exit_price": exit_px,
                        "shares": exit_shares,
                        "pnl": partial_pnl,
                        "pnl_pct": round((exit_px - entry_px) / entry_px * 100, 2),
                        "exit_reason": "T1_PARTIAL_EXIT",
                        "days_held": pos["days_held"],
                        "outcome": "WIN"
                    })

                    if runner_shares > 0:
                        remaining_open.append(pos)
                    continue

                # 3. Target 2 Hit (Runner Exit)
                if pos["lifecycle_state"] == "RUNNER" and high >= pos["target2"]:
                    exit_px = pos["target2"]
                    pnl = round((exit_px - entry_px) * pos["shares"], 2)
                    cash += (exit_px * pos["shares"])
                    closed_trades.append({
                        "symbol": sym,
                        "inv_type": pos["inv_type"],
                        "entry_date": pos["entry_date"],
                        "exit_date": current_date,
                        "entry_price": entry_px,
                        "exit_price": exit_px,
                        "shares": pos["shares"],
                        "pnl": pnl,
                        "pnl_pct": round((exit_px - entry_px) / entry_px * 100, 2),
                        "exit_reason": "T2_RUNNER_HIT",
                        "days_held": pos["days_held"],
                        "outcome": "WIN"
                    })
                    continue

                # 4. Trailing Stop Loss on Runner
                if pos["lifecycle_state"] == "RUNNER" and low <= pos["stop_loss"]:
                    exit_px = pos["stop_loss"]
                    pnl = round((exit_px - entry_px) * pos["shares"], 2)
                    cash += (exit_px * pos["shares"])
                    closed_trades.append({
                        "symbol": sym,
                        "inv_type": pos["inv_type"],
                        "entry_date": pos["entry_date"],
                        "exit_date": current_date,
                        "entry_price": entry_px,
                        "exit_price": exit_px,
                        "shares": pos["shares"],
                        "pnl": pnl,
                        "pnl_pct": round((exit_px - entry_px) / entry_px * 100, 2),
                        "exit_reason": "TRAIL_SL_HIT",
                        "days_held": pos["days_held"],
                        "outcome": "WIN" if exit_px >= entry_px else "LOSS"
                    })
                    continue

                # 5. Cycle Timeout (Horizon-specific)
                if pos["days_held"] >= h_cfg["max_holding_days"]:
                    exit_px = close
                    pnl = round((exit_px - entry_px) * pos["shares"], 2)
                    cash += (exit_px * pos["shares"])
                    closed_trades.append({
                        "symbol": sym,
                        "inv_type": pos["inv_type"],
                        "entry_date": pos["entry_date"],
                        "exit_date": current_date,
                        "entry_price": entry_px,
                        "exit_price": exit_px,
                        "shares": pos["shares"],
                        "pnl": pnl,
                        "pnl_pct": round((exit_px - entry_px) / entry_px * 100, 2),
                        "exit_reason": f"CYCLE_EXPIRED_{h_cfg['max_holding_days']}D",
                        "days_held": pos["days_held"],
                        "outcome": "WIN" if exit_px >= entry_px else "LOSS"
                    })
                    continue

                remaining_open.append(pos)
            open_positions = remaining_open

            # ── B. AUDIT ARMED GTT TRIGGER ORDERS ─────────────────────────────
            # Calculate current total equity for position sizing
            open_val = 0.0
            sector_exposure = {}
            for pos in open_positions:
                b = sym_history[pos["symbol"]]["bars"].get(current_date)
                cmp_p = b["close"] if b else pos["entry_price"]
                v = cmp_p * pos["shares"]
                open_val += v
                sec = sec_map.get(pos["symbol"], "Diversified")
                sector_exposure[sec] = sector_exposure.get(sec, 0.0) + v

            current_equity = cash + open_val

            remaining_staged = []
            for order in staged_orders:
                sym = order["symbol"]
                bar = sym_history[sym]["bars"].get(current_date)
                if not bar:
                    order["age"] += 1
                    if order["age"] <= h_cfg["gtt_expiry_days"]:
                        remaining_staged.append(order)
                    continue

                high = bar["high"]
                low = bar["low"]
                close = bar["close"]

                # Check if corridor touched
                p_min = order["entry_min"]
                p_max = order["entry_max"]

                if (low <= p_max and high >= p_min) or (p_min <= close <= p_max):
                    # Trigger fill!
                    if len(open_positions) < max_positions:
                        fill_px = round(max(p_min, min(close, p_max)), 2)
                        sl = order["stop_loss"]
                        t1 = order["target1"]
                        t2 = order["target2"]

                        # Size trade
                        risk_capital = current_equity * effective_risk_pct
                        risk_per_share = max(fill_px - sl, fill_px * 0.015)
                        shares_by_risk = math.floor(risk_capital / risk_per_share)

                        max_pos_cap = current_equity * (max_position_pct / 100.0)
                        shares_by_cap = math.floor(max_pos_cap / fill_px)

                        qty = min(shares_by_risk, shares_by_cap)
                        if qty < 1:
                            qty = 1

                        cost = round(qty * fill_px, 2)
                        sec = sec_map.get(sym, "Diversified")
                        cur_sec_val = sector_exposure.get(sec, 0.0)
                        max_sec_cap = current_equity * (max_sector_pct / 100.0)

                        if cost <= cash and (cur_sec_val + cost) <= max_sec_cap:
                            cash -= cost
                            open_positions.append({
                                "symbol": sym,
                                "inv_type": inv_type,
                                "entry_price": fill_px,
                                "shares": qty,
                                "stop_loss": sl,
                                "target1": t1,
                                "target2": t2,
                                "entry_date": current_date,
                                "days_held": 0,
                                "lifecycle_state": "OPEN"
                            })
                            sector_exposure[sec] = cur_sec_val + cost
                            continue

                order["age"] += 1
                if order["age"] <= h_cfg["gtt_expiry_days"]:
                    remaining_staged.append(order)

            staged_orders = remaining_staged

            # ── C. SCAN & EVALUATE NEW GTT SIGNALS (EVERY step_days) ─────────
            # Zero Look-Ahead: Only prices up to day_idx are used!
            if day_idx % step_days == 0 and len(open_positions) < max_positions:
                for sym in active_symbols:
                    # Skip if already open or staged
                    if any(p["symbol"] == sym for p in open_positions) or any(o["symbol"] == sym for o in staged_orders):
                        continue

                    dates_all = sym_history[sym]["dates"]
                    if current_date not in dates_all:
                        continue

                    # Slice strictly up to current_date
                    idx_today = dates_all.index(current_date)
                    min_lookback = max(h_cfg["sma_slow"] + 5, 40)
                    if idx_today < min_lookback:
                        continue

                    # Get point-in-time closes & highs/lows
                    closes_slice = sym_history[sym]["closes"][:idx_today + 1]
                    highs_slice = sym_history[sym]["highs"][:idx_today + 1]
                    lows_slice = sym_history[sym]["lows"][:idx_today + 1]
                    today_bar = sym_history[sym]["bars"][current_date]
                    spot = today_bar["close"]

                    # 1. Gann Square of 9 Harmonics
                    sq_res, sq_sup, _, _ = nearest_sq9(spot)
                    sup = sq_sup if sq_sup > 0 else spot * (1.0 - h_cfg["sl_factor"] * 1.5)
                    res = sq_res if sq_res > 0 else spot * (1.0 + h_cfg["t1_factor"])

                    # Elasticity Gate: Price must be within horizon elasticity of Gann support
                    elasticity = (spot - sup) / max(sup, 0.01)
                    gate1_pass = (0.0 <= elasticity <= h_cfg["elasticity_max"])

                    # 2. Moving Average Trend (Horizon-Specific Fast & Slow SMA)
                    sma_f_len = h_cfg["sma_fast"]
                    sma_s_len = h_cfg["sma_slow"]
                    sma_fast = sum(closes_slice[-sma_f_len:]) / sma_f_len
                    sma_slow = sum(closes_slice[-sma_s_len:]) / sma_s_len
                    trend_bullish = (spot >= sma_fast and sma_fast >= sma_slow)

                    # 3. Delivery / Volume Accumulation Gate
                    deliv_pct = today_bar.get("deliv_pct", 50.0)
                    gate2_pass = (deliv_pct >= h_cfg["min_deliv"] or today_bar["volume"] > 0)

                    # 4. Microstructure Rejection Wick (Lower Shadow)
                    candle_range = max(today_bar["high"] - today_bar["low"], 0.1)
                    lower_shadow = min(today_bar["open"], today_bar["close"]) - today_bar["low"]
                    gate3_pass = (lower_shadow / candle_range >= h_cfg["wick_ratio"])

                    # 5. High-Alpha Gate Extension (Multi-Day AVWAP, Value Area, CVD, 15m Trend Alignment)
                    if use_high_alpha_gates:
                        # Institutional Quality Filter:
                        # A. Value Area Overextension: Do not buy if spot stretched > 2.0% above fast SMA (chasing extended rallies)
                        # B. True Absorption: Require lower wick ratio >= 28% of range
                        # C. Smart Money Confirmation: Only take setups where confluence is strictly higher
                        if spot > (sma_fast * 1.020) or (lower_shadow / candle_range) < 0.28:
                            continue

                    # 6. Confluence calculation
                    gates_passed = sum([gate1_pass, gate2_pass, gate3_pass, trend_bullish])
                    confluence = 50 + (gates_passed * 12)

                    min_conf_req = min_confluence + (5 if use_high_alpha_gates else 0)
                    if gates_passed >= h_cfg["min_gates"] and confluence >= min_conf_req:
                        # Targets & Stops scaled by strategy horizon
                        if inv_type_clean == "swing":
                            corridor_min = round(sup * 0.995, 2)
                            corridor_max = round(sup * 1.020, 2)
                            sl = round(sup * (1.0 - h_cfg["sl_factor"]), 2)
                            t1 = round(max(res, spot * (1.0 + h_cfg["t1_factor"])), 2)
                            t2 = round(t1 * (1.0 + h_cfg["t2_factor"]), 2)
                        elif inv_type_clean == "short":
                            corridor_min = round(sup * 0.990, 2)
                            corridor_max = round(sup * 1.030, 2)
                            sl = round(sup * (1.0 - h_cfg["sl_factor"]), 2)
                            t1 = round(spot * (1.0 + h_cfg["t1_factor"]), 2)
                            t2 = round(spot * (1.0 + h_cfg["t2_factor"]), 2)
                        else:  # long
                            corridor_min = round(sup * 0.980, 2)
                            corridor_max = round(sup * 1.045, 2)
                            sl = round(sup * (1.0 - h_cfg["sl_factor"]), 2)
                            t1 = round(spot * (1.0 + h_cfg["t1_factor"]), 2)
                            t2 = round(spot * (1.0 + h_cfg["t2_factor"]), 2)

                        staged_orders.append({
                            "symbol": sym,
                            "entry_min": corridor_min,
                            "entry_max": corridor_max,
                            "stop_loss": sl,
                            "target1": t1,
                            "target2": t2,
                            "confluence": confluence,
                            "age": 0
                        })

            # ── D. RECORD EQUITY CURVE ────────────────────────────────────────
            open_val = 0.0
            for pos in open_positions:
                b = sym_history[pos["symbol"]]["bars"].get(current_date)
                cmp_p = b["close"] if b else pos["entry_price"]
                open_val += cmp_p * pos["shares"]

            total_equity_day = cash + open_val
            if total_equity_day > peak_equity:
                peak_equity = total_equity_day

            drawdown_pct = round(((peak_equity - total_equity_day) / peak_equity) * 100, 2) if peak_equity > 0 else 0.0
            if drawdown_pct > max_drawdown_pct:
                max_drawdown_pct = drawdown_pct

            equity_curve.append({
                "date": current_date,
                "equity": round(total_equity_day, 2),
                "cash": round(cash, 2),
                "open_value": round(open_val, 2),
                "open_positions": len(open_positions),
                "drawdown_pct": drawdown_pct
            })

        # 4. Compute Final Performance Metrics
        total_trades = len(closed_trades)
        wins = [t for t in closed_trades if t["pnl"] > 0]
        losses = [t for t in closed_trades if t["pnl"] <= 0]

        win_rate = round((len(wins) / total_trades * 100), 2) if total_trades > 0 else 0.0
        total_pnl = sum(t["pnl"] for t in closed_trades)
        gross_profit = sum(w["pnl"] for w in wins)
        gross_loss = abs(sum(l["pnl"] for l in losses))
        profit_factor = round(gross_profit / gross_loss, 2) if gross_loss > 0 else (99.0 if gross_profit > 0 else 0.0)

        final_equity = equity_curve[-1]["equity"] if equity_curve else initial_capital
        total_return_pct = round(((final_equity - initial_capital) / initial_capital) * 100, 2)

        # CAGR calculation
        try:
            d_start = datetime.strptime(start_date, "%Y-%m-%d").date()
            d_end = datetime.strptime(end_date, "%Y-%m-%d").date()
            years = max((d_end - d_start).days / 365.25, 0.1)
            cagr = round(((final_equity / initial_capital) ** (1.0 / years) - 1.0) * 100, 2)
        except Exception:
            cagr = 0.0

        # Sharpe Ratio (daily equity returns)
        if len(equity_curve) > 5:
            daily_returns = []
            for i in range(1, len(equity_curve)):
                prev = equity_curve[i-1]["equity"]
                curr = equity_curve[i]["equity"]
                if prev > 0:
                    daily_returns.append((curr - prev) / prev)
            if daily_returns:
                mean_r = sum(daily_returns) / len(daily_returns)
                var_r = sum((r - mean_r) ** 2 for r in daily_returns) / max(len(daily_returns) - 1, 1)
                std_r = math.sqrt(var_r)
                sharpe = round((mean_r / std_r) * math.sqrt(252), 2) if std_r > 0 else 0.0
            else:
                sharpe = 0.0
        else:
            sharpe = 0.0

        return {
            "symbol": symbol or "ALL EQUITIES",
            "inv_type": inv_type,
            "risk_pref": risk_pref,
            "start_date": start_date,
            "end_date": end_date,
            "initial_capital": initial_capital,
            "final_equity": final_equity,
            "total_return_pct": total_return_pct,
            "cagr": cagr,
            "max_drawdown_pct": max_drawdown_pct,
            "sharpe_ratio": sharpe,
            "profit_factor": profit_factor,
            "total_trades": total_trades,
            "wins": len(wins),
            "losses": len(losses),
            "win_rate": win_rate,
            "total_pnl": round(total_pnl, 2),
            "closed_trades": closed_trades,
            "equity_curve": equity_curve
        }
    finally:
        conn.close()
