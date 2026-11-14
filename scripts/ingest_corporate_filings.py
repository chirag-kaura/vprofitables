"""
Corporate Announcements & BSE/NSE Filings Ingestor
Fetches official corporate announcements for Indian Equities:
- Board Meetings, Financial Results, Dividends, Mergers, Regulatory actions, Resignations.
- Automatically scores material events for the news_sentiment table.
"""

import sqlite3
import datetime
import hashlib
import json
import requests
import time

DB_PATH = 'market_data_v2.db'

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/122.0.0.0 Safari/537.36',
    'Accept': 'application/json, text/plain, */*',
    'Referer': 'https://www.bseindia.com/'
}

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn

def compute_hash(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def score_announcement(title, desc):
    text = (title + " " + desc).lower()
    
    # Classification rules for material announcements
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

def fetch_bse_announcements():
    # BSE provides clean structured JSON feeds of corporate announcements
    url = "https://api.bseindia.com/BseIndiaAPI/api/AnnSubCategoryGetData/w"
    params = {
        'pageno': 1,
        'strCat': '-1',
        'strPrevDate': (datetime.date.today() - datetime.timedelta(days=7)).strftime('%Y%m%d'),
        'strScrip': '',
        'strSearch': 'P',
        'strToDate': datetime.date.today().strftime('%Y%m%d'),
        'strType': 'C'
    }
    
    try:
        r = requests.get(url, params=params, headers=HEADERS, timeout=12)
        if r.status_code == 200:
            data = r.json()
            table = data.get('Table', [])
            return table
    except Exception as e:
        print(f"BSE API fetch notice: {e}")
    return []

def ingest_announcements():
    announcements = fetch_bse_announcements()
    print(f"Fetched {len(announcements)} corporate announcements.")
    if not announcements:
        return 0
        
    conn = get_db()
    saved = 0
    now_str = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    for item in announcements:
        sym = item.get('SCRIP_CD', item.get('SLONGNAME', 'UNKNOWN')).strip()
        headline = item.get('HEADLINE', item.get('NEWSSUB', '')).strip()
        desc = item.get('MORE', '').strip()
        dt = item.get('NEWS_DT', '')
        
        if not headline:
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
                'Corporate Filing (BSE)', dt or now_str, now_str,
                score, 'BULLISH' if score > 0.2 else ('BEARISH' if score < -0.2 else 'NEUTRAL'),
                score, max(0.0, score), raised, reg_risk, mgmt_chg
            ))
            saved += 1
        except Exception:
            pass
            
    conn.commit()
    conn.close()
    print(f"Saved {saved} high-priority corporate filings into news_sentiment.")
    return saved

if __name__ == '__main__':
    ingest_announcements()
