"""
core/news_velocity.py — Abnormal Media Volume (AMV) & News Velocity Acceleration Engine
Pillar 4 of BlackRock Event-Driven Alpha Framework.

Calculates:
1. 24h News Volume (V_24h)
2. 30-day baseline mean (mu_30d) and standard deviation (sigma_30d)
3. Abnormal Media Volume (AMV) Z-Score: Z = (V_24h - mu_30d) / (sigma_30d + eps)
4. Velocity Multiplier: Scales raw sentiment confidence.
"""

import sqlite3
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, Tuple, Optional

from core.paths import DB_PATH

def init_velocity_tables():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS news_velocity_stats (
            symbol TEXT NOT NULL,
            calc_date TEXT NOT NULL,
            vol_24h INTEGER NOT NULL,
            mean_vol_30d REAL NOT NULL,
            std_vol_30d REAL NOT NULL,
            amv_zscore REAL NOT NULL,
            velocity_multiplier REAL NOT NULL,
            PRIMARY KEY (symbol, calc_date)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_nvs_sym_date ON news_velocity_stats(symbol, calc_date)")
    conn.commit()
    conn.close()

def parse_iso_date(dt_str: str) -> Optional[datetime]:
    if not dt_str:
        return None
    s = dt_str.strip()[:19]
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s[:len(fmt.replace("%Y","2000").replace("%m","01").replace("%d","01").replace("%H","00").replace("%M","00").replace("%S","00"))], fmt)
        except Exception:
            pass
    # Handle dd-MMM-yyyy e.g. 31-Oct-2026 23:07:03
    for fmt in ("%d-%b-%Y %H:%M:%S", "%d-%b-%Y %H:%M", "%d-%b-%Y"):
        try:
            return datetime.strptime(s, fmt)
        except Exception:
            pass
    return None

def compute_abnormal_media_volume(symbol: str, as_of_date: str) -> Tuple[float, float, int]:
    """
    Returns (amv_zscore, velocity_multiplier, vol_24h)
    amv_zscore: how many standard deviations today's news volume exceeds the 30-day norm.
    velocity_multiplier: 1.0 (normal) up to 2.5 (extreme burst of institutional news).
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    # We look back 30 days before as_of_date
    try:
        cur_dt = datetime.strptime(as_of_date[:10], "%Y-%m-%d")
    except Exception:
        cur_dt = datetime.now()
        
    start_dt = cur_dt - timedelta(days=31)
    
    rows = c.execute("""
        SELECT published_at FROM news_sentiment
        WHERE symbol = ? AND published_at IS NOT NULL AND published_at != ''
        AND published_at >= ? AND published_at <= ?
    """, (symbol, start_dt.strftime("%Y-%m-%d"), (cur_dt + timedelta(days=1)).strftime("%Y-%m-%d"))).fetchall()
    
    conn.close()
    
    # Bucket by day
    daily_counts = {}
    for i in range(32):
        d = (start_dt + timedelta(days=i)).strftime("%Y-%m-%d")
        daily_counts[d] = 0
        
    for r in rows:
        p_dt = parse_iso_date(r["published_at"])
        if p_dt:
            d_str = p_dt.strftime("%Y-%m-%d")
            if d_str in daily_counts:
                daily_counts[d_str] += 1
                
    target_d = cur_dt.strftime("%Y-%m-%d")
    vol_24h = daily_counts.get(target_d, 0)
    
    history_vols = [v for k, v in daily_counts.items() if k < target_d]
    if not history_vols:
        return 0.0, 1.0, vol_24h
        
    mu = float(np.mean(history_vols))
    sigma = float(np.std(history_vols))
    eps = 0.5 # smoothing factor for low-frequency instruments
    
    z_score = (vol_24h - mu) / (sigma + eps)
    
    # Non-linear velocity multiplier:
    # Z <= 0 -> 1.0
    # Z = 2.0 -> 1.5x conviction
    # Z >= 4.0 -> 2.5x conviction (institutional breakout event)
    if z_score <= 0.0:
        multiplier = 1.0
    elif z_score <= 3.0:
        multiplier = 1.0 + (z_score * 0.25)
    else:
        multiplier = min(2.5, 1.75 + ((z_score - 3.0) * 0.25))
        
    return round(z_score, 2), round(multiplier, 2), vol_24h
