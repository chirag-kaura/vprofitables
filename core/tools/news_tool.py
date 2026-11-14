import sqlite3
from pathlib import Path
from typing import List, Dict, Any, Optional

DB_PATH = Path(__file__).resolve().parent.parent.parent / "market_data_v2.db"

def query_verified_company_news(
    symbol: str,
    sentiment_filter: Optional[str] = None, # 'bearish', 'bullish', or None
    limit: int = 5
) -> List[Dict[str, Any]]:
    """
    Queries real verified news headlines, publication dates, publishers, and sentiment tags
    from the local database (71,165 articles across NSE 500+).
    """
    clean = symbol.strip().upper().replace(".NS", "").replace(".BO", "")
    
    if not DB_PATH.exists():
        return []

    try:
        conn = sqlite3.connect(str(DB_PATH))
        cursor = conn.cursor()

        if sentiment_filter == "bearish":
            query = """
                SELECT title, snippet, source, published_at, label, calibrated_score, url
                FROM news_sentiment
                WHERE symbol = ? AND (label LIKE '%BEARISH%' OR calibrated_score < 0)
                ORDER BY published_at DESC
                LIMIT ?
            """
            cursor.execute(query, (clean, limit))
        elif sentiment_filter == "bullish":
            query = """
                SELECT title, snippet, source, published_at, label, calibrated_score, url
                FROM news_sentiment
                WHERE symbol = ? AND (label LIKE '%BULLISH%' OR calibrated_score > 0)
                ORDER BY published_at DESC
                LIMIT ?
            """
            cursor.execute(query, (clean, limit))
        else:
            query = """
                SELECT title, snippet, source, published_at, label, calibrated_score, url
                FROM news_sentiment
                WHERE symbol = ?
                ORDER BY published_at DESC
                LIMIT ?
            """
            cursor.execute(query, (clean, limit))

        rows = cursor.fetchall()
        
        # If no strict sentiment match, fallback to latest news
        if not rows and sentiment_filter:
            fallback_query = """
                SELECT title, snippet, source, published_at, label, calibrated_score, url
                FROM news_sentiment
                WHERE symbol = ?
                ORDER BY published_at DESC
                LIMIT ?
            """
            cursor.execute(fallback_query, (clean, limit))
            rows = cursor.fetchall()

        conn.close()

        results = []
        for r in rows:
            results.append({
                "title": r[0],
                "snippet": r[1] or "",
                "source": r[2] or "Financial Press",
                "published_at": r[3] or "N/A",
                "label": r[4] or "NEUTRAL",
                "calibrated_score": round(float(r[5]), 3) if r[5] is not None else 0.0,
                "url": r[6] or ""
            })
        return results
    except Exception as e:
        print(f"Error querying news_sentiment: {e}")
        return []
