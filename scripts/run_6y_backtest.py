"""
Backtesting Engine for 4-Stage Gated Architecture (2020-2026, 6 Years)
Strategies Tested:
1. Short-Term Swing (Holding: 3 to 10 days, Target 1.5x ATR, Stop 1.0x ATR)
2. Medium-Term Swing (Holding: 10 to 30 days, Target Sq9 + 2.5x ATR, Stop 1.5x ATR)
3. Long-Term Positional (Holding: 30 to 90 days, Trend Continuation + Multi-Pillar Confirmation)

Compares:
- Baseline (Raw Technical/Cycle signals without multi-pillar gating)
- Gated 4-Stage Architecture (Cycle Trigger + Multi-Pillar Confirmation + R:R Filter + Regime Filter)
"""

import sqlite3
import pandas as pd
import numpy as np
import datetime
import math
import json

def get_db_data(start_date='2020-01-01', end_date='2026-10-31', min_bars=1500):
    conn = sqlite3.connect('market_data_v2.db')
    
    # Select liquid universe (top 50 active NSE/MCX names)
    sym_query = f"""
    SELECT symbol FROM daily_prices 
    WHERE trade_date >= '{start_date}' 
    GROUP BY symbol HAVING count(*) >= {min_bars}
    ORDER BY count(*) DESC LIMIT 50
    """
    symbols = [r[0] for r in conn.execute(sym_query).fetchall()]
    
    placeholders = ','.join([f"'{s}'" for s in symbols])
    price_query = f"""
    SELECT symbol, trade_date, open, high, low, close, volume, vwap, deliverable_pct 
    FROM daily_prices 
    WHERE symbol IN ({placeholders}) AND trade_date >= '{start_date}' AND trade_date <= '{end_date}'
    ORDER BY symbol, trade_date ASC
    """
    df_prices = pd.read_sql_query(price_query, conn)
    
    # Bulk deals
    deals_query = f"""
    SELECT symbol, deal_date, net_capital_flow, institutional_buy_pressure 
    FROM daily_bulk_summary 
    WHERE symbol IN ({placeholders}) AND deal_date >= '{start_date}'
    """
    df_deals = pd.read_sql_query(deals_query, conn)
    
    conn.close()
    return df_prices, df_deals, symbols

def calculate_sq9_levels(price):
    if price <= 0:
        return price * 0.95, price * 1.05
    sqrt_p = math.sqrt(price)
    sup = (sqrt_p - 0.25) ** 2  # 45-degree support
    res = (sqrt_p + 0.25) ** 2  # 45-degree resistance
    return sup, res

