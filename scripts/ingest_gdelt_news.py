"""
GDELT 2.0 Global Financial News API Ingestor
Free global media database with tone and sentiment scoring.
Fetches high-impact news mentions for Indian markets (NIFTY, NSE, Sector leaders).
"""

import sqlite3
import datetime
import hashlib
import requests
import urllib.parse

DB_PATH = 'market_data_v2.db'

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn

def compute_hash(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()

def fetch_gdelt_news(query="NSE NIFTY stock", max_records=50):
    encoded = urllib.parse.quote(query)
    # GDELT 2.0 Doc API
    url = f"https://api.gdeltproject.org/api/v2/doc/doc?query={encoded}&mode=ArtList&maxrecords={max_records}&format=json&sort=DateDesc"
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
    }
    
    try:
        r = requests.get(url, headers=headers, timeout=15)
        if r.status_code == 200:
            data = r.json()
            return data.get('articles', [])
    except Exception as e:
        print(f"GDELT fetch notice: {e}")
    return []

def run():
    queries = ["NSE Nifty", "Tata Motors earnings", "HDFC Bank SEBI", "Reliance Industries"]
    conn = get_db()
    total_saved = 0
    now_str = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    for q in queries:
        articles = fetch_gdelt_news(q, max_records=30)
        for art in articles:
            title = art.get('title', '').strip()
            url = art.get('url', '')
            seendate = art.get('seendate', now_str)
            domain = art.get('domain', 'GDELT Global News')
            
            if not title:
                continue
                
            h_hash = compute_hash(title)
            s_hash = compute_hash(url)
            
            # Simple keyword sentiment heuristic
            t_low = title.lower()
            score = 0.0
            if any(w in t_low for w in ['surge', 'jump', 'profit', 'record', 'rally', 'upgrade', 'beat']):
                score = 0.6
            elif any(w in t_low for w in ['plunge', 'drop', 'slump', 'loss', 'probe', 'fraud', 'downgrade']):
                score = -0.6
                
            try:
                conn.execute("""
                    INSERT OR IGNORE INTO news_sentiment (
                        symbol, headline_hash, skeleton_hash, title, snippet,
                        source, published_at, fetched_at, raw_score, label,
                        instrument_type, calibrated_score, url
                    ) VALUES ('NIFTY50', ?, ?, ?, ?, ?, ?, ?, ?, ?, 'INDEX', ?, ?)
                """, (
                    h_hash, s_hash, title, f"Domain: {domain}",
                    f"GDELT ({domain})", seendate, now_str,
                    score, 'BULLISH' if score > 0 else ('BEARISH' if score < 0 else 'NEUTRAL'),
                    score, url
                ))
                total_saved += 1
            except Exception:
                pass
                
    conn.commit()
    conn.close()
    print(f"Saved {total_saved} global GDELT articles into news_sentiment.")

if __name__ == '__main__':
    run()
