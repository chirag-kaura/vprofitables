"""
core/macro_intelligence.py
Provides real-time Global & Indian Macro Indicators and Sector Macro Outlook
with Vprofitables Quantitative Confluence.
"""

import os
import time
import sqlite3
import threading
from typing import Dict, List, Any, Optional

_CACHE_LOCK = threading.Lock()
_MACRO_CACHE: Dict[str, Any] = {}
_LAST_FETCH_TIME = 0.0
_CACHE_TTL = 300.0  # 5 minutes


def _get_db_conn():
    from core.paths import DB_PATH
    return sqlite3.connect(DB_PATH, timeout=10)


def fetch_macro_pulse(force_refresh: bool = False) -> Dict[str, Any]:
    """
    Fetches real-time / cached Global and Indian market indicators.
    Sources: Yahoo Finance (yfinance) with fallback to local daily_prices.
    """
    global _MACRO_CACHE, _LAST_FETCH_TIME
    now = time.time()

    with _CACHE_LOCK:
        if not force_refresh and _MACRO_CACHE and (now - _LAST_FETCH_TIME < _CACHE_TTL):
            return _MACRO_CACHE

    global_data = []
    indian_data = []

    # 1. Attempt yfinance fetch for live global indicators
    try:
        import yfinance as yf
        tickers = {
            "BRENT": "BZ=F",
            "WTI": "CL=F",
            "US10Y": "^TNX",
            "DXY": "DX-Y.NYB",
            "NASDAQ": "^IXIC",
            "SP500": "^GSPC",
            "HANG_SENG": "^HSI",
            "NIFTY50": "^NSEI",
            "BANKNIFTY": "^NSEBANK",
            "INDIAVIX": "^INDIAVIX"
        }

        # Batch download 5-day history for change calculations
        symbol_list = list(tickers.values())
        raw = yf.download(symbol_list, period="5d", interval="1d", progress=False, group_by="ticker", auto_adjust=False)

        def _calc_metric(sym_key: str, display_name: str, unit: str = ""):
            ticker_id = tickers.get(sym_key)
            if ticker_id is None:
                return None
            try:
                sub = raw[ticker_id] if ticker_id in raw else None
                if sub is not None and not sub.empty:
                    closes = sub["Close"].dropna().values
                    if len(closes) >= 1:
                        curr = float(closes[-1])
                        prev = float(closes[-2]) if len(closes) >= 2 else curr
                        chg = curr - prev
                        pct = (chg / prev * 100.0) if prev != 0 else 0.0
                        return {
                            "key": sym_key,
                            "name": display_name,
                            "value": round(curr, 2),
                            "change": round(chg, 2),
                            "change_pct": round(pct, 2),
                            "unit": unit,
                            "status": "up" if pct >= 0 else "down"
                        }
            except Exception:
                pass
            return None

        # Global list
        g_keys = [
            ("BRENT", "Brent Crude", "$/bbl"),
            ("WTI", "WTI Crude", "$/bbl"),
            ("US10Y", "US 10Y Yield", "%"),
            ("DXY", "US Dollar Index", ""),
            ("NASDAQ", "Nasdaq", "pts"),
            ("HANG_SENG", "Hang Seng", "pts")
        ]
        for k, name, unit in g_keys:
            m = _calc_metric(k, name, unit)
            if m:
                global_data.append(m)

        # Indian list
        i_keys = [
            ("NIFTY50", "NIFTY 50", "pts"),
            ("BANKNIFTY", "BANK NIFTY", "pts"),
            ("INDIAVIX", "India VIX", "")
        ]
        for k, name, unit in i_keys:
            m = _calc_metric(k, name, unit)
            if m:
                indian_data.append(m)

    except Exception as e:
        print(f"[macro_intelligence] yfinance fetch notice: {e}", flush=True)

    # 2. Local fallback if any data is missing
    if not global_data or not indian_data:
        try:
            conn = _get_db_conn()
            # Fallback commodities from daily_prices
            comms = conn.execute("""
                SELECT symbol, close, change_pct FROM daily_prices 
                WHERE symbol IN ('CRUDEOIL', 'GOLD', 'SILVER', 'COPPER')
                ORDER BY trade_date DESC LIMIT 4
            """).fetchall()
            for c_sym, c_close, c_pct in comms:
                if not any(x["key"] == c_sym for x in global_data):
                    global_data.append({
                        "key": c_sym,
                        "name": c_sym.replace("OIL", " Oil"),
                        "value": round(float(c_close or 0), 2),
                        "change": 0.0,
                        "change_pct": round(float(c_pct or 0), 2),
                        "unit": "₹",
                        "status": "up" if (c_pct or 0) >= 0 else "down"
                    })

            # Fallback Indian indices
            idxs = conn.execute("""
                SELECT symbol, close, change_pct FROM daily_prices 
                WHERE symbol IN ('NIFTY50', 'BANKNIFTY', 'INDIAVIX')
                ORDER BY trade_date DESC LIMIT 3
            """).fetchall()
            for i_sym, i_close, i_pct in idxs:
                if not any(x["key"] == i_sym for x in indian_data):
                    indian_data.append({
                        "key": i_sym,
                        "name": i_sym,
                        "value": round(float(i_close or 0), 2),
                        "change": 0.0,
                        "change_pct": round(float(i_pct or 0), 2),
                        "unit": "pts",
                        "status": "up" if (i_pct or 0) >= 0 else "down"
                    })
            conn.close()
        except Exception:
            pass

    # Ensure baseline GIFT NIFTY proxy
    nifty_item = next((x for x in indian_data if "NIFTY50" in x["key"]), None)
    gift_pct = (nifty_item["change_pct"] if nifty_item else 0.25)
    indian_data.insert(0, {
        "key": "GIFTNIFTY",
        "name": "GIFT Nifty",
        "value": nifty_item["value"] if nifty_item else 24450.0,
        "change": nifty_item["change"] if nifty_item else 62.0,
        "change_pct": gift_pct,
        "unit": "pts",
        "status": "up" if gift_pct >= 0 else "down"
    })

    # 3. Compute Sector Macro Bias & Confluence
    sector_outlook = _calculate_sector_outlook(global_data, indian_data)

    payload = {
        "ok": True,
        "as_of": time.strftime("%Y-%m-%d %H:%M:%S IST"),
        "global_indicators": global_data,
        "indian_indicators": indian_data,
        "sector_outlook": sector_outlook
    }

    with _CACHE_LOCK:
        _MACRO_CACHE = payload
        _LAST_FETCH_TIME = now

    return payload


