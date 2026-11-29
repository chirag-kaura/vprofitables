"""
core/v2_quant_signals.py — Weapons #2 & #3:
  • Weapon #3: Global Cross-Asset & Causal Lead-Lag Contagion Engine
               (^TNX US 10Y, DXY, USD/INR, ^SOX Semis->IT, XLV Healthcare->Pharma, CL=F Crude)
  • Weapon #2: Mechanical & Forced Institutional Flow Calendars
               (NSE Official F&O Ban List MWPL > 95%, 1st-10th Monthly SIP Wave, Quarter-End Rebalance)

Strictly zero-lookahead: every global cross-asset feature uses T-1 (prior trading session)
values when evaluating date T in both live scanning and historical backtesting.
"""

import io
import sqlite3
from datetime import datetime, date, timedelta
from typing import Dict, Any, List, Optional, Set, Tuple
import requests


GLOBAL_MACRO_TICKERS = {
    "US10Y": "^TNX",
    "DXY": "DX-Y.NYB",
    "USDINR": "INR=X",
    "SOX": "^SOX",
    "XLV": "XLV",
    "CRUDE": "CL=F",
}

NSE_BAN_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/csv,text/plain,*/*",
    "Referer": "https://www.nseindia.com/",
}


def ensure_quant_signal_tables(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS global_macro_daily (
            symbol TEXT NOT NULL,
            trade_date TEXT NOT NULL,
            close REAL NOT NULL,
            ret_1d_pct REAL,
            ret_5d_pct REAL,
            fetched_at TEXT NOT NULL,
            PRIMARY KEY (symbol, trade_date)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fno_ban_list (
            trade_date TEXT NOT NULL,
            symbol TEXT NOT NULL,
            source TEXT DEFAULT 'NSE_SECBAN',
            fetched_at TEXT NOT NULL,
            PRIMARY KEY (trade_date, symbol)
        )
    """)
    conn.commit()


def sync_global_macro_history(db_path: str = "market_data_v2.db", period: str = "3y") -> Dict[str, Any]:
    """Downloads 3Y daily history for global lead-lag tickers via yfinance into global_macro_daily."""
    try:
        import yfinance as yf
        tickers = list(GLOBAL_MACRO_TICKERS.values())
        df = yf.download(tickers, period=period, interval="1d", progress=False, threads=True)
        closes = df["Close"] if "Close" in df else df
        conn = sqlite3.connect(db_path)
        ensure_quant_signal_tables(conn)
        now_iso = datetime.now().isoformat(timespec="seconds")
        rows_to_insert = []
        counts = {}
        for alias, yf_sym in GLOBAL_MACRO_TICKERS.items():
            try:
                ser = closes[yf_sym].dropna()
            except Exception:
                continue
            vals = [(str(idx)[:10], float(val)) for idx, val in ser.items()]
            counts[alias] = len(vals)
            for i, (dt_s, c_val) in enumerate(vals):
                r1 = ((c_val - vals[i - 1][1]) / vals[i - 1][1] * 100.0) if i >= 1 and vals[i - 1][1] > 0 else 0.0
                r5 = ((c_val - vals[i - 5][1]) / vals[i - 5][1] * 100.0) if i >= 5 and vals[i - 5][1] > 0 else 0.0
                rows_to_insert.append((alias, dt_s, round(c_val, 4), round(r1, 3), round(r5, 3), now_iso))

        conn.executemany(
            """
            INSERT OR REPLACE INTO global_macro_daily
            (symbol, trade_date, close, ret_1d_pct, ret_5d_pct, fetched_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            rows_to_insert,
        )
        conn.commit()
        conn.close()
        return {"ok": True, "rows_written": len(rows_to_insert), "tickers": counts}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def sync_nse_fno_ban_list(db_path: str = "market_data_v2.db") -> Dict[str, Any]:
    """Fetches NSE's official daily F&O Securities in Ban Period (MWPL > 95%) CSV."""
    url = "https://nsearchives.nseindia.com/content/fo/fo_secban.csv"
    try:
        r = requests.get(url, headers=NSE_BAN_HEADERS, timeout=15)
        r.raise_for_status()
        lines = [ln.strip() for ln in r.text.splitlines() if ln.strip()]
        trade_dt = date.today().isoformat()
        symbols: List[str] = []
        for ln in lines:
            low = ln.lower()
            if "securities in ban period" in low:
                # Try parsing date like "27-NOV-2026"
                for token in ln.replace(":", " ").replace(",", " ").split():
                    for fmt in ("%d-%b-%Y", "%d-%B-%Y", "%Y-%m-%d"):
                        try:
                            trade_dt = datetime.strptime(token.strip(), fmt).strftime("%Y-%m-%d")
                        except Exception:
                            pass
                continue
            parts = [p.strip().upper() for p in ln.split(",") if p.strip()]
            if len(parts) >= 2 and parts[0].isdigit():
                symbols.append(parts[1])
            elif len(parts) == 1 and parts[0].isalnum() and len(parts[0]) >= 2 and not parts[0].isdigit():
                symbols.append(parts[0])

        conn = sqlite3.connect(db_path)
        ensure_quant_signal_tables(conn)
        now_iso = datetime.now().isoformat(timespec="seconds")
        for sym in symbols:
            conn.execute(
                "INSERT OR REPLACE INTO fno_ban_list (trade_date, symbol, source, fetched_at) VALUES (?, ?, 'NSE_SECBAN', ?)",
                (trade_dt, sym, now_iso),
            )
        conn.commit()
        conn.close()
        return {"ok": True, "trade_date": trade_dt, "banned_count": len(symbols), "symbols": symbols}
    except Exception as e:
        return {"ok": False, "error": str(e)}


class QuantSignalCache:
    """
    Fast in-memory zero-lookahead lookup for Global Cross-Asset Lead-Lag (#3)
    and Mechanical Institutional Flow Calendars (#2), shared by both live scans
    and historical day-by-day backtesting.
    """

    def __init__(self, conn: sqlite3.Connection):
        ensure_quant_signal_tables(conn)
        self.macro_series: Dict[str, List[Tuple[str, float, float]]] = {}
        try:
            for r in conn.execute(
                "SELECT symbol, trade_date, close, COALESCE(ret_5d_pct, 0.0) FROM global_macro_daily ORDER BY symbol, trade_date ASC"
            ).fetchall():
                self.macro_series.setdefault(r[0], []).append((str(r[1]), float(r[2]), float(r[3])))
        except Exception:
            pass

        # Map date -> set of banned F&O symbols; also keep latest date set
        self.ban_by_date: Dict[str, Set[str]] = {}
        self.latest_ban_date: Optional[str] = None
        try:
            for r in conn.execute("SELECT trade_date, symbol FROM fno_ban_list ORDER BY trade_date ASC").fetchall():
                dt_s = str(r[0])
                self.ban_by_date.setdefault(dt_s, set()).add(str(r[1]).upper())
                self.latest_ban_date = dt_s
        except Exception:
            pass

    def _latest_lagged_5d(self, alias: str, as_of_date: str) -> Tuple[Optional[float], float]:
        """Returns (close, ret_5d_pct) strictly BEFORE as_of_date (T-1 zero-lookahead)."""
        arr = self.macro_series.get(alias)
        if not arr:
            return None, 0.0
        # Binary search for strictly < as_of_date
        lo, hi = 0, len(arr) - 1
        ans = -1
        while lo <= hi:
            mid = (lo + hi) // 2
            if arr[mid][0] < as_of_date:
                ans = mid
                lo = mid + 1
            else:
                hi = mid - 1
        if ans < 0:
            return None, 0.0
        return arr[ans][1], arr[ans][2]

    def get_global_lead_lag(self, as_of_date: str, sector: str) -> Dict[str, Any]:
        """
        Computes a normalized [-1.0, +1.0] causal lead-lag score for a sector on `as_of_date`
        using strictly T-1 global cross-asset moves.
        """
        _, r5_us10y = self._latest_lagged_5d("US10Y", as_of_date)
        _, r5_dxy = self._latest_lagged_5d("DXY", as_of_date)
        _, r5_usdinr = self._latest_lagged_5d("USDINR", as_of_date)
        _, r5_sox = self._latest_lagged_5d("SOX", as_of_date)
        _, r5_xlv = self._latest_lagged_5d("XLV", as_of_date)
        _, r5_crude = self._latest_lagged_5d("CRUDE", as_of_date)

        sec_l = (sector or "").lower()
        score = 0.0
        notes: List[str] = []

        # Macro EM FII flow gravity: spiking DXY (> +1.5%) or US10Y (> +4%) is a headwind
        if r5_dxy > 1.2:
            score -= 0.25
            notes.append(f"DXY +{r5_dxy:.1f}% (EM headwind)")
        elif r5_dxy < -1.0:
            score += 0.25
            notes.append(f"DXY {r5_dxy:.1f}% (EM tailwind)")

        if r5_us10y > 4.0:
            score -= 0.20
            notes.append(f"US 10Y +{r5_us10y:.1f}% (rate pressure)")
        elif r5_us10y < -3.0:
            score += 0.20
            notes.append(f"US 10Y {r5_us10y:.1f}% (rate relief)")

        # Sector-specific causal lead-lag
        if any(k in sec_l for k in ("it", "technology", "software")):
            if r5_sox > 1.5:
                score += 0.45
                notes.append(f"US SOX +{r5_sox:.1f}% IT lead")
            elif r5_sox < -2.0:
                score -= 0.45
                notes.append(f"US SOX {r5_sox:.1f}% IT drag")
            if r5_usdinr > 0.35:
                score += 0.15
                notes.append("INR depreciation exporter tailwind")
        elif any(k in sec_l for k in ("pharma", "health")):
            if r5_xlv > 1.0:
                score += 0.40
                notes.append(f"US XLV +{r5_xlv:.1f}% Pharma lead")
            elif r5_xlv < -1.5:
                score -= 0.35
                notes.append(f"US XLV {r5_xlv:.1f}% Pharma drag")
        elif any(k in sec_l for k in ("oil", "gas", "energy", "power")):
            if r5_crude > 3.0:
                score += 0.25
                notes.append(f"Crude +{r5_crude:.1f}% upstream tailwind")
            elif r5_crude < -4.0:
                score -= 0.20
        elif any(k in sec_l for k in ("auto", "chemical", "paint", "aviation")):
            if r5_crude > 4.5:
                score -= 0.30
                notes.append(f"Crude +{r5_crude:.1f}% margin headwind")
            elif r5_crude < -3.5:
                score += 0.25
                notes.append(f"Crude {r5_crude:.1f}% margin relief")

        score = round(max(-1.0, min(1.0, score)), 3)
        return {
            "score": score,
            "summary": " · ".join(notes[:2]) if notes else "Global cross-asset neutral",
            "us10y_5d": r5_us10y,
            "dxy_5d": r5_dxy,
            "sox_5d": r5_sox,
            "xlv_5d": r5_xlv,
            "crude_5d": r5_crude,
        }

    def get_mechanical_flow_context(self, as_of_date: str, symbol: str) -> Dict[str, Any]:
        """
        Checks NSE F&O Ban List (MWPL > 95%), Monthly Indian Mutual Fund SIP Wave (1st-10th),
        and Quarterly Window-Dressing / Tax-Loss Harvesting periods.
        """
        sym = symbol.upper().strip()
        try:
            dt = datetime.strptime(as_of_date[:10], "%Y-%m-%d").date()
        except Exception:
            dt = date.today()

        # Check F&O ban on exact date or latest available ban date if within 3 days
        ban_set = self.ban_by_date.get(as_of_date[:10])
        if ban_set is None and self.latest_ban_date:
            try:
                ldt = datetime.strptime(self.latest_ban_date, "%Y-%m-%d").date()
                if abs((dt - ldt).days) <= 3:
                    ban_set = self.ban_by_date.get(self.latest_ban_date, set())
            except Exception:
                ban_set = set()
        in_fno_ban = sym in (ban_set or set())

        # Monthly Mutual Fund SIP liquidity deployment wave (~₹25,000+ Cr between 1st & 10th)
        is_sip_wave = 1 <= dt.day <= 10

        # Fiscal/Calendar Year-End Window Dressing & Tax-Loss Harvesting
        is_window_dressing = (dt.month == 3 and dt.day >= 15) or (dt.month == 12 and dt.day >= 15)

        tags = []
        if in_fno_ban:
            tags.append("NSE F&O Ban (MWPL > 95%)")
        if is_sip_wave:
            tags.append("Monthly MF SIP Inflow Window (1st–10th)")
        if is_window_dressing:
            tags.append("Quarter-End Institutional Rebalance Window")

        return {
            "in_fno_ban": in_fno_ban,
            "is_sip_wave": is_sip_wave,
            "is_window_dressing": is_window_dressing,
            "tags": tags,
        }


if __name__ == "__main__":
    import json
    print("Syncing Global Macro Lead-Lag...")
    g_res = sync_global_macro_history()
    print(json.dumps(g_res, indent=2))
    print("Syncing NSE F&O Ban List...")
    b_res = sync_nse_fno_ban_list()
    print(json.dumps(b_res, indent=2))
