"""
Indian Financial News 2003-2020 Historical Ingestion & Sentiment Scorer
Pulls 50,000+ real historical Moneycontrol/Economic Times headlines & descriptions
Scores them with financial keywords / VADER heuristics
Maps to NSE symbol tickers where detected, else tagged to NIFTY50 / SECTOR
Bulk inserts into news_sentiment table in market_data_v2.db
"""

import sqlite3
import datetime
import hashlib
import pandas as pd
import requests
import io
import re

DB_PATH = 'market_data_v2.db'
CSV_URL = "https://raw.githubusercontent.com/hkapoor99/Financial_News_Extraction/master/IndianFinancialNews.csv"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn

def compute_hash(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

# Load known symbols from daily_prices
def get_known_symbols(conn):
    c = conn.cursor()
    c.execute("SELECT DISTINCT symbol FROM daily_prices")
    syms = set([r[0].upper() for r in c.fetchall()])
    return syms

def score_text(title, desc):
    full = (title + " " + desc).lower()
    
    # Financial keywords
    bull_words = ['surge', 'jump', 'profit', 'record', 'rally', 'upgrade', 'beat', 'growth', 'gain', 'expansion', 'dividend', 'buyback', 'high']
    bear_words = ['plunge', 'drop', 'slump', 'loss', 'probe', 'fraud', 'downgrade', 'fall', 'decline', 'scam', 'penalty', 'cbi', 'sebi', 'low']
    
    bull_hits = sum(1 for w in bull_words if re.search(r'\b' + w + r'\b', full))
    bear_hits = sum(1 for w in bear_words if re.search(r'\b' + w + r'\b', full))
    
    score = 0.0
    if bull_hits > bear_hits:
        score = min(1.0, 0.2 + (bull_hits - bear_hits) * 0.2)
    elif bear_hits > bull_hits:
        score = max(-1.0, -0.2 - (bear_hits - bull_hits) * 0.2)
        
    is_guidance_raised = 1 if any(w in full for w in ['expansion', 'record profit', 'order win', 'bonus issue']) else 0
    is_regulatory_risk = 1 if any(w in full for w in ['investigation', 'sebi', 'show cause', 'search', 'raid', 'penalty', 'tax demand', 'cbi']) else 0
    is_mgmt_change = 1 if any(w in full for w in ['resignation', 'appointed', 'ceo resigns', 'cfo resigns']) else 0
    
    label = 'BULLISH' if score > 0.15 else ('BEARISH' if score < -0.15 else 'NEUTRAL')
    return score, label, is_guidance_raised, is_regulatory_risk, is_mgmt_change

def parse_date(date_str):
    try:
        # e.g., "May 26, 2020, Tuesday"
        parts = date_str.split(',')
        clean = f"{parts[0].strip()}, {parts[1].strip()}"
        d_obj = datetime.datetime.strptime(clean, "%B %d, %Y")
        return d_obj.strftime("%Y-%m-%d %H:%M:%S")
    except:
        return None

def run():
    print("Downloading historical Indian Financial News (2003-2020)...")
    headers = {'User-Agent': 'Mozilla/5.0'}
    r = requests.get(CSV_URL, headers=headers, timeout=60)
    if r.status_code != 200:
        print(f"Failed to fetch CSV: {r.status_code}")
        return
        
    print("Parsing CSV...")
    df = pd.read_csv(io.StringIO(r.text))
    print(f"Total rows in dataset: {len(df)}")
    
    conn = get_db()
    symbols = get_known_symbols(conn)
    print(f"Matched with {len(symbols)} active stock symbols.")
    
    saved = 0
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    batch = []
    
    for idx, row in df.iterrows():
        title = str(row.get('Title', '')).strip()
        desc = str(row.get('Description', '')).strip()
        raw_date = str(row.get('Date', '')).strip()
        
        if not title:
            continue
            
        dt_formatted = parse_date(raw_date)
        if not dt_formatted:
            continue
            
        h_hash = compute_hash(title)
        s_hash = compute_hash(desc[:100])
        score, label, raised, reg_risk, mgmt_chg = score_text(title, desc)
        
        # Symbol matching in title or desc
        matched_sym = 'NIFTY50'
        for s in symbols:
            if len(s) >= 4 and (s in title.upper() or s in desc.upper()):
                matched_sym = s
                break
                
        batch.append((
            matched_sym, h_hash, s_hash, title, desc[:400],
            'Indian Financial News Archive', dt_formatted, now_str,
            score, label, 'EQUITY' if matched_sym != 'NIFTY50' else 'INDEX',
            score, max(0.0, score), raised, reg_risk, mgmt_chg
        ))
        
        if len(batch) >= 1000:
            conn.executemany("""
                INSERT OR IGNORE INTO news_sentiment (
                    symbol, headline_hash, skeleton_hash, title, snippet,
                    source, published_at, fetched_at, raw_score, label,
                    instrument_type, calibrated_score, finbert_prob_bullish,
                    is_guidance_raised, is_regulatory_risk, is_management_change
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, batch)
            conn.commit()
            saved += len(batch)
            batch = []
            if saved % 5000 == 0:
                print(f"Saved {saved} historical news records...")
                
    if batch:
        conn.executemany("""
            INSERT OR IGNORE INTO news_sentiment (
                symbol, headline_hash, skeleton_hash, title, snippet,
                source, published_at, fetched_at, raw_score, label,
                instrument_type, calibrated_score, finbert_prob_bullish,
                is_guidance_raised, is_regulatory_risk, is_management_change
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, batch)
        conn.commit()
        saved += len(batch)
        
    conn.close()
    print(f"Historical News Backfill Complete! Added {saved} records.")

if __name__ == '__main__':
    run()
