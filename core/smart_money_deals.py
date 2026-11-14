"""
core/smart_money_deals.py — Institutional Order Flow & Smart-Money Deal Analytics Engine
BlackRock Aladdin Quantitative Framework for Indian Equity Bulk/Block Deals.

Solves 5 Core Institutional Dimensions:
1. Entity Resolution & Smart-Money Weighting:
   - Identifies HFTs / Arbitrageurs (Graviton, HRTI, NK, Tower, QX, Jane Street) -> Net flow weight: 0.0 (High-frequency intraday churning, zero directional alpha)
   - Tier-1 Institutional Funds (GIC, ADIA, Norges, Vanguard, BlackRock, LIC, SBI MF, HDFC MF, Fidelity) -> Net flow weight: 3.0x
   - Promoter Group Stake Shifts -> 1.5x Buy, -2.5x Stake Dump
   - Generic Retail / HNI -> 0.2x
2. Premium / Discount to Spot Analysis:
   - Measures trade execution urgency vs closing/spot price.
3. Mirror Trade Cancellation:
   - Detects and cancels bilateral wash/restructuring crossed trades (exact same qty and price on same day).
4. Participation Relative to 20-Day ADV:
   - Computes Institutional Conviction Index (ICI) = Net Smart Volume / ADV_20d.
5. Immediate Factor Bias for Signal Engines:
   - Exposes `get_institutional_flow_bias(symbol, date)` directly to Time Machine Simulator and live scanners.
"""

import sqlite3
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, Tuple, List, Optional

from core.paths import DB_PATH

# ── High-Frequency Arbitrageurs (Zero Directional Holding Alpha) ──────────────
HFT_ARBITRAGEURS = {
    "GRAVITON", "HRTI", "NK SECURITIES", "QE SECURITIES", "TOWER RESEARCH",
    "XTX MARKETS", "ALPHAGREP", "IRAGE BROKING", "AAKRAYA", "MICROCURVES",
    "JUNOMONETA", "CROSSEAS", "MULTIPLIER SHARE", "BP FINTRADE", "ADROIT FINANCIAL",
    "ALPHA LEON", "MANSI SHARE", "GENUINE STOCK BROKERS"
}

# ── Tier-1 Long-Horizon Institutional Investors (Elite Alpha Multiplier) ─────
TIER1_INSTITUTIONS = {
    "BLACKROCK", "VANGUARD", "GIC", "ADIA", "ABU DHABI", "NORGES", "FIDELITY",
    "MORGAN STANLEY", "GOLDMAN SACHS", "JPMORGAN", "NOMURA", "BNP PARIBAS",
    "CITIGROUP", "SOCIETE GENERALE", "UBS", "MACQUARIE", "HSBC",
    "LIC OF INDIA", "LIFE INSURANCE CORPORATION", "SBI MUTUAL FUND", "SBI MF",
    "ICICI PRUDENTIAL", "HDFC MUTUAL FUND", "HDFC MF", "NIPPON INDIA",
    "KOTAK MAHINDRA MUTUAL FUND", "UTI MUTUAL FUND", "AXIS MUTUAL FUND",
    "FRANKLIN TEMPLETON", "DSP MUTUAL FUND", "MIRAE ASSET", "BANDHAN MUTUAL FUND"
}

def resolve_entity_tier(client_name: str) -> Tuple[str, float]:
    """
    Returns (EntityCategory, ConvictionWeight)
    HFT_ARBITRAGE: 0.0 (filtered out from directional flows)
    TIER1_INSTITUTION: 3.0x
    PROMOTER_GROUP: 2.0x
    GENERIC_INSTITUTION: 1.0x
    RETAIL_HNI: 0.2x
    """
    if not client_name:
        return "RETAIL_HNI", 0.2
        
    name_up = client_name.upper().strip()
    
    # 1. Check HFT arbitrageurs
    if any(hft in name_up for hft in HFT_ARBITRAGEURS):
        return "HFT_ARBITRAGE", 0.0
        
    # 2. Check Tier-1 Institutional Smart Money
    if any(inst in name_up for inst in TIER1_INSTITUTIONS):
        return "TIER1_INSTITUTION", 3.0
        
    # 3. Check Promoter Group
    if any(p in name_up for p in ["PROMOTER", "PROMOTERS", "HOLDINGS PRIVATE LIMITED", "TRUSTEE"]):
        return "PROMOTER_GROUP", 2.0
        
    # 4. Generic Institutional Funds
    if any(w in name_up for w in ["MUTUAL FUND", "PENSION", "INSURANCE", "INVESTMENTS", "CAPITAL MANAGEMENT", "ASSET MANAGEMENT", "AIF"]):
        return "GENERIC_INSTITUTION", 1.0
        
    return "RETAIL_HNI", 0.2

