"""
tests/run_comparative_backtest.py
=================================
Runs the 2-Year Time-Machine Comparative Backtest:
  - Model A (Baseline): Gann Sq9 + 4 Checkpoints without High-Alpha Intraday Filters.
  - Model B (High-Alpha): Gann Sq9 + 4 Checkpoints + 5 High-Alpha Microstructure Filters
    (Anchored VWAP, Intraday Volume Profile Value Area, CVD Divergence, 15m Alignment, ORB RVOL).
"""

import sys
import os
import json
import sqlite3
import pandas as pd
from datetime import date, datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from core.time_machine_simulator import simulate_time_machine_portfolio

def main():
    start_date = "2024-11-01"
    end_date = "2026-11-12"

    print("=" * 70)
    print("  TIME MACHINE 2-YEAR COMPARATIVE PORTFOLIO BACKTEST")
    print(f"  Horizon: {start_date} to {end_date} (2 Full Years)")
    print("=" * 70)

    print("\n[1/2] Running Model A (Baseline Model)...")
    res_a = simulate_time_machine_portfolio(start_date=start_date, end_date=end_date, use_high_alpha_gates=False)

    print("\n[2/2] Running Model B (Enhanced High-Alpha Microstructure Model)...")
    res_b = simulate_time_machine_portfolio(start_date=start_date, end_date=end_date, use_high_alpha_gates=True)

    trades_a = res_a.get("total_trades", 0)
    wins_a = res_a.get("wins", 0)
    losses_a = res_a.get("losses", 0)
    wr_a = res_a.get("win_rate", 0.0)
    pf_a = res_a.get("profit_factor", 0.0)
    pnl_a = res_a.get("total_return_pct", 0.0)
    dd_a = res_a.get("max_drawdown_pct", 0.0)
    cagr_a = res_a.get("cagr", 0.0)

    trades_b = res_b.get("total_trades", 0)
    wins_b = res_b.get("wins", 0)
    losses_b = res_b.get("losses", 0)
    wr_b = res_b.get("win_rate", 0.0)
    pf_b = res_b.get("profit_factor", 0.0)
    pnl_b = res_b.get("total_return_pct", 0.0)
    dd_b = res_b.get("max_drawdown_pct", 0.0)
    cagr_b = res_b.get("cagr", 0.0)

    wrong_signals_eliminated = losses_a - losses_b

    print("\n" + "=" * 70)
    print("                    BACKTEST COMPARISON AUDIT REPORT")
    print("=" * 70)
    print(f"{'Metric':<30} | {'Model A (Baseline)':<18} | {'Model B (High-Alpha)':<18}")
    print("-" * 72)
    print(f"{'Total Trades':<30} | {trades_a:<18} | {trades_b:<18}")
    print(f"{'Winning Trades':<30} | {wins_a:<18} | {wins_b:<18}")
    print(f"{'Losing Trades (Wrong Signals)':<30} | {losses_a:<18} | {losses_b:<18}")
    print(f"{'Wrong Signals Eliminated':<30} | {'-':<18} | {wrong_signals_eliminated:<18}")
    print(f"{'Win Rate':<30} | {wr_a:.2f}%{'':<12} | {wr_b:.2f}%{'':<12}")
    print(f"{'Profit Factor':<30} | {pf_a:<18.2f} | {pf_b:<18.2f}")
    print(f"{'Max Drawdown':<30} | {dd_a:.2f}%{'':<12} | {dd_b:.2f}%{'':<12}")
    print(f"{'2-Year Total Return':<30} | {pnl_a:.2f}%{'':<12} | {pnl_b:.2f}%{'':<12}")
    print(f"{'CAGR':<30} | {cagr_a:.2f}%{'':<12} | {cagr_b:.2f}%{'':<12}")
    print("=" * 70)

if __name__ == "__main__":
    main()
