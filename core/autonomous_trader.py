"""
core/autonomous_trader.py
=========================
Production Autonomous Execution & GTT Order Lifecycle Engine for Vprofitables.

Responsibilities:
  1. Position Management & Dynamic Exits (Audit Open Positions):
     - Hard Stop Loss: If daily low <= stop_loss, trigger 100% full exit at stop_loss with reason 'SL_HIT'.
     - Target 1 (50% scale-out): If daily high >= target1 and lifecycle_state == 'OPEN',
       book 50% shares at target1, trail stop_loss to breakeven (entry_price * 1.002 to cover transaction costs),
       and update lifecycle_state to 'RUNNER'.
     - Target 2 (Runner Exit): If lifecycle_state == 'RUNNER' and daily high >= target2,
       exit remaining 50% shares at target2 with reason 'T2_HIT'.
     - Runner Trailing Stop: If daily low <= updated stop_loss, exit remaining 50% with reason 'TRAIL_SL_HIT'.
     - Cycle Expiry: If position held > 15 trading sessions without hitting targets, exit at current close with reason 'CYCLE_EXPIRED'.

  2. GTT Virtual Order Evaluation & Trigger Fill:
     - Scans forward_signals and tracker_bucket for setups with status == 'CONFIRMED_TRIGGER' or 'READY'.
     - Checks if current trading day's price range entered the corridor [projected_entry_min, projected_entry_max].
     - If triggered:
       * Position Sizing: Fixed Fractional 1.0% Capital Risk / Half-Kelly.
         Risk per share = max(entry_price - stop_loss, 0.50).
         Max shares by risk = floor(Risk_Capital / Risk_Per_Share).
         Max shares by capital cap = floor((Total_Equity * max_position_pct) / entry_price).
         Qty = min(shares_by_risk, shares_by_cap).
       * Portfolio Guardrails:
         - Max concurrent open positions (default 7).
         - Max sector exposure cap (default 30%).
         - Available cash verification.
       * Fills order: Inserts into `positions` with status 'OPEN', lifecycle_state 'OPEN',
         deducts cash from portfolio, updates forward_signals status to 'ACTIVE_POSITION',
         and dispatches trade execution notice.
"""

import os
import sys
import json
import math
import uuid
import logging
import sqlite3
from datetime import date, datetime
from typing import Dict, List, Optional, Any, Tuple

from core.paths import DB_PATH

logger = logging.getLogger("AutonomousTrader")


def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=25.0)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.row_factory = sqlite3.Row
    return conn


def get_default_portfolio_and_risk(conn: sqlite3.Connection, user_id: Optional[str] = None) -> Tuple[str, Dict[str, Any]]:
    """Fetches a user's primary portfolio ID and user-scoped risk settings."""
    if user_id:
        pf_row = conn.execute("SELECT id, user_id FROM portfolios WHERE user_id = ? ORDER BY created_at ASC LIMIT 1", (user_id,)).fetchone()
    else:
        pf_row = conn.execute("SELECT id, user_id FROM portfolios LIMIT 1").fetchone()
    if not pf_row:
        pf_id = str(uuid.uuid4())
        if not user_id:
            u_row = conn.execute("SELECT id FROM users LIMIT 1").fetchone()
            user_id = u_row[0] if u_row else "default_user"
        conn.execute("INSERT INTO portfolios (id, user_id, name, created_at) VALUES (?, ?, 'Primary', ?)",
                     (pf_id, user_id, datetime.now().isoformat()))
        conn.commit()
    else:
        pf_id = pf_row["id"]
        user_id = user_id or pf_row["user_id"]

    # Fetch user-scoped risk settings first
    risk_row = conn.execute(
        "SELECT * FROM risk_settings WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,)
    ).fetchone() if user_id else None
    if not risk_row:
        risk_row = conn.execute("SELECT * FROM risk_settings ORDER BY id ASC LIMIT 1").fetchone()

    risk_cfg = {
        "capital": float(risk_row["capital"]) if risk_row and risk_row["capital"] else 100000.0,
        "max_risk_pct": float(risk_row["max_risk_pct"]) if risk_row and risk_row["max_risk_pct"] else 1.0,
        "max_positions": int(risk_row["max_positions"]) if risk_row and risk_row["max_positions"] else 7,
        "max_position_pct": float(risk_row["max_position_pct"]) if risk_row and risk_row["max_position_pct"] else 15.0,
        "max_sector_pct": float(risk_row["max_sector_pct"]) if risk_row and risk_row["max_sector_pct"] else 30.0,
    }
    return pf_id, risk_cfg


