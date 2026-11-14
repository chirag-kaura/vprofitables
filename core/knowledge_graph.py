"""
core/knowledge_graph.py — Directed Knowledge Graph & Supply Chain Contagion Engine
Pillar 1 of BlackRock Event-Driven Alpha Framework.

Propagates macro shocks and inter-company supply-chain sensitivities:
- Crude Oil Shocks -> Negative Margin shock to Paints & Tyres, Windfall to Upstream Oil
- Fed/Interest Rate Hikes -> Contagion shock to NBFCs & Banks
- US Tech/Nasdaq Selloff -> Gap down shock to Indian IT Giants
"""

import sqlite3
from typing import Dict, List, Tuple

from core.paths import DB_PATH

DEFAULT_GRAPH_EDGES = [
    # Source, Target, Relationship, Sensitivity Weight (-1.0 to +1.0)
    # 1. Crude Oil Contagion
    ("CRUDEOIL", "ONGC", "COMMODITY_WINDFALL", 0.75),
    ("CRUDEOIL", "OIL", "COMMODITY_WINDFALL", 0.70),
    ("CRUDEOIL", "RELIANCE", "COMMODITY_WINDFALL", 0.40),
    ("CRUDEOIL", "ASIANPAINT", "MARGIN_SQUEEZE", -0.70),
    ("CRUDEOIL", "BERGEPAINT", "MARGIN_SQUEEZE", -0.65),
    ("CRUDEOIL", "KANSAINER", "MARGIN_SQUEEZE", -0.60),
    ("CRUDEOIL", "MRF", "MARGIN_SQUEEZE", -0.65),
    ("CRUDEOIL", "APOLLOTYRE", "MARGIN_SQUEEZE", -0.60),
    ("CRUDEOIL", "CEATLTD", "MARGIN_SQUEEZE", -0.55),
    ("CRUDEOIL", "INDIGO", "MARGIN_SQUEEZE", -0.80),
    ("CRUDEOIL", "SPICEJET", "MARGIN_SQUEEZE", -0.75),
    
    # 2. Global Tech / Nasdaq Contagion to Indian IT
    ("NIFTYIT", "TCS", "SECTOR_CONTAGION", 0.90),
    ("NIFTYIT", "INFY", "SECTOR_CONTAGION", 0.95),
    ("NIFTYIT", "WIPRO", "SECTOR_CONTAGION", 0.85),
    ("NIFTYIT", "HCLTECH", "SECTOR_CONTAGION", 0.85),
    ("NIFTYIT", "TECHM", "SECTOR_CONTAGION", 0.80),
    ("NIFTYIT", "LTIM", "SECTOR_CONTAGION", 0.85),
    
    # 3. Banking & Rate Sensitivities
    ("BANKNIFTY", "HDFCBANK", "SECTOR_CONTAGION", 0.95),
    ("BANKNIFTY", "ICICIBANK", "SECTOR_CONTAGION", 0.90),
    ("BANKNIFTY", "SBIN", "SECTOR_CONTAGION", 0.85),
    ("BANKNIFTY", "KOTAKBANK", "SECTOR_CONTAGION", 0.80),
    ("BANKNIFTY", "AXISBANK", "SECTOR_CONTAGION", 0.85),
    
    # 4. Auto Supply Chain & Raw Material Steel
    ("TATASTEEL", "TATAMOTORS", "RAW_MATERIAL_COST", -0.40),
    ("TATASTEEL", "MARUTI", "RAW_MATERIAL_COST", -0.35),
    ("JSWSTEEL", "M&M", "RAW_MATERIAL_COST", -0.35),
    
    # 5. Bullion & Dollar Sensitivities
    ("GOLD", "TITAN", "JEWELRY_DEMAND", 0.50),
    ("GOLD", "KALYANKJIL", "JEWELRY_DEMAND", 0.55),
    ("GOLD", "MUTHOOTFIN", "LOAN_COLLATERAL_VALUE", 0.65),
    ("GOLD", "MANAPPURAM", "LOAN_COLLATERAL_VALUE", 0.60),
]

def init_knowledge_graph():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS instrument_graph (
            source_symbol TEXT NOT NULL,
            target_symbol TEXT NOT NULL,
            relationship TEXT NOT NULL,
            sensitivity_weight REAL NOT NULL,
            PRIMARY KEY (source_symbol, target_symbol, relationship)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_ig_src ON instrument_graph(source_symbol)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_ig_tgt ON instrument_graph(target_symbol)")
    
    # Seed default graph edges
    conn.executemany("""
        INSERT OR IGNORE INTO instrument_graph (source_symbol, target_symbol, relationship, sensitivity_weight)
        VALUES (?, ?, ?, ?)
    """, DEFAULT_GRAPH_EDGES)
    
    conn.commit()
    conn.close()

def get_propagated_sentiment(source_symbol: str, raw_score: float) -> List[Tuple[str, float, str]]:
    """
    Given a sentiment shock on source_symbol, returns list of downstream (target_symbol, shock_score, relationship)
    """
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    rows = c.execute("""
        SELECT target_symbol, sensitivity_weight, relationship
        FROM instrument_graph
        WHERE source_symbol = ?
    """, (source_symbol,)).fetchall()
    conn.close()
    
    results = []
    for tgt, weight, rel in rows:
        shock = round(raw_score * weight, 4)
        results.append((tgt, shock, rel))
    return results

def get_upstream_exposures(target_symbol: str) -> List[Tuple[str, float, str]]:
    """
    Returns upstream macro/commodity factors that influence this target symbol.
    """
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    rows = c.execute("""
        SELECT source_symbol, sensitivity_weight, relationship
        FROM instrument_graph
        WHERE target_symbol = ?
    """, (target_symbol,)).fetchall()
    conn.close()
    return rows
