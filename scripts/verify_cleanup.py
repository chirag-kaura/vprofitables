import sqlite3

def verify():
    conn = sqlite3.connect("market_data_v2.db")
    c = conn.cursor()
    weekend_count = c.execute("SELECT COUNT(*) FROM daily_prices WHERE strftime('%w', trade_date) IN ('0', '6')").fetchone()[0]
    total_count = c.execute("SELECT COUNT(*) FROM daily_prices").fetchone()[0]
    print(f"Total rows remaining: {total_count:,}")
    print(f"Weekend rows remaining: {weekend_count:,}")
    conn.close()

if __name__ == "__main__":
    verify()