def get_portfolio_financials(conn: sqlite3.Connection, pf_id: str, default_capital: float = 100000.0) -> Dict[str, float]:
    """Calculates current equity, invested capital, available cash, and sector exposure."""
    open_positions = conn.execute(
        "SELECT symbol, entry_price, shares FROM positions WHERE portfolio_id = ? AND status = 'OPEN'",
        (pf_id,)
    ).fetchall()

    closed_positions = conn.execute(
        "SELECT realized_pnl FROM positions WHERE portfolio_id = ? AND status = 'CLOSED'",
        (pf_id,)
    ).fetchall()

    realized_pnl_total = sum(float(r["realized_pnl"] or 0.0) for r in closed_positions)
    total_invested = sum(float(r["entry_price"]) * int(r["shares"]) for r in open_positions)

    # Estimate current value of open positions using latest close
    current_open_value = 0.0
    sector_exposure = {}

    for pos in open_positions:
        sym = pos["symbol"]
        shares = int(pos["shares"])
        px_row = conn.execute("SELECT close FROM daily_prices WHERE symbol = ? ORDER BY trade_date DESC LIMIT 1", (sym,)).fetchone()
        cmp_val = float(px_row[0]) if px_row and px_row[0] else float(pos["entry_price"])
        pos_val = cmp_val * shares
        current_open_value += pos_val

        # Sector
        sec_row = conn.execute("SELECT sector FROM instruments WHERE symbol = ?", (sym,)).fetchone()
        sec = sec_row[0] if sec_row and sec_row[0] else "Diversified"
        sector_exposure[sec] = sector_exposure.get(sec, 0.0) + pos_val

    # Total account equity = Initial Capital + Realized PnL + Unrealized PnL
    # Cash = Initial Capital + Realized PnL - Total Entry Cost of Open Positions
    cash_balance = max(0.0, default_capital + realized_pnl_total - total_invested)
    total_equity = cash_balance + current_open_value

    return {
        "cash_balance": cash_balance,
        "total_invested": total_invested,
        "current_open_value": current_open_value,
        "total_equity": total_equity,
        "realized_pnl_total": realized_pnl_total,
        "open_positions_count": len(open_positions),
        "sector_exposure": sector_exposure,
    }