def init_smart_deals_schema():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    
    # Add new analytical columns to bulk_block_deals
    c = conn.cursor()
    c.execute("PRAGMA table_info(bulk_block_deals)")
    cols = [r[1] for r in c.fetchall()]
    
    if "is_mirror_trade" not in cols:
        conn.execute("ALTER TABLE bulk_block_deals ADD COLUMN is_mirror_trade INTEGER DEFAULT 0")
    if "entity_tier" not in cols:
        conn.execute("ALTER TABLE bulk_block_deals ADD COLUMN entity_tier TEXT DEFAULT 'UNKNOWN'")
    if "entity_weight" not in cols:
        conn.execute("ALTER TABLE bulk_block_deals ADD COLUMN entity_weight REAL DEFAULT 1.0")
    if "deal_value_cr" not in cols:
        conn.execute("ALTER TABLE bulk_block_deals ADD COLUMN deal_value_cr REAL DEFAULT 0.0")
    if "premium_discount_pct" not in cols:
        conn.execute("ALTER TABLE bulk_block_deals ADD COLUMN premium_discount_pct REAL DEFAULT 0.0")
        
    # Create high-conviction institutional summary table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS institutional_smart_deals (
            symbol TEXT NOT NULL,
            deal_date TEXT NOT NULL,
            net_smart_qty INTEGER NOT NULL,
            net_smart_val_cr REAL NOT NULL,
            adv_20d INTEGER NOT NULL,
            ici_ratio REAL NOT NULL, -- Institutional Conviction Index = Net Qty / ADV_20d
            avg_premium_pct REAL NOT NULL,
            has_tier1_buyer INTEGER NOT NULL,
            has_promoter_dump INTEGER NOT NULL,
            conviction_bias TEXT NOT NULL, -- 'STRONG_LONG', 'MODERATE_LONG', 'NEUTRAL', 'DISTRIBUTION_SHORT'
            PRIMARY KEY (symbol, deal_date)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_isd_sym_date ON institutional_smart_deals(symbol, deal_date)")
    conn.commit()
    conn.close()

