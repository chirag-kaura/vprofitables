"""
scrape_deals.py — Unified Institutional Bulk & Block Deals Pipeline
===================================================================
Single, high-performance atomic pipeline for NSE Bulk & Block Deals:
1. Ingests raw deal transactions via nselib.
2. Fast tuple parsing (itertuples) with automatic deduplication.
3. Automatically triggers mirror/wash trade cancellation.
4. Executes Smart-Money entity resolution (HFT filtering + Tier-1 institutional weighting).
5. Computes Institutional Conviction Index (ICI = Net Smart Volume / 20-Day ADV) and writes to daily_bulk_summary & institutional_smart_deals.

Retires and supersedes process_bulk_deals.py.

Usage:
  python scrape_deals.py               # fetch missing days up to today
  python scrape_deals.py --days 30     # check the last 30 days for missing data
"""

import os
import sys
import sqlite3
import argparse
import pandas as pd
from datetime import date, datetime, timedelta
from nselib import capital_market

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from core.paths import DB_PATH
from core.smart_money_deals import process_smart_money_deals, init_smart_deals_schema

def ensure_db_tables(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS bulk_block_deals (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            deal_date   TEXT NOT NULL,
            symbol      TEXT NOT NULL,
            deal_type   TEXT NOT NULL,
            quantity    INTEGER DEFAULT 0,
            price       REAL    DEFAULT 0,
            deal_kind   TEXT NOT NULL,
            client_name TEXT    DEFAULT '',
            fetched_at  TEXT, 
            security_name TEXT DEFAULT '',
            is_mirror_trade INTEGER DEFAULT 0,
            entity_tier TEXT DEFAULT 'UNKNOWN',
            entity_weight REAL DEFAULT 1.0,
            deal_value_cr REAL DEFAULT 0.0,
            premium_discount_pct REAL DEFAULT 0.0,
            UNIQUE(deal_date, symbol, deal_type, deal_kind, quantity)
        );
        CREATE TABLE IF NOT EXISTS deals_checked_dates (
            deal_date   TEXT PRIMARY KEY,
            deals_found INTEGER DEFAULT 0,
            checked_at  TEXT DEFAULT (datetime('now','localtime'))
        );
        CREATE INDEX IF NOT EXISTS idx_bb_deals_date ON bulk_block_deals(deal_date, deal_kind);
        CREATE INDEX IF NOT EXISTS idx_bb_deals_sym ON bulk_block_deals(symbol, deal_date);
    """)
    conn.commit()

def get_missing_dates(conn: sqlite3.Connection, check_days: int) -> list:
    missing = []
    end_date = date.today()
    start_date = end_date - timedelta(days=check_days)
    curr = start_date
    while curr <= end_date:
        if curr.weekday() < 5:  # Mon-Fri
            date_str = curr.strftime("%Y-%m-%d")
            cur = conn.cursor()
            cur.execute("""
                SELECT 1 FROM bulk_block_deals WHERE deal_date = ?
                UNION
                SELECT 1 FROM deals_checked_dates WHERE deal_date = ?
            """, (date_str, date_str))
            if not cur.fetchone():
                missing.append(curr)
        curr += timedelta(days=1)
    return missing

def parse_and_save(conn: sqlite3.Connection, df: pd.DataFrame, deal_kind: str) -> int:
    if df is None or df.empty:
        return 0
    rows = []
    for row in df.itertuples(index=False):
        row_dict = row._asdict() if hasattr(row, '_asdict') else row.__dict__
        try:
            raw_date = str(row_dict.get('Date', '')).strip()
            if not raw_date:
                continue
            dt_obj = datetime.strptime(raw_date, "%d-%b-%Y")
            db_date = dt_obj.strftime("%Y-%m-%d")
        except ValueError:
            continue
            
        symbol = str(row_dict.get('Symbol', '')).strip()
        sec_name = str(row_dict.get('SecurityName', '')).strip()
        client = str(row_dict.get('ClientName', '')).strip()
        buy_sell = str(row_dict.get('Buy/Sell', '')).strip()
        
        try:
            qty_str = str(row_dict.get('QuantityTraded', '0')).replace(',', '')
            qty = int(qty_str) if qty_str != '-' else 0
        except:
            qty = 0
            
        try:
            price_str = str(row_dict.get('TradePrice/Wght.Avg.Price', '0.0')).replace(',', '')
            price = float(price_str) if price_str != '-' else 0.0
        except:
            price = 0.0
            
        rows.append({
            "deal_date": db_date,
            "symbol": symbol,
            "deal_type": buy_sell,
            "quantity": qty,
            "price": price,
            "deal_kind": deal_kind,
            "client_name": client,
            "security_name": sec_name
        })
        
    if not rows:
        return 0
        
    initial_changes = conn.total_changes
    conn.executemany("""
        INSERT OR IGNORE INTO bulk_block_deals
            (deal_date, symbol, deal_type, quantity, price, deal_kind, client_name, security_name, fetched_at)
        VALUES
            (:deal_date, :symbol, :deal_type, :quantity, :price, :deal_kind, :client_name, :security_name, datetime('now','localtime'))
    """, rows)
    conn.commit()
    
    try:
        from core.tracker import handle_bulk_deals_drip
        handle_bulk_deals_drip(rows, conn=conn)
    except Exception as _e:
        pass
        
    return conn.total_changes - initial_changes

def sync_daily_bulk_summary(days_back: int = 30):
    """
    Unified transformation stage: computes daily_bulk_summary directly from clean deals
    without needing a separate process_bulk_deals.py script.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA journal_mode=WAL")
    c = conn.cursor()
    
    start_date = (datetime.now() - timedelta(days=days_back)).strftime("%Y-%m-%d")
    
    # 1. Clean aggregation query
    agg_query = """
        WITH CleanDeals AS (
            SELECT 
                b.symbol,
                b.deal_date,
                b.deal_type,
                b.quantity,
                b.price,
                COALESCE(b.entity_tier, 'RETAIL_HNI') as entity_tier,
                COALESCE(b.entity_weight, 1.0) as entity_weight,
                COALESCE(b.is_mirror_trade, 0) as is_mirror
            FROM bulk_block_deals b
            WHERE b.deal_date >= ?
        )
        SELECT 
            cd.symbol,
            cd.deal_date,
            SUM(CASE WHEN cd.is_mirror = 0 AND cd.deal_type = 'BUY' THEN cd.quantity 
                     WHEN cd.is_mirror = 0 AND cd.deal_type = 'SELL' THEN -cd.quantity ELSE 0 END) as net_quantity,
            SUM(CASE WHEN cd.is_mirror = 0 AND cd.deal_type = 'BUY' THEN (cd.quantity * cd.price)
                     WHEN cd.is_mirror = 0 AND cd.deal_type = 'SELL' THEN -(cd.quantity * cd.price) ELSE 0 END) as net_capital_flow,
            SUM(CASE WHEN cd.is_mirror = 0 THEN cd.quantity ELSE 0 END) as total_deal_vol,
            SUM(CASE WHEN cd.is_mirror = 0 AND cd.entity_tier IN ('TIER1_INSTITUTION', 'GENERIC_INSTITUTION') AND cd.deal_type = 'BUY' THEN cd.quantity ELSE 0 END) as inst_buy_vol,
            SUM(CASE WHEN cd.is_mirror = 0 AND cd.entity_tier IN ('TIER1_INSTITUTION', 'GENERIC_INSTITUTION') AND cd.deal_type = 'SELL' THEN cd.quantity ELSE 0 END) as inst_sell_vol,
            SUM(CASE WHEN cd.is_mirror = 0 AND cd.entity_tier = 'TIER1_INSTITUTION' AND cd.deal_type = 'BUY' THEN (cd.quantity * cd.price / 10000000.0) * cd.entity_weight
                     WHEN cd.is_mirror = 0 AND cd.entity_tier = 'TIER1_INSTITUTION' AND cd.deal_type = 'SELL' THEN -(cd.quantity * cd.price / 10000000.0) * cd.entity_weight ELSE 0.0 END) as smart_val_cr,
            MAX(CASE WHEN cd.entity_tier = 'TIER1_INSTITUTION' AND cd.deal_type = 'BUY' THEN 1 ELSE 0 END) as has_tier1_buyer,
            MAX(CASE WHEN cd.entity_tier = 'PROMOTER_GROUP' AND cd.deal_type = 'SELL' THEN 1 ELSE 0 END) as has_promoter_dump
        FROM CleanDeals cd
        GROUP BY cd.symbol, cd.deal_date
    """
    
    rows = c.execute(agg_query, (start_date,)).fetchall()
    if not rows:
        conn.close()
        return 0

    sym_date_pairs = [(r[0], r[1]) for r in rows]
    daily_vols = {}
    
    for i in range(0, len(sym_date_pairs), 200):
        chunk = sym_date_pairs[i:i+200]
        q_vol = f"SELECT symbol, trade_date, volume FROM daily_prices WHERE (symbol, trade_date) IN ({','.join(['(?,?)']*len(chunk))})"
        flat_args = [item for sub in chunk for item in sub]
        for vrow in c.execute(q_vol, flat_args).fetchall():
            daily_vols[(vrow[0], vrow[1])] = float(vrow[2] or 0.0)

    insert_records = []
    for r in rows:
        sym, dt = r[0], r[1]
        net_qty = int(r[2] or 0)
        net_cap = float(r[3] or 0.0)
        tot_deal_vol = float(r[4] or 0.0)
        
        inst_buy = float(r[5] or 0.0)
        inst_sell = float(r[6] or 0.0)
        inst_tot = inst_buy + inst_sell
        
        inst_pressure = (inst_buy / inst_tot) if inst_tot > 0 else 0.50
        market_vol = daily_vols.get((sym, dt), 0.0)
        deal_vol_pct = round((tot_deal_vol / market_vol), 4) if market_vol > 0 else 0.0
        smart_val = round(float(r[7] or 0.0), 2)
        has_t1 = int(r[8] or 0)
        has_dump = int(r[9] or 0)
        
        insert_records.append((
            sym, dt, net_qty, net_cap, deal_vol_pct, round(inst_pressure, 4),
            smart_val, has_t1, has_dump
        ))

    c.executemany("""
        INSERT OR REPLACE INTO daily_bulk_summary
        (symbol, deal_date, net_quantity, net_capital_flow, deal_volume_pct, institutional_buy_pressure, smart_money_net_val_cr, has_tier1_buyer, has_promoter_dump)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, insert_records)
    conn.commit()
    conn.close()
    return len(insert_records)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=15)
    args = parser.parse_args()

    print(f"\n{'='*65}")
    print(f"  NSE Bulk/Block Deals — Unified Institutional Pipeline")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*65}\n")

    conn = sqlite3.connect(DB_PATH)
    ensure_db_tables(conn)
    init_smart_deals_schema()

    missing_dates = get_missing_dates(conn, args.days)
    total_inserted = 0

    if missing_dates:
        print(f"[INFO] Found {len(missing_dates)} missing market days. Scraping from NSE...")
        start_dt = missing_dates[0]
        end_dt = min(missing_dates[-1], date.today())
        if start_dt >= end_dt:
            start_dt = end_dt - timedelta(days=1)
        start_date_str = start_dt.strftime("%d-%m-%Y")
        end_date_str = end_dt.strftime("%d-%m-%Y")
        
        print(f"[INFO] Fetching BULK deals ({start_date_str} to {end_date_str})...")
        bulk_df = None
        try:
            bulk_df = capital_market.bulk_deal_data(start_date_str, end_date_str)
        except Exception as e:
            print(f"  -> Range fetch notice: {e}, using 1M fallback...")
            try: bulk_df = capital_market.bulk_deal_data(period="1M")
            except Exception: pass
            
        if bulk_df is not None and not bulk_df.empty:
            inserted = parse_and_save(conn, bulk_df, "BULK")
            print(f"  -> BULK deals parsed & saved: {inserted}")
            total_inserted += inserted
            
        print(f"[INFO] Fetching BLOCK deals ({start_date_str} to {end_date_str})...")
        block_df = None
        try:
            block_df = capital_market.block_deals_data(start_date_str, end_date_str)
        except Exception as e:
            print(f"  -> Range fetch notice: {e}, using 1M fallback...")
            try: block_df = capital_market.block_deals_data(period="1M")
            except Exception: pass
            
        if block_df is not None and not block_df.empty:
            inserted = parse_and_save(conn, block_df, "BLOCK")
            print(f"  -> BLOCK deals parsed & saved: {inserted}")
            total_inserted += inserted

        # Mark checked dates
        cur = conn.cursor()
        for d in missing_dates:
            if d < date.today() or (d == date.today() and datetime.now().hour >= 17):
                d_str = d.strftime("%Y-%m-%d")
                deals_cnt = cur.execute("SELECT COUNT(*) FROM bulk_block_deals WHERE deal_date = ?", (d_str,)).fetchone()[0]
                cur.execute("INSERT OR REPLACE INTO deals_checked_dates (deal_date, deals_found) VALUES (?, ?)", (d_str, deals_cnt))
        conn.commit()
    else:
        print("[INFO] Raw deals up to date. Proceeding to institutional transformation...")

    conn.close()

    # ── Unified Transformation Step: Entity Resolution, Mirror Filter, ADV Normalization ──
    print("\n[INFO] Running Institutional Smart Money Analytics & Mirror Cancellation...")
    smart_count = process_smart_money_deals(days_back=max(args.days, 30))
    
    print("[INFO] Synchronizing Daily Bulk Summary Net Flows...")
    summary_count = sync_daily_bulk_summary(days_back=max(args.days, 30))
    
    print(f"\n{'='*65}")
    print(f"  Unified Pipeline Complete:")
    print(f"    - New raw deals inserted:      {total_inserted}")
    print(f"    - Smart money profiles synced: {smart_count}")
    print(f"    - Daily summary records updated:{summary_count}")
    print(f"{'='*65}\n")

if __name__ == "__main__":
    main()