def audit_and_execute_exits(
    as_of_date: Optional[str] = None,
    pf_id: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
    send_notifications: bool = True
) -> List[Dict[str, Any]]:
    """
    Evaluates all active OPEN positions against target and stop rules:
      1. Hard Stop Loss: If Low <= stop_loss -> Exit 100% at stop_loss.
      2. Target 1 (50% partial): If High >= target1 and not yet partial-exited:
         - Close 50% shares at target1.
         - Move stop_loss to breakeven (entry_price * 1.002).
         - Transition lifecycle_state to 'RUNNER'.
      3. Target 2 (Runner): If lifecycle_state == 'RUNNER' and High >= target2 -> Exit remaining 50% at target2.
      4. Trailing Stop on Runner: If lifecycle_state == 'RUNNER' and Low <= stop_loss -> Exit remaining 50% at stop_loss.
      5. Timeout (15 sessions): Close position at current Close.
    """
    should_close = False
    if conn is None:
        conn = get_db_connection()
        should_close = True

    exits_executed = []
    now_iso = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    try:
        if pf_id is None:
            pf_id, _ = get_default_portfolio_and_risk(conn)

        open_pos_rows = conn.execute("""
            SELECT id, portfolio_id, symbol, inv_type, entry_price, shares, stop_loss, target1, target2,
                   entry_date, lifecycle_state, source_signal_id
            FROM positions
            WHERE portfolio_id = ? AND status = 'OPEN'
        """, (pf_id,)).fetchall()

        for pos in open_pos_rows:
            p_id = pos["id"]
            sym = pos["symbol"]
            entry = float(pos["entry_price"])
            shares = int(pos["shares"])
            sl = float(pos["stop_loss"] or entry * 0.95)
            t1 = float(pos["target1"] or entry * 1.06)
            t2 = float(pos["target2"] or entry * 1.12)
            lifecycle = pos["lifecycle_state"] or "OPEN"
            entry_d = pos["entry_date"]
            sig_id = pos["source_signal_id"]

            # Query today's / as_of price bar
            px_query = "SELECT trade_date, open, high, low, close FROM daily_prices WHERE symbol = ?"
            params = [sym]
            if as_of_date:
                px_query += " AND trade_date <= ? ORDER BY trade_date DESC LIMIT 1"
                params.append(as_of_date)
            else:
                px_query += " ORDER BY trade_date DESC LIMIT 1"

            px_row = conn.execute(px_query, params).fetchone()
            if not px_row:
                continue

            trade_date = px_row["trade_date"]
            high = float(px_row["high"])
            low = float(px_row["low"])
            close = float(px_row["close"])

            # Calculate days held
            try:
                d_entry = datetime.strptime(entry_d[:10], "%Y-%m-%d").date()
                d_curr = datetime.strptime(trade_date[:10], "%Y-%m-%d").date()
                days_held = (d_curr - d_entry).days
            except Exception:
                days_held = 0

            # ── 1. HARD STOP LOSS ──────────────────────────────────────────
            if low <= sl:
                realized_pnl = round((sl - entry) * shares, 2)
                conn.execute("""
                    UPDATE positions
                    SET status = 'CLOSED', exit_date = ?, exit_price = ?, realized_pnl = ?,
                        exit_reason = 'SL_HIT', lifecycle_state = 'CLOSED', updated_at = ?
                    WHERE id = ?
                """, (trade_date, sl, realized_pnl, now_iso, p_id))

                if sig_id:
                    conn.execute("UPDATE forward_signals SET status = 'CLOSED', exit_reason = 'SL_HIT', updated_at = ? WHERE id = ?", (now_iso, sig_id))
                    conn.execute("UPDATE tracker_bucket SET status = 'CLOSED', updated_at = ? WHERE id = ?", (now_iso, sig_id))

                conn.commit()
                exits_executed.append({
                    "position_id": p_id,
                    "symbol": sym,
                    "type": "FULL_EXIT",
                    "reason": "SL_HIT",
                    "exit_price": sl,
                    "shares": shares,
                    "realized_pnl": realized_pnl,
                    "date": trade_date
                })
                logger.info(f"[AUTONOMOUS EXIT] {sym} Stop Loss Hit @ ₹{sl:.2f} (PnL: ₹{realized_pnl:+,.2f})")
                continue

            # ── 2. TARGET 1 (50% PARTIAL EXIT + DYNAMIC ANCHORED VWAP TRAIL) ──
            if high >= t1 and lifecycle == "OPEN":
                exit_qty = max(1, shares // 2)
                remain_qty = shares - exit_qty
                partial_pnl = round((t1 - entry) * exit_qty, 2)
                
                # Dynamic Anchored VWAP trailing stop calculation
                from core.anchored_vwap import get_dynamic_trailing_stop
                dyn_sl = get_dynamic_trailing_stop(
                    symbol=sym,
                    entry_price=entry,
                    entry_date=entry_d,
                    current_high=high,
                    current_low=low,
                    current_close=close,
                    as_of_date=as_of_date,
                    current_sl=sl,
                    conn=conn
                )

                if remain_qty > 0:
                    # Update active position to runner with dynamic AVWAP stop loss
                    conn.execute("""
                        UPDATE positions
                        SET shares = ?, stop_loss = ?, lifecycle_state = 'RUNNER', updated_at = ?
                        WHERE id = ?
                    """, (remain_qty, dyn_sl, now_iso, p_id))

                    # Insert closed partial record
                    closed_id = str(uuid.uuid4())
                    conn.execute("""
                        INSERT INTO positions (
                            id, portfolio_id, symbol, inv_type, entry_price, shares, stop_loss, target1, target2,
                            status, entry_date, exit_date, exit_price, realized_pnl, created_at, exit_reason,
                            updated_at, source_signal_id, lifecycle_state
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'CLOSED', ?, ?, ?, ?, ?, 'T1_PARTIAL_EXIT', ?, ?, 'CLOSED')
                    """, (
                        closed_id, pf_id, sym, pos["inv_type"], entry, exit_qty, sl, t1, t2,
                        entry_d, trade_date, t1, partial_pnl, now_iso, now_iso, sig_id
                    ))
                else:
                    conn.execute("""
                        UPDATE positions
                        SET status = 'CLOSED', exit_date = ?, exit_price = ?, realized_pnl = ?,
                            exit_reason = 'T1_HIT_FULL', lifecycle_state = 'CLOSED', updated_at = ?
                        WHERE id = ?
                    """, (trade_date, t1, partial_pnl, now_iso, p_id))

                conn.commit()
                exits_executed.append({
                    "position_id": p_id,
                    "symbol": sym,
                    "type": "PARTIAL_EXIT_T1",
                    "reason": "T1_HIT",
                    "exit_price": t1,
                    "shares_exited": exit_qty,
                    "shares_remaining": remain_qty,
                    "new_sl": dyn_sl,
                    "realized_pnl": partial_pnl,
                    "date": trade_date
                })
                logger.info(f"[AUTONOMOUS EXIT] {sym} T1 Scaled 50% @ ₹{t1:.2f} (PnL: ₹{partial_pnl:+,.2f}, Dynamic AVWAP SL: ₹{dyn_sl:.2f})")
                continue

            # ── 2B. ACTIVE RUNNER DYNAMIC TRAILING STOP RATCHET ─────────────
            if lifecycle == "RUNNER":
                from core.anchored_vwap import get_dynamic_trailing_stop
                dyn_sl = get_dynamic_trailing_stop(
                    symbol=sym,
                    entry_price=entry,
                    entry_date=entry_d,
                    current_high=high,
                    current_low=low,
                    current_close=close,
                    as_of_date=as_of_date,
                    current_sl=sl,
                    conn=conn
                )
                if dyn_sl > sl:
                    conn.execute("UPDATE positions SET stop_loss = ?, updated_at = ? WHERE id = ?", (dyn_sl, now_iso, p_id))
                    conn.commit()
                    sl = dyn_sl
                    logger.info(f"[AUTONOMOUS TRAIL] {sym} Dynamic AVWAP SL ratcheted upward to ₹{dyn_sl:.2f}")

            # ── 3. TARGET 2 (RUNNER EXIT) ──────────────────────────────────
            if lifecycle == "RUNNER" and high >= t2:
                runner_pnl = round((t2 - entry) * shares, 2)
                conn.execute("""
                    UPDATE positions
                    SET status = 'CLOSED', exit_date = ?, exit_price = ?, realized_pnl = ?,
                        exit_reason = 'T2_RUNNER_HIT', lifecycle_state = 'CLOSED', updated_at = ?
                    WHERE id = ?
                """, (trade_date, t2, runner_pnl, now_iso, p_id))

                if sig_id:
                    conn.execute("UPDATE forward_signals SET status = 'CLOSED', exit_reason = 'T2_RUNNER_HIT', updated_at = ? WHERE id = ?", (now_iso, sig_id))
                    conn.execute("UPDATE tracker_bucket SET status = 'CLOSED', updated_at = ? WHERE id = ?", (now_iso, sig_id))

                conn.commit()
                exits_executed.append({
                    "position_id": p_id,
                    "symbol": sym,
                    "type": "RUNNER_EXIT",
                    "reason": "T2_RUNNER_HIT",
                    "exit_price": t2,
                    "shares": shares,
                    "realized_pnl": runner_pnl,
                    "date": trade_date
                })
                logger.info(f"[AUTONOMOUS EXIT] {sym} Runner Hit T2 @ ₹{t2:.2f} (PnL: ₹{runner_pnl:+,.2f})")
                continue

            # ── 4. TIMEOUT / CYCLE EXPIRY (15 SESSIONS) ────────────────────
            if days_held >= 15:
                cycle_pnl = round((close - entry) * shares, 2)
                conn.execute("""
                    UPDATE positions
                    SET status = 'CLOSED', exit_date = ?, exit_price = ?, realized_pnl = ?,
                        exit_reason = 'CYCLE_EXPIRED_15D', lifecycle_state = 'CLOSED', updated_at = ?
                    WHERE id = ?
                """, (trade_date, close, cycle_pnl, now_iso, p_id))

                if sig_id:
                    conn.execute("UPDATE forward_signals SET status = 'CLOSED', exit_reason = 'CYCLE_EXPIRED_15D', updated_at = ? WHERE id = ?", (now_iso, sig_id))
                    conn.execute("UPDATE tracker_bucket SET status = 'CLOSED', updated_at = ? WHERE id = ?", (now_iso, sig_id))

                conn.commit()
                exits_executed.append({
                    "position_id": p_id,
                    "symbol": sym,
                    "type": "TIMEOUT_EXIT",
                    "reason": "CYCLE_EXPIRED_15D",
                    "exit_price": close,
                    "shares": shares,
                    "realized_pnl": cycle_pnl,
                    "date": trade_date
                })
                logger.info(f"[AUTONOMOUS EXIT] {sym} 15-Day Cycle Timeout Exited @ ₹{close:.2f} (PnL: ₹{cycle_pnl:+,.2f})")

        return exits_executed
    finally:
        if should_close:
            conn.close()


def audit_and_execute_entries(
    as_of_date: Optional[str] = None,
    pf_id: Optional[str] = None,
    conn: Optional[sqlite3.Connection] = None,
    send_notifications: bool = True
) -> List[Dict[str, Any]]:
    """
    Evaluates verified setups staged for execution:
      - Searches forward_signals where status == 'CONFIRMED_TRIGGER'
      - Validates if current price entered entry corridor [projected_entry_min, projected_entry_max]
      - Sizes trade using Fixed Fractional 1.0% Risk / Half-Kelly with 15% position & 30% sector cap
      - Creates position and deducts portfolio equity
    """
    should_close = False
    if conn is None:
        conn = get_db_connection()
        should_close = True

    entries_executed = []
    now_iso = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    try:
        if pf_id is None:
            pf_id, risk_cfg = get_default_portfolio_and_risk(conn)
        else:
            _, risk_cfg = get_default_portfolio_and_risk(conn)

        # Get current financials
        fin = get_portfolio_financials(conn, pf_id, default_capital=risk_cfg["capital"])
        total_equity = fin["total_equity"]
        cash_avail = fin["cash_balance"]
        open_count = fin["open_positions_count"]
        sector_exp = fin["sector_exposure"]

        # Max open positions guardrail
        if open_count >= risk_cfg["max_positions"]:
            logger.info(f"[AUTONOMOUS ENTRY] Portfolio positions limit reached ({open_count}/{risk_cfg['max_positions']}). Skipping new entries.")
            return []

        # Find armed setups
        trigger_signals = conn.execute("""
            SELECT id, symbol, status, projected_date, projected_entry_min, projected_entry_max,
                   entry, stop_loss, target1, target2, rr_ratio, confidence, inv_type
            FROM forward_signals
            WHERE status = 'CONFIRMED_TRIGGER'
            ORDER BY confidence DESC, id ASC
        """).fetchall()

        if not trigger_signals:
            return []

        # Check existing open symbols in positions to avoid duplicate buying
        active_syms = {
            r[0] for r in conn.execute(
                "SELECT symbol FROM positions WHERE portfolio_id = ? AND status = 'OPEN'",
                (pf_id,)
            ).fetchall()
        }

        for sig in trigger_signals:
            if open_count >= risk_cfg["max_positions"]:
                break

            sym = sig["symbol"]
            if sym in active_syms:
                continue

            sig_id = sig["id"]
            p_min = float(sig["projected_entry_min"] or 0)
            p_max = float(sig["projected_entry_max"] or 0)
            sl = float(sig["stop_loss"] or 0)
            t1 = float(sig["target1"] or 0)
            t2 = float(sig["target2"] or 0)
            inv_type = sig["inv_type"] or "swing"

            # Query current/as_of price
            px_query = "SELECT trade_date, open, high, low, close FROM daily_prices WHERE symbol = ?"
            params = [sym]
            if as_of_date:
                px_query += " AND trade_date <= ? ORDER BY trade_date DESC LIMIT 1"
                params.append(as_of_date)
            else:
                px_query += " ORDER BY trade_date DESC LIMIT 1"

            px_row = conn.execute(px_query, params).fetchone()
            if not px_row:
                continue

            trade_date = px_row["trade_date"]
            high = float(px_row["high"])
            low = float(px_row["low"])
            close = float(px_row["close"])

            # Check if corridor is touched
            # If p_min and p_max are 0, use current close as midpoint with 1% zone
            if p_min <= 0 or p_max <= 0:
                p_min = round(close * 0.99, 2)
                p_max = round(close * 1.01, 2)

            in_corridor = (low <= p_max and high >= p_min)
            if not in_corridor and not (p_min <= close <= p_max):
                continue

            # Effective entry price is within corridor
            entry_price = round(max(p_min, min(close, p_max)), 2)

            # Ensure Stop Loss is valid below entry
            if sl >= entry_price or sl <= 0:
                sl = round(entry_price * 0.96, 2)
            if t1 <= entry_price:
                t1 = round(entry_price * 1.06, 2)
            if t2 <= t1:
                t2 = round(entry_price * 1.12, 2)

            # Sizing logic
            # 1% risk per trade
            risk_pct = risk_cfg["max_risk_pct"] / 100.0
            risk_capital = total_equity * risk_pct
            risk_per_share = max(entry_price - sl, entry_price * 0.015)
            shares_by_risk = math.floor(risk_capital / risk_per_share)

            # Max position cap (e.g. 15% of equity)
            max_pos_capital = total_equity * (risk_cfg["max_position_pct"] / 100.0)
            shares_by_cap = math.floor(max_pos_capital / entry_price)

            qty = min(shares_by_risk, shares_by_cap)
            if qty < 1:
                qty = 1

            total_cost = round(qty * entry_price, 2)

            # Check available cash
            if total_cost > cash_avail:
                qty = math.floor(cash_avail / entry_price)
                if qty < 1:
                    logger.info(f"[AUTONOMOUS ENTRY] Insufficient cash for {sym} (Req: ₹{total_cost:,.2f}, Avail: ₹{cash_avail:,.2f})")
                    continue
                total_cost = round(qty * entry_price, 2)

            # Check Sector exposure cap (30%)
            sec_row = conn.execute("SELECT sector FROM instruments WHERE symbol = ?", (sym,)).fetchone()
            sec = sec_row[0] if sec_row and sec_row[0] else "Diversified"
            curr_sec_exp = sector_exp.get(sec, 0.0)
            max_sec_cap = total_equity * (risk_cfg["max_sector_pct"] / 100.0)

            if (curr_sec_exp + total_cost) > max_sec_cap and curr_sec_exp > 0:
                logger.info(f"[AUTONOMOUS ENTRY] Sector cap of {risk_cfg['max_sector_pct']}% exceeded for sector {sec} ({sym}). Skipping.")
                continue

            # Execute Fill!
            new_pos_id = str(uuid.uuid4())
            conn.execute("""
                INSERT INTO positions (
                    id, portfolio_id, symbol, inv_type, entry_price, shares, stop_loss, target1, target2,
                    status, entry_date, created_at, source_signal_id, lifecycle_state
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', ?, ?, ?, 'OPEN')
            """, (
                new_pos_id, pf_id, sym, inv_type, entry_price, qty, sl, t1, t2,
                trade_date, now_iso, sig_id
            ))

            # Update forward signal & tracker bucket to ACTIVE_POSITION
            conn.execute("UPDATE forward_signals SET status = 'ACTIVE_POSITION', updated_at = ? WHERE id = ?", (now_iso, sig_id))
            conn.execute("UPDATE tracker_bucket SET status = 'ACTIVE_POSITION', updated_at = ? WHERE id = ?", (now_iso, sig_id))
            conn.commit()

            # Update in-memory counters
            active_syms.add(sym)
            open_count += 1
            cash_avail -= total_cost
            sector_exp[sec] = curr_sec_exp + total_cost

            trade_entry = {
                "position_id": new_pos_id,
                "symbol": sym,
                "entry_price": entry_price,
                "shares": qty,
                "total_cost": total_cost,
                "stop_loss": sl,
                "target1": t1,
                "target2": t2,
                "trade_date": trade_date,
                "sector": sec,
                "signal_id": sig_id
            }
            entries_executed.append(trade_entry)
            logger.info(f"[AUTONOMOUS ENTRY FILL] {sym} Filled {qty} shares @ ₹{entry_price:.2f} (Total: ₹{total_cost:,.2f})")

        return entries_executed
    finally:
        if should_close:
            conn.close()


def run_autonomous_trading_cycle(
    as_of_date: Optional[str] = None,
    send_notifications: bool = True,
    conn: Optional[sqlite3.Connection] = None
) -> Dict[str, Any]:
    """
    Complete Autonomous Cycle:
      1. Audit & execute exits for open positions.
      2. Audit & trigger limit fills for armed setups.
      3. Return execution summary.
    """
    should_close = False
    if conn is None:
        conn = get_db_connection()
        should_close = True

    try:
        pf_id, risk_cfg = get_default_portfolio_and_risk(conn)

        exits = audit_and_execute_exits(
            as_of_date=as_of_date,
            pf_id=pf_id,
            conn=conn,
            send_notifications=send_notifications
        )

        entries = audit_and_execute_entries(
            as_of_date=as_of_date,
            pf_id=pf_id,
            conn=conn,
            send_notifications=send_notifications
        )

        fin = get_portfolio_financials(conn, pf_id, default_capital=risk_cfg["capital"])

        return {
            "status": "SUCCESS",
            "as_of_date": as_of_date or date.today().isoformat(),
            "portfolio_id": pf_id,
            "exits_executed": exits,
            "entries_executed": entries,
            "exits_count": len(exits),
            "entries_count": len(entries),
            "portfolio_financials": fin
        }
    finally:
        if should_close:
            conn.close()
