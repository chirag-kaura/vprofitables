"""
scripts/precache_top_stocks.py
Pre-caches news intelligence and sentiment breakdowns for Top F&O stocks
so users experience 0ms loading time.
"""

import sys
import os
import time

sys.path.insert(0, os.path.abspath("."))

from core.sentiment_external import get_external_sentiment

TOP_FO_STOCKS = [
    ("TATASTEEL", "TATASTEEL.NS", "Tata Steel Ltd"),
    ("ONGC", "ONGC.NS", "Oil & Natural Gas Corp"),
    ("OIL", "OIL.NS", "Oil India Ltd"),
    ("INDIGO", "INDIGO.NS", "InterGlobe Aviation Ltd"),
    ("ASIANPAINT", "ASIANPAINT.NS", "Asian Paints Ltd"),
    ("RELIANCE", "RELIANCE.NS", "Reliance Industries Ltd"),
    ("HDFCBANK", "HDFCBANK.NS", "HDFC Bank Ltd"),
    ("ICICIBANK", "ICICIBANK.NS", "ICICI Bank Ltd"),
    ("INFY", "INFY.NS", "Infosys Ltd"),
    ("TCS", "TCS.NS", "Tata Consultancy Services Ltd"),
    ("SBIN", "SBIN.NS", "State Bank of India"),
    ("BHARTIARTL", "BHARTIARTL.NS", "Bharti Airtel Ltd"),
    ("ITC", "ITC.NS", "ITC Ltd"),
    ("LT", "LT.NS", "Larsen & Toubro Ltd"),
    ("AXISBANK", "AXISBANK.NS", "Axis Bank Ltd"),
    ("KOTAKBANK", "KOTAKBANK.NS", "Kotak Mahindra Bank Ltd"),
    ("HINDALCO", "HINDALCO.NS", "Hindalco Industries Ltd"),
    ("JSWSTEEL", "JSWSTEEL.NS", "JSW Steel Ltd"),
    ("MARUTI", "MARUTI.NS", "Maruti Suzuki India Ltd"),
    ("TATAMOTORS", "TATAMOTORS.NS", "Tata Motors Ltd")
]

def run_precache():
    print(f"Starting pre-cache for {len(TOP_FO_STOCKS)} top market movers...", flush=True)
    count = 0
    for sym, yf_sym, name in TOP_FO_STOCKS:
        try:
            print(f"[{count+1}/{len(TOP_FO_STOCKS)}] Pre-caching {sym}...", flush=True)
            res = get_external_sentiment(symbol=sym, yfinance_symbol=yf_sym, company_name=name, force_refresh=True)
            hl_count = len(res.get("all_headlines", []))
            print(f"   -> {sym}: {hl_count} headlines enriched & cached with WHAT HAPPENED & WHY IT MATTERS", flush=True)
            count += 1
        except Exception as e:
            print(f"   -> Error pre-caching {sym}: {e}", flush=True)
    print(f"Pre-caching complete! {count}/{len(TOP_FO_STOCKS)} stocks ready for sub-second loading.", flush=True)

if __name__ == "__main__":
    run_precache()
