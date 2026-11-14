import sqlite3
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.scheduler import _get_holidays

def clean_database_ghost_rows(dry_run: bool = True):
    conn = sqlite3.connect("market_data_v2.db")
    c = conn.cursor()

    print("=" * 65)
    print(f"  VPROFITABLES GHOST & WEEKEND ROW CLEANUP (DRY_RUN={dry_run})")
    print("=" * 65)

    # 1. Weekend Rows (Saturday=6, Sunday=0)
    weekend_query = """
        SELECT COUNT(*) FROM daily_prices 
        WHERE strftime('%w', trade_date) IN ('0', '6')
    """
    weekend_count = c.execute(weekend_query).fetchone()[0]
    print(f"\n[STEP 1] Weekend rows detected: {weekend_count:,}")

    # 2. Official NSE Holiday Rows
    holidays = _get_holidays()
    holiday_dates = [h.isoformat() for h in holidays]
    c.execute("CREATE TEMP TABLE temp_holidays (h_date TEXT PRIMARY KEY)")
    c.executemany("INSERT OR IGNORE INTO temp_holidays VALUES (?)", [(d,) for d in holiday_dates])
    
    holiday_count = c.execute("""
        SELECT COUNT(*) FROM daily_prices p 
        JOIN temp_holidays h ON p.trade_date = h.h_date
    """).fetchone()[0]
    print(f"[STEP 2] Official NSE Holiday rows detected: {holiday_count:,}")

    # 3. Identical Consecutive Rows (Ghost Weekend / Holiday Duplicate Copies)
    # Using window function to find exact copies where all prices and volume are identical
    find_ghosts_query = """
        WITH Ranked AS (
            SELECT 
                symbol, trade_date, open, high, low, close, volume,
                LAG(open) OVER (PARTITION BY symbol ORDER BY trade_date) as prev_open,
                LAG(high) OVER (PARTITION BY symbol ORDER BY trade_date) as prev_high,
                LAG(low) OVER (PARTITION BY symbol ORDER BY trade_date) as prev_low,
                LAG(close) OVER (PARTITION BY symbol ORDER BY trade_date) as prev_close,
                LAG(volume) OVER (PARTITION BY symbol ORDER BY trade_date) as prev_volume
            FROM daily_prices
        )
        SELECT symbol, trade_date 
        FROM Ranked
        WHERE open = prev_open AND high = prev_high AND low = prev_low AND close = prev_close 
          AND volume = prev_volume AND volume > 0
    """
    ghost_keys = c.execute(find_ghosts_query).fetchall()
    print(f"[STEP 3] Exact identical consecutive rows (Ghost duplicates): {len(ghost_keys):,}")

    if not dry_run:
        print("\n[ACTION] Executing Deletions...")
        # A. Delete Weekend rows
        del_weekend = c.execute("DELETE FROM daily_prices WHERE strftime('%w', trade_date) IN ('0', '6')").rowcount
        print(f"  -> Deleted {del_weekend:,} weekend rows.")

        # B. Delete Official NSE Holiday rows
        del_holidays = c.execute("DELETE FROM daily_prices WHERE trade_date IN (SELECT h_date FROM temp_holidays)").rowcount
        print(f"  -> Deleted {del_holidays:,} holiday rows.")

        # C. Delete remaining Ghost duplicates using composite key (symbol, trade_date)
        if ghost_keys:
            # We can create a temp table to hold ghost keys and delete via join
            c.execute("CREATE TEMP TABLE temp_ghosts (sym TEXT, dt TEXT, PRIMARY KEY(sym, dt))")
            c.executemany("INSERT OR IGNORE INTO temp_ghosts VALUES (?, ?)", ghost_keys)
            
            del_ghosts = c.execute("""
                DELETE FROM daily_prices 
                WHERE (symbol, trade_date) IN (SELECT sym, dt FROM temp_ghosts)
            """).rowcount
            print(f"  -> Deleted {del_ghosts:,} identical ghost duplicate rows.")

        conn.commit()
        print("\n[OPTIMIZE] Running VACUUM and ANALYZE on market_data_v2.db...")
        conn.execute("VACUUM")
        conn.execute("ANALYZE")
        print("[SUCCESS] Cleanup complete and database vacuumed!")
    else:
        print("\n[DRY RUN COMPLETE] Run with --execute to perform permanent database cleanup.")

    conn.close()

if __name__ == "__main__":
    is_live = "--execute" in sys.argv
    clean_database_ghost_rows(dry_run=not is_live)