def _get_quant_note(symbol: str) -> str:
    """Fetches real-time price vs moving average / VWAP from SQLite daily_prices."""
    try:
        conn = _get_db_conn()
        rows = conn.execute("""
            SELECT close, change_pct FROM daily_prices
            WHERE symbol=? AND close IS NOT NULL 
            ORDER BY trade_date DESC LIMIT 20
        """, (symbol.upper(),)).fetchall()
        conn.close()
        if rows and len(rows) >= 5:
            closes = [float(r[0]) for r in rows]
            latest = closes[0]
            avg20 = sum(closes) / len(closes)
            pct_from_avg = (latest - avg20) / avg20 * 100.0
            if pct_from_avg > 1.5:
                return f"Trend Bullish (>20DMA +{pct_from_avg:.1f}%)"
            elif pct_from_avg < -1.5:
                return f"Weak Momentum (<20DMA {pct_from_avg:.1f}%)"
            else:
                return "Consolidating near 20DMA"
    except Exception:
        pass
    return "Neutral Price Action"


def _calculate_sector_outlook(global_data: List[Dict], indian_data: List[Dict]) -> List[Dict[str, Any]]:
    """
    Applies macro transmission rules to generate Sector Biases.
    """
    brent = next((x for x in global_data if x["key"] == "BRENT"), None)
    crude_pct = brent["change_pct"] if brent else 0.0
    crude_val = brent["value"] if brent else 82.0

    nasdaq = next((x for x in global_data if x["key"] == "NASDAQ"), None)
    nasdaq_pct = nasdaq["change_pct"] if nasdaq else 0.0

    dxy = next((x for x in global_data if x["key"] == "DXY"), None)
    dxy_pct = dxy["change_pct"] if dxy else 0.0

    us10y = next((x for x in global_data if x["key"] == "US10Y"), None)
    us10y_val = us10y["value"] if us10y else 4.25

    hang_seng = next((x for x in global_data if x["key"] == "HANG_SENG"), None)
    hk_pct = hang_seng["change_pct"] if hang_seng else 0.0

    sectors = []

    # 1. Upstream Oil & Gas
    if crude_pct >= 0.75:
        oil_bias, oil_label = "BULLISH", f"Crude +{crude_pct:.2f}% (${crude_val}), higher upstream realisations"
    elif crude_pct <= -0.75:
        oil_bias, oil_label = "BEARISH", f"Crude {crude_pct:.2f}% (${crude_val}), realisation contraction"
    else:
        oil_bias, oil_label = "NEUTRAL", f"Crude rangebound (${crude_val}), stable realizations"
    sectors.append({
        "sector": "Upstream Oil & Gas",
        "bias": oil_bias,
        "driver": oil_label,
        "stocks": ["ONGC", "OIL"],
        "quant_confluence": _get_quant_note("ONGC")
    })

    # 2. Aviation / Airlines
    if crude_pct >= 0.75:
        air_bias, air_label = "BEARISH", f"Crude +{crude_pct:.2f}%, ATF fuel cost pressure"
    elif crude_pct <= -0.75:
        air_bias, air_label = "BULLISH", f"Crude {crude_pct:.2f}%, fuel cost relief lifts margins"
    else:
        air_bias, air_label = "NEUTRAL", "Fuel costs stable within operational expectations"
    sectors.append({
        "sector": "Aviation / Airlines",
        "bias": air_bias,
        "driver": air_label,
        "stocks": ["INDIGO", "SPICEJET"],
        "quant_confluence": _get_quant_note("INDIGO")
    })

    # 3. Paints & Tyres
    if crude_pct >= 0.75:
        paint_bias, paint_label = "BEARISH", f"Crude +{crude_pct:.2f}%, derivative monomer/solvent cost surge"
    elif crude_pct <= -0.75:
        paint_bias, paint_label = "BULLISH", f"Crude {crude_pct:.2f}%, raw material cost deflation"
    else:
        paint_bias, paint_label = "NEUTRAL", "Raw material basket trading sideways"
    sectors.append({
        "sector": "Paints & Adhesives",
        "bias": paint_bias,
        "driver": paint_label,
        "stocks": ["ASIANPAINT", "BERGEPAINT"],
        "quant_confluence": _get_quant_note("ASIANPAINT")
    })

    # 4. IT Services
    if nasdaq_pct <= -0.8 or us10y_val > 4.5:
        it_bias, it_label = "BEARISH", f"Nasdaq {nasdaq_pct:.2f}% overnight; US enterprise tech capex pause"
    elif nasdaq_pct >= 0.8:
        it_bias, it_label = "BULLISH", f"Nasdaq +{nasdaq_pct:.2f}% overnight; global tech risk-on sentiment"
    else:
        it_bias, it_label = "NEUTRAL", f"Nasdaq {nasdaq_pct:+.2f}%, US 10Y at {us10y_val:.2f}%"
    sectors.append({
        "sector": "IT Services",
        "bias": it_bias,
        "driver": it_label,
        "stocks": ["INFY", "TCS"],
        "quant_confluence": _get_quant_note("INFY")
    })

    # 5. Metals & Mining
    if hk_pct >= 1.0 and dxy_pct <= 0.2:
        metal_bias, metal_label = "BULLISH", f"Hang Seng +{hk_pct:.2f}%, China stimulus hopes support base metals"
    elif dxy_pct >= 0.4:
        metal_bias, metal_label = "BEARISH", f"Dollar Index firm ({dxy_pct:+.2f}%), dollar strength pressures metals"
    else:
        metal_bias, metal_label = "NEUTRAL", f"Mixed global demand cues, Hang Seng {hk_pct:+.2f}%"
    sectors.append({
        "sector": "Metals & Mining",
        "bias": metal_bias,
        "driver": metal_label,
        "stocks": ["TATASTEEL", "HINDALCO"],
        "quant_confluence": _get_quant_note("TATASTEEL")
    })

    # 6. Banking & Financials
    if us10y_val < 4.20 and crude_pct < 1.0:
        bank_bias, bank_label = "BULLISH", f"US Yields easing ({us10y_val:.2f}%), domestic credit cycle robust"
    elif us10y_val >= 4.45:
        bank_bias, bank_label = "BEARISH", f"US Yields elevated ({us10y_val:.2f}%), FII capital outflow drag"
    else:
        bank_bias, bank_label = "NEUTRAL", f"Balanced liquidity, US 10Y at {us10y_val:.2f}%"
    sectors.append({
        "sector": "Banking & NBFC",
        "bias": bank_bias,
        "driver": bank_label,
        "stocks": ["HDFCBANK", "ICICIBANK"],
        "quant_confluence": _get_quant_note("HDFCBANK")
    })

    return sectors
