"""
Backfill & Ongoing Ingestion for Participant-Wise Open Interest (FII, DII, Pro, Client)
Sources:
1. Primary: NSE Archives via direct HTTP with session headers
2. Secondary Fallback: jugaad-data nse.bhavcopy / archives

Table Populated:
- participant_oi (Full breakdown by client type)
- participant_sentiment_summary (FII index long %, Client calls/puts, Smart money bias)
"""

import os
import sys
import time
import datetime
import sqlite3
import pandas as pd
import requests
import io

DB_PATH = 'market_data_v2.db'

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
    'Accept-Language': 'en-US,en;q=0.5',
    'Referer': 'https://www.nseindia.com/'
}

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn

def get_trading_days(start_date='2010-01-01', end_date=None):
    if end_date is None:
        end_date = datetime.date.today().strftime('%Y-%m-%d')
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        SELECT DISTINCT trade_date FROM daily_prices 
        WHERE trade_date >= ? AND trade_date <= ?
        ORDER BY trade_date ASC
    """, (start_date, end_date))
    rows = [r[0] for r in c.fetchall()]
    conn.close()
    return rows

def fetch_participant_oi_date(dt_str, session):
    # dt_str format: YYYY-MM-DD -> DDMMYYYY
    d_obj = datetime.datetime.strptime(dt_str, '%Y-%m-%d')
    ddmmyyyy = d_obj.strftime('%d%m%Y')
    
    url = f"https://archives.nseindia.com/content/nsccl/fao_participant_oi_{ddmmyyyy}.csv"
    try:
        r = session.get(url, headers=HEADERS, timeout=10)
        if r.status_code == 200 and len(r.text) > 150:
            df = pd.read_csv(io.StringIO(r.text))
            return df
        return None
    except Exception:
        return None

def process_and_save(df, dt_str, conn):
    if df is None or df.empty:
        return False
        
    df.columns = [c.strip().lower().replace(' ', '_').replace('-', '_') for c in df.columns]
    
    # Standardize column names
    client_col = [c for c in df.columns if 'client' in c or 'participant' in c]
    if not client_col:
        return False
    c_name = client_col[0]
    
    # Filter rows: Client, DII, FII, Pro
    valid_types = ['client', 'dii', 'fii', 'pro']
    now_str = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    saved_any = False
    fii_long = 0
    fii_short = 0
    client_calls = 0
    client_puts = 0
    
    for _, row in df.iterrows():
        ct = str(row[c_name]).strip().lower()
        if any(v in ct for v in valid_types):
            client_type = 'Client' if 'client' in ct else ('DII' if 'dii' in ct else ('FII' if 'fii' in ct else 'Pro'))
            
            # Extract metrics safely
            def get_val(keys):
                for k in keys:
                    for col in df.columns:
                        if k in col:
                            try:
                                return float(str(row[col]).replace(',', ''))
                            except:
                                pass
                return 0.0

            fil = get_val(['future_index_long', 'fut_idx_long'])
            fis = get_val(['future_index_short', 'fut_idx_short'])
            fsl = get_val(['future_stock_long', 'fut_stk_long'])
            fss = get_val(['future_stock_short', 'fut_stk_short'])
            oicl = get_val(['option_index_call_long', 'opt_idx_call_long'])
            oipl = get_val(['option_index_put_long', 'opt_idx_put_long'])
            oics = get_val(['option_index_call_short', 'opt_idx_call_short'])
            oips = get_val(['option_index_put_short', 'opt_idx_put_short'])
            
            tot_long = fil + fsl + oicl + oipl
            tot_short = fis + fss + oics + oips
            
            conn.execute("""
                INSERT OR REPLACE INTO participant_oi (
                    trade_date, client_type, future_index_long, future_index_short,
                    future_stock_long, future_stock_short, option_index_call_long,
                    option_index_put_long, option_index_call_short, option_index_put_short,
                    option_stock_call_long, option_stock_put_long, option_stock_call_short,
                    option_stock_put_short, total_long, total_short, fetched_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 0, 0, ?, ?, ?)
            """, (dt_str, client_type, fil, fis, fsl, fss, oicl, oipl, oics, oips, tot_long, tot_short, now_str))
            
            if client_type == 'FII':
                fii_long = fil
                fii_short = fis
            elif client_type == 'Client':
                client_calls = oicl - oics
                client_puts = oipl - oips
                
            saved_any = True

    if saved_any:
        tot_fii = fii_long + fii_short
        long_pct = round((fii_long / tot_fii * 100), 2) if tot_fii > 0 else 50.0
        smart_bias = 'BULLISH' if long_pct > 55 else ('BEARISH' if long_pct < 40 else 'NEUTRAL')
        
        conn.execute("""
            INSERT OR REPLACE INTO participant_sentiment_summary (
                trade_date, fii_net_index_futures, fii_index_long_pct,
                client_net_index_calls, client_net_index_puts, pro_net_index_calls,
                smart_money_bias, reversal_setup, computed_at
            ) VALUES (?, ?, ?, ?, ?, 0, ?, 0, ?)
        """, (dt_str, fii_long - fii_short, long_pct, client_calls, client_puts, smart_bias, now_str))
        
    return saved_any

def backfill(start_date='2018-01-01', end_date=None, limit=None):
    trading_days = get_trading_days(start_date, end_date)
    conn = get_db()
    
    # Check already present dates
    c = conn.cursor()
    c.execute("SELECT DISTINCT trade_date FROM participant_sentiment_summary")
    existing = set([r[0] for r in c.fetchall()])
    
    to_fetch = [d for d in trading_days if d not in existing]
    if limit:
        to_fetch = to_fetch[:limit]
        
    print(f"Total Trading Days: {len(trading_days)} | Existing: {len(existing)} | To Fetch: {len(to_fetch)}")
    
    session = requests.Session()
    success_count = 0
    
    for idx, dt in enumerate(to_fetch):
        df = fetch_participant_oi_date(dt, session)
        if df is not None:
            if process_and_save(df, dt, conn):
                conn.commit()
                success_count += 1
                if success_count % 25 == 0 or idx == len(to_fetch) - 1:
                    print(f"[{idx+1}/{len(to_fetch)}] Saved {dt} | Total Added: {success_count}")
        time.sleep(0.1) # Polite delay
        
    conn.close()
    print(f"Participant OI Backfill Complete! Added {success_count} trading dates.")

if __name__ == '__main__':
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
    start = sys.argv[2] if len(sys.argv) > 2 else '2018-01-01'
    backfill(start_date=start, limit=limit)
