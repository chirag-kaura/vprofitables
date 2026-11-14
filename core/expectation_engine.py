"""
core/expectation_engine.py — Earnings Surprise vs. Street Consensus Delta Engine
Pillar 2 of BlackRock Event-Driven Alpha Framework.

Calculates:
Surprise Delta = (Reported Value - Consensus Estimate) / Consensus Estimate
Maps expectation gaps to extreme sentiment adjustments (Disappointment vs. Beat).
"""

import sqlite3
import re
from typing import Optional, Tuple, Dict
from core.paths import DB_PATH

def init_consensus_tables():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS earnings_consensus (
            symbol TEXT NOT NULL,
            quarter TEXT NOT NULL,
            metric_name TEXT NOT NULL,
            consensus_est REAL NOT NULL,
            reported_value REAL,
            surprise_pct REAL,
            reported_at TEXT,
            PRIMARY KEY (symbol, quarter, metric_name)
        )
    """)
    conn.commit()
    conn.close()

def parse_reported_financial_metrics(text: str) -> Dict[str, float]:
    """
    Parses reported numerical financial metrics from headline/snippet text.
    Detects PAT/Profit, Revenue, and Margin percentage changes.
    """
    metrics = {}
    if not text:
        return metrics
        
    t = text.lower()
    
    # 1. Look for profit jumps/falls
    profit_pct_match = re.search(r'(?:profit|pat|net profit)\s+(?:jumps|rises|up|surges|grows|falls|drops|down|slumps)\s+(?:by\s+)?(\d+(?:\.\d+)?)\s*%', t)
    if profit_pct_match:
        val = float(profit_pct_match.group(1))
        if any(w in profit_pct_match.group(0) for w in ["falls", "drops", "down", "slumps"]):
            val = -val
        metrics["profit_growth_pct"] = val
        
    # 2. Look for absolute crore figures
    crore_match = re.search(r'(?:rs\.?|inr|₹)?\s*(\d+(?:,\d+)*(?:\.\d+)?)\s*(?:cr|crore)', t)
    if crore_match:
        c_val = float(crore_match.group(1).replace(",", ""))
        metrics["reported_crore"] = c_val
        
    # 3. Look for explicit beat/miss phrasing
    if any(p in t for p in ["beats estimates", "above estimates", "beats street", "beats quarterly", "beats profit", "profit beat"]):
        metrics["beat_flag"] = 1.0
    elif any(p in t for p in ["misses estimates", "below estimates", "misses street", "misses quarterly", "misses profit", "profit miss"]):
        metrics["miss_flag"] = -1.0
        
    return metrics

def calculate_surprise_adjusted_sentiment(symbol: str, raw_score: float, text: str) -> Tuple[float, Optional[float]]:
    """
    Adjusts raw sentiment score based on expectation surprise.
    Returns (adjusted_score, surprise_pct)
    """
    metrics = parse_reported_financial_metrics(text)
    
    # Direct street beat/miss signals
    if metrics.get("miss_flag", 0) == -1.0:
        # A miss is penalized by -0.75 minimum regardless of headline phrasing
        adjusted_score = min(-0.65, raw_score - 0.70)
        return round(adjusted_score, 4), -15.0
        
    if metrics.get("beat_flag", 0) == 1.0:
        adjusted_score = max(0.65, raw_score + 0.40)
        return round(min(1.0, adjusted_score), 4), 15.0
        
    # Consensus database lookup if available
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    init_consensus_tables()
    row = conn.execute("""
        SELECT consensus_est, surprise_pct FROM earnings_consensus
        WHERE symbol = ? ORDER BY reported_at DESC LIMIT 1
    """, (symbol,)).fetchone()
    conn.close()
    
    if row and row["surprise_pct"] is not None:
        surp = float(row["surprise_pct"])
        # Scale score by surprise deviation
        adj = raw_score + (surp / 50.0)
        return round(max(-1.0, min(1.0, adj)), 4), surp
        
    return raw_score, None