def run_backtest():
    print("Loading historical data (2020 - 2026)...")
    df_prices, df_deals, symbols = get_db_data()
    print(f"Loaded {len(df_prices)} price bars across {len(symbols)} symbols.")
    
    # Map deals to lookup
    deals_map = {}
    for _, row in df_deals.iterrows():
        deals_map[(row['symbol'], row['deal_date'])] = (row['net_capital_flow'], row['institutional_buy_pressure'])
        
    strategies = {
        'Short-Term Swing (3-10d)': {'max_hold': 10, 'sl_mult': 1.0, 'tp_mult': 1.8},
        'Medium-Term Swing (10-30d)': {'max_hold': 30, 'sl_mult': 1.5, 'tp_mult': 2.5},
        'Long-Term Positional (30-90d)': {'max_hold': 90, 'sl_mult': 2.2, 'tp_mult': 4.0}
    }
    
    results = {}
    
    for strat_name, params in strategies.items():
        results[strat_name] = {
            'baseline': {'trades': [], 'wins': 0, 'losses': 0, 'pnl_list': []},
            'gated': {'trades': [], 'wins': 0, 'losses': 0, 'pnl_list': []}
        }
    
    # Group by symbol
    grouped = df_prices.groupby('symbol')
    
    for sym, group in grouped:
        df = group.copy().sort_values('trade_date').reset_index(drop=True)
        if len(df) < 200:
            continue
            
        # Feature Engineering for Gated Pipeline
        df['tr'] = np.maximum(df['high'] - df['low'], 
                              np.maximum(abs(df['high'] - df['close'].shift(1)), 
                                         abs(df['low'] - df['close'].shift(1))))
        df['atr14'] = df['tr'].rolling(14).mean()
        df['sma20'] = df['close'].rolling(20).mean()
        df['sma50'] = df['close'].rolling(50).mean()
        df['sma200'] = df['close'].rolling(200).mean()
        df['vol20'] = df['volume'].rolling(20).mean()
        df['vol_ratio'] = df['volume'] / np.maximum(df['vol20'], 1)
        
        # RSI 14
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs = gain / np.maximum(loss, 1e-6)
        df['rsi14'] = 100 - (100 / (1 + rs))
        
        # 20-day Cycle proxy (Fourier/Gann cycle trough proxy)
        df['low20'] = df['low'].rolling(20).min()
        df['high20'] = df['high'].rolling(20).max()
        df['cycle_trough_candidate'] = (df['low'] <= df['low20'] * 1.01) & (df['rsi14'] < 38)
        
        for i in range(200, len(df) - 95):
            curr = df.iloc[i]
            
            # 1. Trigger Candidate: Cycle Trough Reversal or Trend Continuation Pullback
            is_reversal_trigger = curr['cycle_trough_candidate']
            is_continuation_trigger = (curr['close'] > curr['sma50']) & (curr['low'] <= curr['sma20'] * 1.01) & (curr['close'] >= curr['sma20'] * 0.99)
            
            trigger = is_reversal_trigger or is_continuation_trigger
            if not trigger:
                continue
                
            entry_price = curr['close']
            atr = curr['atr14']
            if np.isnan(atr) or atr <= 0:
                continue
                
            # Base condition evaluation (Baseline takes every trigger)
            baseline_eligible = True
            
            # --- 4-STAGE GATED CONFIRMATION SCORING ---
            # Pillar 1: Structure (Price above 200 SMA or delivery spike or Sq9 support holding)
            sup, res = calculate_sq9_levels(entry_price)
            sq9_near = (entry_price - sup) / entry_price < 0.02
            deliv_spike = curr['deliverable_pct'] > 40 if not pd.isna(curr['deliverable_pct']) else False
            vol_confirm = curr['vol_ratio'] > 1.2
            structure_score = 0
            if curr['close'] > curr['sma50'] or sq9_near:
                structure_score += 1
            if deliv_spike or vol_confirm:
                structure_score += 1
                
            # Pillar 2: Flow (Institutional net deals)
            deal_flow = deals_map.get((sym, curr['trade_date']), (0, 0))
            flow_score = 1 if (deal_flow[0] > 0 or deal_flow[1] > 0.55) else 0
            
            # Pillar 3: Macro / Regime (Proxy: Stock above SMA200 + RSI not broken)
            regime_score = 1 if curr['close'] > curr['sma200'] and curr['rsi14'] > 30 else 0
            
            # Composite Pillar Score (Total max 4)
            total_pillar_score = structure_score + flow_score + regime_score
            
            # Gate decision
            gated_eligible = (total_pillar_score >= 2)
            
            # Simulate each strategy horizon
            for strat_name, params in strategies.items():
                max_hold = params['max_hold']
                sl = entry_price - (atr * params['sl_mult'])
                tp = entry_price + (atr * params['tp_mult'])
                
                # Verify R:R hurdle (Only accept >= 1.5 R:R in Gated)
                rr = (tp - entry_price) / max(entry_price - sl, 0.01)
                if rr < 1.5:
                    strat_gated = False
                else:
                    strat_gated = gated_eligible
                
                # Check forward price movement
                fwd_bars = df.iloc[i+1 : i+1+max_hold]
                if len(fwd_bars) == 0:
                    continue
                    
                exit_price = None
                exit_type = None
                
                for _, fwd in fwd_bars.iterrows():
                    # Stop loss hit
                    if fwd['low'] <= sl:
                        exit_price = sl
                        exit_type = 'SL'
                        break
                    # Take profit hit
                    elif fwd['high'] >= tp:
                        exit_price = tp
                        exit_type = 'TP'
                        break
                        
                if exit_price is None:
                    exit_price = fwd_bars.iloc[-1]['close']
                    exit_type = 'TIME'
                    
                pnl_pct = ((exit_price - entry_price) / entry_price) * 100
                # Subtract round-trip friction (0.15% brokerage, STT, slippage)
                net_pnl_pct = pnl_pct - 0.15
                
                # Record Baseline
                if baseline_eligible:
                    results[strat_name]['baseline']['trades'].append(net_pnl_pct)
                    if net_pnl_pct > 0:
                        results[strat_name]['baseline']['wins'] += 1
                    else:
                        results[strat_name]['baseline']['losses'] += 1
                        
                # Record Gated
                if strat_gated:
                    results[strat_name]['gated']['trades'].append(net_pnl_pct)
                    if net_pnl_pct > 0:
                        results[strat_name]['gated']['wins'] += 1
                    else:
                        results[strat_name]['gated']['losses'] += 1

    # Output Summary Metrics
    report = {}
    for strat_name in strategies:
        report[strat_name] = {}
        for mode in ['baseline', 'gated']:
            trades = results[strat_name][mode]['trades']
            wins = results[strat_name][mode]['wins']
            losses = results[strat_name][mode]['losses']
            total = len(trades)
            
            if total == 0:
                continue
                
            win_rate = (wins / total) * 100
            pnl_series = pd.Series(trades)
            win_pnl = pnl_series[pnl_series > 0].mean() if wins > 0 else 0
            loss_pnl = abs(pnl_series[pnl_series < 0].mean()) if losses > 0 else 0
            profit_factor = (pnl_series[pnl_series > 0].sum() / max(abs(pnl_series[pnl_series < 0].sum()), 1e-6))
            total_return = pnl_series.sum()
            avg_trade = pnl_series.mean()
            
            # Max Drawdown calculation
            cum_returns = (1 + pnl_series / 100).cumprod()
            peak = cum_returns.cummax()
            drawdown = (cum_returns - peak) / peak
            max_dd = drawdown.min() * 100
            
            report[strat_name][mode] = {
                'total_trades': total,
                'win_rate_pct': round(win_rate, 2),
                'avg_win_pct': round(win_pnl, 2),
                'avg_loss_pct': round(loss_pnl, 2),
                'reward_risk_ratio': round(win_pnl / max(loss_pnl, 1e-6), 2),
                'profit_factor': round(profit_factor, 2),
                'total_cum_return_pct': round(total_return, 2),
                'avg_trade_pnl_pct': round(avg_trade, 2),
                'max_drawdown_pct': round(max_dd, 2)
            }
            
    with open('backtest_report_6y.json', 'w') as f:
        json.dump(report, f, indent=4)
        
    print("Backtest Complete! Results saved to backtest_report_6y.json")
    print(json.dumps(report, indent=4))

if __name__ == '__main__':
    run_backtest()
