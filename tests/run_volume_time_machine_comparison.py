"""
tests/run_volume_time_machine_comparison.py — Institutional Time Machine Backtest
================================================================================
Compares the Predictive Accuracy of:
  Model A: Legacy Heuristic (Unweighted Vol Ratio >= 1.4x)
  Model B: Upgraded Microstructure Profiler (Turnover ADV + Amihud Absorption + Conviction Weighting)
Evaluates 5-day Forward Return, Directional Win Rate, and Average Alpha Edge across 3,000 historical market events.
"""

import sqlite3
import pandas as pd
import numpy as np

def run_time_machine_test():
    conn = sqlite3.connect('market_data_v2.db')
    
    # 1. Fetch 3,000 test cases with full price windows
    query = """
        SELECT 
            p.symbol,
            p.trade_date,
            p.open,
            p.high,
            p.low,
            p.close,
            p.volume,
            p_next.close as exit_price_5d
        FROM daily_prices p
        JOIN daily_prices p_next ON p.symbol = p_next.symbol
            AND p_next.trade_date = (
                SELECT trade_date FROM daily_prices 
                WHERE symbol = p.symbol AND trade_date > p.trade_date 
                ORDER BY trade_date ASC LIMIT 1 OFFSET 4
            )
        WHERE p.trade_date BETWEEN '2024-01-01' AND '2026-06-01'
          AND p.volume > 0 AND p.close > 0
        ORDER BY RANDOM()
        LIMIT 3000
    """
    df = pd.read_sql_query(query, conn)
    print(f"Loaded {len(df)} historical events for Time Machine comparison.")

    # 2. Compute 20-day trailing statistics for each event
    legacy_signals = []
    upgraded_signals = []
    upgraded_convictions = []
    returns_5d = []

    for idx, row in df.iterrows():
        sym = row['symbol']
        dt = row['trade_date']
        c = float(row['close'])
        o = float(row['open'])
        h = float(row['high'])
        l = float(row['low'])
        vol = float(row['volume'])
        exit_p = float(row['exit_price_5d'])
        fwd_ret = (exit_p - c) / c
        returns_5d.append(fwd_ret)

        # Get 20-day window
        hist_rows = conn.execute("""
            SELECT volume, close FROM daily_prices 
            WHERE symbol=? AND trade_date < ? 
            ORDER BY trade_date DESC LIMIT 20
        """, (sym, dt)).fetchall()

        if len(hist_rows) < 15:
            legacy_signals.append("NEUTRAL")
            upgraded_signals.append("NEUTRAL")
            upgraded_convictions.append(0.0)
            continue

        hist_vols = [float(r[0] or 0) for r in hist_rows if float(r[0] or 0) > 0]
        hist_closes = [float(r[1] or 0) for r in hist_rows if float(r[1] or 0) > 0]
        avg_vol = np.mean(hist_vols) if hist_vols else 1.0
        vol_ratio = vol / avg_vol

        rng = h - l
        bull = c >= o
        body = abs(c - o)
        body_pct = body / rng if rng > 0 else 0
        wick_dn = (min(o, c) - l) / rng if rng > 0 else 0
        wick_up = (h - max(o, c)) / rng if rng > 0 else 0

        # --- MODEL A: LEGACY HEURISTIC ---
        leg_sig = "NEUTRAL"
        if vol_ratio >= 1.8:
            leg_sig = "ACCUMULATION" if bull else "DISTRIBUTION"
        elif vol_ratio >= 1.4:
            if bull and (body_pct > 0.65 or (wick_dn > 0.55 and body_pct < 0.35)):
                leg_sig = "ACCUMULATION"
            elif not bull and (body_pct > 0.65 or (wick_up > 0.55 and body_pct < 0.35)):
                leg_sig = "DISTRIBUTION"
        legacy_signals.append(leg_sig)

        # --- MODEL B: UPGRADED MICROSTRUCTURE PROFILER ---
        upg_sig = "NEUTRAL"
        conviction = 0.0
        turnover_cr = (vol * c) / 10000000.0
        hist_turnovers = [(v * p) / 10000000.0 for v, p in zip(hist_vols, hist_closes)]
        adv_cr = np.mean(hist_turnovers) if hist_turnovers else 1.0

        ret_pct = abs(c - o) / o * 100.0 if o > 0 else 0
        amihud = ret_pct / max(0.1, turnover_cr)

        # Institutional liquidity gate
        if (turnover_cr >= 1.0 or adv_cr >= 1.0) and vol_ratio >= 1.5:
            # Iceberg Absorption
            if vol_ratio >= 2.0 and amihud < 0.25 and c >= (l + 0.4 * rng):
                upg_sig = "ACCUMULATION"
                conviction = 0.85
            # Liquidity Sweep Reversal
            elif vol_ratio >= 1.8 and wick_dn > 0.50 and body_pct < 0.35:
                upg_sig = "ACCUMULATION"
                conviction = 0.80
            # Institutional Expansion
            elif vol_ratio >= 1.8 and bull and c >= (h - 0.2 * rng) and turnover_cr >= 5.0:
                upg_sig = "ACCUMULATION"
                conviction = 0.82
            # Institutional Liquidation
            elif vol_ratio >= 1.8 and not bull and c <= (l + 0.25 * rng):
                upg_sig = "DISTRIBUTION"
                conviction = 0.80
            # Buying Climax
            elif vol_ratio >= 2.0 and wick_up > 0.50 and body_pct < 0.35:
                upg_sig = "DISTRIBUTION"
                conviction = 0.84
            # High turnover dump
            elif vol_ratio >= 2.5 and not bull:
                upg_sig = "DISTRIBUTION"
                conviction = 0.85
            elif bull and vol_ratio >= 1.5:
                upg_sig = "ACCUMULATION"
                conviction = 0.65
            elif not bull and vol_ratio >= 1.5:
                upg_sig = "DISTRIBUTION"
                conviction = 0.65

        upgraded_signals.append(upg_sig)
        upgraded_convictions.append(conviction)

    conn.close()

    df['return_5d'] = returns_5d
    df['legacy_signal'] = legacy_signals
    df['upgraded_signal'] = upgraded_signals
    df['conviction'] = upgraded_convictions

    # Metrics evaluation
    def evaluate_model(name, signal_col, conv_thresh=0.0):
        sub = df[(df[signal_col].isin(["ACCUMULATION", "DISTRIBUTION"])) & (df['conviction'] >= conv_thresh)]
        if len(sub) == 0:
            return
        acc = sub[sub[signal_col] == "ACCUMULATION"]
        dist = sub[sub[signal_col] == "DISTRIBUTION"]

        acc_win = (acc['return_5d'] > 0).mean() * 100 if len(acc) else 0
        dist_win = (dist['return_5d'] < 0).mean() * 100 if len(dist) else 0
        overall_win = ((acc['return_5d'] > 0).sum() + (dist['return_5d'] < 0).sum()) / len(sub) * 100
        
        long_ret = acc['return_5d'].mean() * 100 if len(acc) else 0
        short_ret = -dist['return_5d'].mean() * 100 if len(dist) else 0
        avg_alpha = (long_ret + short_ret) / 2.0
        
        # Calculate Information Coefficient (IC)
        dir_vector = sub[signal_col].map({"ACCUMULATION": 1.0, "DISTRIBUTION": -1.0})
        ic = np.corrcoef(dir_vector, sub['return_5d'])[0, 1]

        print(f"\n========================================================")
        print(f" {name}")
        print(f"========================================================")
        print(f" Actionable Events Count   : {len(sub):,} signals")
        print(f" ACCUMULATION Win Rate     : {acc_win:.2f}% (N={len(acc)})")
        print(f" DISTRIBUTION Win Rate     : {dist_win:.2f}% (N={len(dist)})")
        print(f" Directional Win Rate      : {overall_win:.2f}%")
        print(f" Average 5-Day Alpha Edge  : {avg_alpha:+.2f}%")
        print(f" Information Coefficient   : {ic:+.4f}")

    evaluate_model("MODEL A: LEGACY HEURISTIC (Simple Vol Ratio >= 1.4)", 'legacy_signal')
    evaluate_model("MODEL B: UPGRADED MICROSTRUCTURE PROFILER (All Signals)", 'upgraded_signal')
    evaluate_model("MODEL B: HIGH-CONVICTION ONLY (Conviction >= 0.80)", 'upgraded_signal', conv_thresh=0.80)

if __name__ == '__main__':
    run_time_machine_test()
