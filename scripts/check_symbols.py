import sqlite3
import pandas as pd
import numpy as np

def run():
    conn = sqlite3.connect('market_data_v2.db')
    query = """
    SELECT symbol, count(*) as bars
    FROM daily_prices
    WHERE trade_date >= '2020-01-01'
    GROUP BY symbol
    HAVING count(*) >= 1500
    ORDER BY bars DESC
    """
    df = pd.read_sql_query(query, conn)
    print(f"Total symbols with >= 1500 daily bars (2020-2026): {len(df)}")
    print(df.head(25))
    conn.close()

if __name__ == '__main__':
    run()