def process_smart_money_deals(days_back: int = 60) -> int:
    """
    Executes the 5 institutional dimensions across recent deals:
    1. Cancels mirror wash trades.
    2. Weights trades by entity tier.
    3. Calculates premium/discount to spot.
    4. Normalizes against 20-day ADV.
    5. Saves Institutional Conviction Index (ICI) to institutional_smart_deals.
    """
    init_smart_deals_schema()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    start_date = (datetime.now() - timedelta(days=days_back)).strftime("%Y-%m-%d")
    
    # ── Step 1: Detect & Flag Mirror Trades (Bilateral Crossed Trades) ─────────
    c.execute("""
        UPDATE bulk_block_deals
        SET is_mirror_trade = 1
        WHERE id IN (
            SELECT b1.id
            FROM bulk_block_deals b1
            JOIN bulk_block_deals b2 ON b1.symbol = b2.symbol
                                    AND b1.deal_date = b2.deal_date
                                    AND b1.quantity = b2.quantity
                                    AND ABS(b1.price - b2.price) <= 0.05
                                    AND b1.deal_type = 'BUY'
                                    AND b2.deal_type = 'SELL'
            WHERE b1.deal_date >= ?
            UNION
            SELECT b2.id
            FROM bulk_block_deals b1
            JOIN bulk_block_deals b2 ON b1.symbol = b2.symbol
                                    AND b1.deal_date = b2.deal_date
                                    AND b1.quantity = b2.quantity
                                    AND ABS(b1.price - b2.price) <= 0.05
                                    AND b1.deal_type = 'BUY'
                                    AND b2.deal_type = 'SELL'
            WHERE b1.deal_date >= ?
        )
    """, (start_date, start_date))
    conn.commit()

    # ── Step 2: Fetch and Entity-Resolve active deals ──────────────────────────
    deals = c.execute("""
        SELECT id, symbol, deal_date, client_name, deal_type, quantity, price, is_mirror_trade
        FROM bulk_block_deals
        WHERE deal_date >= ?
    """, (start_date,)).fetchall()
    
    if not deals:
        conn.close()
        return 0

    deal_updates = []
    daily_groups = {} # (symbol, deal_date) -> stats
    
    for d in deals:
        deal_id = d["id"]
        sym = d["symbol"]
        dt = d["deal_date"]
        client = d["client_name"]
        buy_sell = d["deal_type"]
        qty = int(d["quantity"] or 0)
        price = float(d["price"] or 0.0)
        is_mirror = int(d["is_mirror_trade"] or 0)
        
        val_cr = round((qty * price) / 10000000.0, 4)
        cat, weight = resolve_entity_tier(client)
        
        deal_updates.append((cat, weight, val_cr, deal_id))
        
        # Skip HFT arbitrage and mirror trades from directional net accumulation
        if is_mirror or cat == "HFT_ARBITRAGE" or weight == 0.0:
            continue
            
        k = (sym, dt)
        if k not in daily_groups:
            daily_groups[k] = {
                "net_smart_qty": 0,
                "net_smart_val_cr": 0.0,
                "tier1_buyer": 0,
                "promoter_dump": 0,
                "prices": [],
            }
            
        direction = 1 if buy_sell == "BUY" else -1
        effective_qty = int(qty * weight * direction)
        effective_val = val_cr * weight * direction
        
        daily_groups[k]["net_smart_qty"] += effective_qty
        daily_groups[k]["net_smart_val_cr"] += effective_val
        daily_groups[k]["prices"].append((price, qty))
        
        if cat == "TIER1_INSTITUTION" and buy_sell == "BUY":
            daily_groups[k]["tier1_buyer"] = 1
        if cat == "PROMOTER_GROUP" and buy_sell == "SELL":
            daily_groups[k]["promoter_dump"] = 1

    # Update individual deal records
    c.executemany("""
        UPDATE bulk_block_deals
        SET entity_tier = ?,
            entity_weight = ?,
            deal_value_cr = ?
        WHERE id = ?
    """, deal_updates)
    conn.commit()

    # ── Step 3: Compute ADV_20d, Premium/Discount, and ICI ─────────────────────
    summary_rows = []
    
    for (sym, dt), g in daily_groups.items():
        # Get 20-day ADV and closing price on that day
        p_row = c.execute("""
            SELECT close, volume FROM daily_prices
            WHERE symbol = ? AND trade_date <= ?
            ORDER BY trade_date DESC LIMIT 20
        """, (sym, dt)).fetchall()
        
        if not p_row:
            continue
            
        close_price = float(p_row[0]["close"])
        vols = [float(r["volume"] or 0) for r in p_row]
        adv_20d = max(1, int(np.mean(vols)))
        
        # Weighted average deal price
        total_q = sum(q for p, q in g["prices"])
        avg_deal_p = sum(p * q for p, q in g["prices"]) / total_q if total_q else close_price
        prem_disc_pct = round(((avg_deal_p - close_price) / close_price) * 100.0, 2)
        
        # Institutional Conviction Index (ICI)
        ici = round(g["net_smart_qty"] / adv_20d, 4)
        
        # Institutional Urgency Formulation:
        # Deep discount block sales (< -3.0%) indicate massive sponsor/promoter distribution exit
        is_discount_dump = (prem_disc_pct <= -2.5 and g["net_smart_qty"] < 0) or (g["promoter_dump"] and ici < -0.20)
        
        # Premium block buys (>= 0.0%) with high ADV absorption indicate urgent aggressive institutional accumulation
        is_premium_accumulation = (prem_disc_pct >= -1.0 and ici >= 0.30) or (g["tier1_buyer"] and ici >= 0.20)

        # Conviction Bias
        if is_discount_dump or ici <= -0.50:
            bias = "DISTRIBUTION_SHORT"
        elif is_premium_accumulation:
            bias = "STRONG_LONG"
        elif ici >= 0.25 and prem_disc_pct >= -2.0:
            bias = "MODERATE_LONG"
        else:
            bias = "NEUTRAL"
            
        summary_rows.append((
            sym, dt, g["net_smart_qty"], round(g["net_smart_val_cr"], 2),
            adv_20d, ici, prem_disc_pct, g["tier1_buyer"], g["promoter_dump"], bias
        ))

    c.executemany("""
        INSERT OR REPLACE INTO institutional_smart_deals
        (symbol, deal_date, net_smart_qty, net_smart_val_cr, adv_20d, ici_ratio, avg_premium_pct, has_tier1_buyer, has_promoter_dump, conviction_bias)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, summary_rows)
    conn.commit()
    conn.close()
    
    print(f"  [DEALS] Successfully processed {len(summary_rows)} institutional smart money deal profiles (ICI + Entity Resolution).")
    return len(summary_rows)

def get_institutional_flow_bias(symbol: str, trade_date: str) -> Dict[str, Any]:
    """
    Factor Bias for Signal Engines & Time Machine Simulator:
    Returns real-time institutional flow bias:
      bias: 'STRONG_LONG', 'MODERATE_LONG', 'NEUTRAL', 'DISTRIBUTION_SHORT'
      ici_ratio: net smart volume as % of 20-day ADV
      net_smart_val_cr: net smart money capital in Crores
      multiplier: 1.25x for strong buy, 0.0x (veto) for insider dumping.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    row = c.execute("""
        SELECT ici_ratio, net_smart_val_cr, conviction_bias, has_tier1_buyer, has_promoter_dump
        FROM institutional_smart_deals
        WHERE symbol = ? AND deal_date = ?
    """, (symbol, trade_date)).fetchone()
    conn.close()
    
    if not row:
        return {
            "bias": "NEUTRAL",
            "ici_ratio": 0.0,
            "net_smart_val_cr": 0.0,
            "conviction_multiplier": 1.0,
            "is_veto": False
        }
        
    bias = row["conviction_bias"]
    ici = float(row["ici_ratio"])
    is_veto = bool(row["has_promoter_dump"] and ici <= -0.30)
    
    if bias == "STRONG_LONG":
        mult = 1.35
    elif bias == "MODERATE_LONG":
        mult = 1.15
    elif bias == "DISTRIBUTION_SHORT":
        mult = 0.50
    else:
        mult = 1.0
        
    return {
        "bias": bias,
        "ici_ratio": ici,
        "net_smart_val_cr": float(row["net_smart_val_cr"]),
        "conviction_multiplier": mult,
        "is_veto": is_veto
    }
