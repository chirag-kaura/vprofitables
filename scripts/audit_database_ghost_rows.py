import sqlite3
from datetime import date
import os
import sys

# Add project root
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from core.scheduler import _get_holidays

def audit_database():
    conn = sqlite3.connect("market_data_v2.db")
    c = conn.cursor()

    total_rows = c.execute("SELECT COUNT(*) FROM daily_prices").fetchone()[0]
    print(f"Total rows in daily_prices: {total_rows:,}")

    # 1. Check Weekend Rows (Saturday=6, Sunday=0 in strftime %w)
    weekend_query = """
        SELECT strftime('%w', trade_date) as dow, COUNT(*) 
        FROM daily_prices 
        WHERE strftime('%w', trade_date) IN ('0', '6')
        GROUP BY dow
    """
    weekend_rows = c.execute(weekend_query).fetchall()
    print("\n[AUDIT 1] Weekend rows found (0=Sunday, 6=Saturday):")
    total_weekend = 0
    for dow, count in weekend_rows:
        day_name = "Sunday" if dow == '0' else "Saturday"
        print(f"  - {day_name} (dow={dow}): {count:,} rows")
        total_weekend += count
    if total_weekend == 0:
        print("  None found!")

    # 2. Check NSE Official Holiday Rows
    holidays = _get_holidays()
    print(f"\n[AUDIT 2] Checking against {len(holidays)} official NSE holidays from data/holidays.csv...")
    holiday_dates = [h.isoformat() for h in holidays]
    
    # Batch query in chunks
    holiday_rows = 0
    if holiday_dates:
        placeholders = ",".join(["?"] * len(holiday_dates))
        q = f"SELECT COUNT(*) FROM daily_prices WHERE trade_date IN ({placeholders})"
        holiday_rows = c.execute(q, holiday_dates).fetchone()[0]
    print(f"  - Total rows printed on official NSE holidays: {holiday_rows:,}")

    # 3. Check Ghost/Duplicate Rows: Consecutive dates with EXACT same Open, High, Low, Close, Volume
    print("\n[AUDIT 3] Checking identical consecutive OHLCV (Ghost weekend copies)...")
    ghost_query = """
        SELECT COUNT(*)
        FROM daily_prices p1
        JOIN daily_prices p2 ON p1.symbol = p2.symbol 
            AND julianday(p2.trade_date) - julianday(p1.trade_date) BETWEEN 1 AND 3
            AND p1.open = p2.open AND p1.high = p2.high AND p1.low = p2.low 
            AND p1.close = p2.close AND p1.volume = p2.volume
            AND p1.volume > 0
    """
    ghost_count = c.execute(ghost_query).fetchone()[0]
    print(f"  - Identical consecutive trading rows with non-zero volume: {ghost_count:,}")

    # Sample ghost rows
    sample_q = """
        SELECT p1.symbol, p1.trade_date, p2.trade_date, p1.close, p1.volume
        FROM daily_prices p1
        JOIN daily_prices p2 ON p1.symbol = p2.symbol 
            AND julianday(p2.trade_date) - julianday(p1.trade_date) BETWEEN 1 AND 3
            AND p1.open = p2.open AND p1.high = p2.high AND p1.low = p2.low 
            AND p1.close = p2.close AND p1.volume = p2.volume
            AND p1.volume > 0
        LIMIT 5
    """
    samples = c.execute(sample_q).fetchall()
    print("  - Samples:")
    for s in samples:
        print(f"    Symbol: {s[0]} | Date1: {s[1]} | Date2: {s[2]} | Close: {s[3]} | Vol: {s[4]}")

    conn.close()

if __name__ == "__main__":
    audit_database()
