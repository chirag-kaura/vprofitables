"""
NSE Corporate Announcements & Material Event Ingestor
Fetches official corporate filings directly from NSE Equities API
"""

import sqlite3
import datetime
import hashlib
import requests
import json

DB_PATH = 'market_data_v2.db'

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn

def compute_hash(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def score_announcement(title, desc):
    text = (title + " " + desc).lower()
    is_guidance_raised = 1 if any(w in text for w in ['expansion', 'capacity increase', 'record profit', 'order win', 'bagged order', 'bonus issue']) else 0
    is_regulatory_risk = 1 if any(w in text for w in ['investigation', 'sebi', 'show cause', 'search', 'raid', 'penalty', 'tax demand', 'cbi', 'litigation']) else 0
    is_mgmt_change = 1 if any(w in text for w in ['resignation', 'appointed', 'ceo resigns', 'cfo resigns', 'auditor resigns']) else 0
    
    score = 0.0
    if is_regulatory_risk:
        score = -0.75
    elif 'resignation' in text:
        score = -0.40
    elif is_guidance_raised:
        score = +0.70
    elif any(w in text for w in ['dividend', 'buyback', 'growth']):
        score = +0.50
    elif any(w in text for w in ['loss', 'decline', 'drop in profit', 'strike']):
        score = -0.50
        
    return score, is_guidance_raised, is_regulatory_risk, is_mgmt_change

def fetch_nse_announcements():
    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/122.0.0.0 Safari/537.36',
        'Accept': 'application/json, text/plain, */*',
        'Referer': 'https://www.nseindia.com/companies-listing/corporate-filings-announcements'
    })
    
    try:
        # Step 1: Warm session cookie
        session.get("https://www.nseindia.com", timeout=8)
        
        # Step 2: Fetch announcements
        url = "https://www.nseindia.com/api/corporate-announcements?index=equities"
        r = session.get(url, timeout=10)
        if r.status_code == 200:
            return r.json()
    except Exception as e:
        print(f"NSE API fetch notice: {e}")
    return []

def run():
    announcements = fetch_nse_announcements()
    print(f"Fetched {len(announcements)} announcements from NSE.")
    if not announcements:
        return
        
    conn = get_db()
    saved = 0
    now_str = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    for item in announcements:
        sym = item.get('symbol', '').strip()
        headline = item.get('desc', item.get('subject', '')).strip()
        desc = item.get('attchmntText', '').strip()
        dt = item.get('an_dt', now_str)
        
        if not headline or not sym:
            continue
            
        h_hash = compute_hash(headline)
        s_hash = compute_hash(desc[:100])
        score, raised, reg_risk, mgmt_chg = score_announcement(headline, desc)
        
        try:
            conn.execute("""
                INSERT OR IGNORE INTO news_sentiment (
                    symbol, headline_hash, skeleton_hash, title, snippet,
                    source, published_at, fetched_at, raw_score, label,
                    instrument_type, calibrated_score, finbert_prob_bullish,
                    is_guidance_raised, is_regulatory_risk, is_management_change
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'EQUITY', ?, ?, ?, ?, ?)
            """, (
                sym, h_hash, s_hash, headline, desc[:400],
                'NSE Corporate Filing', dt, now_str,
                score, 'BULLISH' if score > 0.2 else ('BEARISH' if score < -0.2 else 'NEUTRAL'),
                score, max(0.0, score), raised, reg_risk, mgmt_chg
            ))
            saved += 1
        except Exception:
            pass
            
    conn.commit()
    conn.close()
    print(f"Saved {saved} official NSE corporate announcements.")

if __name__ == '__main__':
    run()
