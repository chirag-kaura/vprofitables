import sqlite3
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.scheduler import _get_holidays

def fast_audit():
    conn = sqlite3.connect("market_data_v2.db")
    c = conn.cursor()

    total_rows = c.execute("SELECT COUNT(*) FROM daily_prices").fetchone()[0]
    print(f"Total rows in daily_prices: {total_rows:,}")

    # 1. Weekend check
    weekend_rows = c.execute("""
        SELECT strftime('%w', trade_date) as dow, COUNT(*) 
        FROM daily_prices 
        WHERE strftime('%w', trade_date) IN ('0', '6')
        GROUP BY dow
    """).fetchall()
    print("\n[AUDIT 1] Weekend rows found (0=Sunday, 6=Saturday):")
    total_weekend = 0
    for dow, count in weekend_rows:
        day_name = "Sunday" if dow == '0' else "Saturday"
        print(f"  - {day_name} (dow={dow}): {count:,} rows")
        total_weekend += count
    if total_weekend == 0:
        print("  None found!")

    # 2. NSE Holiday check
    holidays = _get_holidays()
    print(f"\n[AUDIT 2] Checking against {len(holidays)} official NSE holidays from data/holidays.csv...")
    holiday_dates = [h.isoformat() for h in holidays]
    
    # Check in temp table or direct IN
    c.execute("CREATE TEMP TABLE temp_holidays (h_date TEXT PRIMARY KEY)")
    c.executemany("INSERT OR IGNORE INTO temp_holidays VALUES (?)", [(d,) for d in holiday_dates])
    holiday_rows = c.execute("""
        SELECT COUNT(*) FROM daily_prices p 
        JOIN temp_holidays h ON p.trade_date = h.h_date
    """).fetchone()[0]
    print(f"  - Total rows printed on official NSE holidays: {holiday_rows:,}")

    # 3. Fast Window Duplicate check using LAG()
    print("\n[AUDIT 3] Fast LAG() scan for identical consecutive OHLCV (Ghost duplicates)...")
    lag_query = """
        WITH Ranked AS (
            SELECT 
                symbol, trade_date, open, high, low, close, volume,
                LAG(trade_date) OVER (PARTITION BY symbol ORDER BY trade_date) as prev_date,
                LAG(open) OVER (PARTITION BY symbol ORDER BY trade_date) as prev_open,
                LAG(high) OVER (PARTITION BY symbol ORDER BY trade_date) as prev_high,
                LAG(low) OVER (PARTITION BY symbol ORDER BY trade_date) as prev_low,
                LAG(close) OVER (PARTITION BY symbol ORDER BY trade_date) as prev_close,
                LAG(volume) OVER (PARTITION BY symbol ORDER BY trade_date) as prev_volume
            FROM daily_prices
        )
        SELECT COUNT(*) 
        FROM Ranked
        WHERE open = prev_open AND high = prev_high AND low = prev_low AND close = prev_close 
          AND volume = prev_volume AND volume > 0
    """
    ghost_count = c.execute(lag_query).fetchone()[0]
    print(f"  - Exact identical consecutive rows (all OHLCV matching previous bar with vol > 0): {ghost_count:,}")

    # Sample rows
    sample_lag = """
        WITH Ranked AS (
            SELECT 
                symbol, trade_date, open, high, low, close, volume,
                LAG(trade_date) OVER (PARTITION BY symbol ORDER BY trade_date) as prev_date,
                LAG(open) OVER (PARTITION BY symbol ORDER BY trade_date) as prev_open,
                LAG(high) OVER (PARTITION BY symbol ORDER BY trade_date) as prev_high,
                LAG(low) OVER (PARTITION BY symbol ORDER BY trade_date) as prev_low,
                LAG(close) OVER (PARTITION BY symbol ORDER BY trade_date) as prev_close,
                LAG(volume) OVER (PARTITION BY symbol ORDER BY trade_date) as prev_volume
            FROM daily_prices
        )
        SELECT symbol, prev_date, trade_date, close, volume
        FROM Ranked
        WHERE open = prev_open AND high = prev_high AND low = prev_low AND close = prev_close 
          AND volume = prev_volume AND volume > 0
        LIMIT 5
    """
    samples = c.execute(sample_lag).fetchall()
    print("  - Samples:")
    for s in samples:
        print(f"    Symbol: {s[0]} | PrevDate: {s[1]} | CurrDate: {s[2]} | Close: {s[3]} | Volume: {s[4]}")

    conn.close()

if __name__ == "__main__":
    fast_audit()
