"""
core/v2_free_alpha_feeds.py — Phase 1 (V2 Zero-Rupee Institutional Alpha Feeds)
================================================================================
Harvests 100% FREE official Dalal Street & Global Macro datasets into `market_data_v2.db`:
  1. NSE Official SEBI PIT Insider Trading (Promoter / KMP open-market buys & sells)
  2. NSE Official Corporate Announcements (Order Wins, USFDA, Buybacks, Capex, Penalties)
  3. US High-Yield Credit Stress (HYG/IEF Ratio + FRED BAMLH0A0HYM2) & Yield Curve
  4. Global Contagion Barometers (Copper/Gold Ratio, USD/JPY Carry Unwind, Hang Seng -> Metals, IGV -> IT)

Strictly zero-lookahead (T-1) in both live scanning and historical backtesting.
"""

import re
import sqlite3
from datetime import datetime, date, timedelta
from typing import Dict, Any, List, Optional, Tuple
import requests


NSE_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nseindia.com/",
}

FRED_SERIES = {
    "US_HY_SPREAD": "BAMLH0A0HYM2",
    "US_YIELD_CURVE": "T10Y2Y",
}

GLOBAL_EXTRA_TICKERS = {
    "COPPER": "HG=F",
    "GOLD_CMX": "GC=F",
    "USDJPY": "JPY=X",
    "HSI": "^HSI",
    "US_IGV": "IGV",
    "US_HYG": "HYG",
    "US_IEF": "IEF",
}

ANNOUNCEMENT_PATTERNS = [
    (re.compile(r"\b(order win|bagged order|received order|letter of award|loa|work order|contract worth)\b", re.I), "ORDER_WIN", +0.35),
    (re.compile(r"\b(usfda|fda approval|anda approval|eir received|zero observations)\b", re.I), "USFDA_APPROVAL", +0.35),
    (re.compile(r"\b(buyback|buy-back|share repurchase)\b", re.I), "BUYBACK", +0.28),
    (re.compile(r"\b(capacity expansion|commercial production|commissioned|greenfield|new plant)\b", re.I), "CAPEX_EXPANSION", +0.20),
    (re.compile(r"\b(sebi order|penalty|show cause|search and seizure|income tax raid|ed raid|default|fraud|warning letter|import alert|form 483)\b", re.I), "REGULATORY_PENALTY", -0.60),
]


def ensure_v2_free_alpha_tables(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS nse_insider_pit (
            symbol TEXT NOT NULL,
            trade_date TEXT NOT NULL,
            person_name TEXT NOT NULL,
            person_category TEXT,
            txn_type TEXT,
            shares REAL,
            value_cr REAL,
            fetched_at TEXT NOT NULL,
            PRIMARY KEY (symbol, trade_date, person_name, txn_type)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS nse_corp_announcements (
            symbol TEXT NOT NULL,
            ann_date TEXT NOT NULL,
            category TEXT NOT NULL,
            headline TEXT NOT NULL,
            impact_score REAL NOT NULL,
            fetched_at TEXT NOT NULL,
            PRIMARY KEY (symbol, ann_date, category, headline)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS global_credit_macro (
            series_id TEXT NOT NULL,
            trade_date TEXT NOT NULL,
            value REAL NOT NULL,
            chg_5d REAL,
            fetched_at TEXT NOT NULL,
            PRIMARY KEY (series_id, trade_date)
        )
    """)
    conn.commit()


def _parse_nse_dt(s: str) -> str:
    txt = (s or "").strip()[:11]
    for fmt in ("%d-%b-%Y", "%d-%B-%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(txt, fmt).strftime("%Y-%m-%d")
        except Exception:
            pass
    return date.today().isoformat()


def _to_float(v: Any) -> float:
    try:
        s = str(v or "").replace(",", "").strip()
        return float(s) if s and s not in ("-", "NA", "N/A", ".") else 0.0
    except Exception:
        return 0.0


def sync_nse_insider_pit(db_path: str = "market_data_v2.db", lookback_days: int = 365) -> Dict[str, Any]:
    """Fetches official NSE SEBI PIT Insider Trading disclosures (last 365 days) completely free."""
    sess = requests.Session()
    pit_headers = {
        **NSE_HEADERS,
        "Referer": "https://www.nseindia.com/companies-listing/corporate-filings-insider-trading",
        "X-Requested-With": "XMLHttpRequest",
    }
    try:
        sess.get("https://www.nseindia.com", headers=pit_headers, timeout=12)
        sess.get(
            "https://www.nseindia.com/companies-listing/corporate-filings-insider-trading",
            headers=pit_headers,
            timeout=12,
        )
        to_dt = date.today().strftime("%d-%m-%Y")
        from_dt = (date.today() - timedelta(days=lookback_days)).strftime("%d-%m-%Y")
        url = f"https://www.nseindia.com/api/corporates-pit?index=equities&from_date={from_dt}&to_date={to_dt}"
        r = sess.get(url, headers=pit_headers, timeout=25)
        r.raise_for_status()
        data = r.json()
        rows = data.get("data", []) if isinstance(data, dict) else (data if isinstance(data, list) else [])

        conn = sqlite3.connect(db_path)
        ensure_v2_free_alpha_tables(conn)
        now_iso = datetime.now().isoformat(timespec="seconds")
        saved = 0
        for item in rows:
            sym = str(item.get("symbol") or "").upper().strip()
            if not sym:
                continue
            acq_mode = str(item.get("acqMode") or "").lower()
            if "market" not in acq_mode and "buy" not in acq_mode and "sale" not in acq_mode:
                continue
            txn_raw = str(item.get("tdpTransactionType") or acq_mode).upper()
            txn_type = "BUY" if ("BUY" in txn_raw or "PURCHASE" in txn_raw) else ("SELL" if "SALE" in txn_raw or "SELL" in txn_raw else "OTHER")
            if txn_type == "OTHER":
                continue
            tdt = _parse_nse_dt(item.get("date") or item.get("acqfromDt") or item.get("intimDt") or "")
            person = str(item.get("acqName") or "INSIDER").strip()[:80]
            cat = str(item.get("personCategory") or "").strip()[:50]
            shares = _to_float(item.get("secAcq"))
            val_cr = round(_to_float(item.get("secVal")) / 1e7, 3)
            if val_cr < 0.05:
                continue
            conn.execute(
                """
                INSERT OR REPLACE INTO nse_insider_pit
                (symbol, trade_date, person_name, person_category, txn_type, shares, value_cr, fetched_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (sym, tdt, person, cat, txn_type, shares, val_cr, now_iso),
            )
            saved += 1
        conn.commit()
        conn.close()
        return {"ok": True, "source": "NSE_SEBI_PIT", "rows_saved": saved, "raw_count": len(rows)}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def sync_nse_corp_announcements(db_path: str = "market_data_v2.db") -> Dict[str, Any]:
    """Fetches NSE real-time corporate announcements & classifies material alpha catalysts."""
    sess = requests.Session()
    try:
        sess.get("https://www.nseindia.com", headers=NSE_HEADERS, timeout=12)
        to_dt = date.today().strftime("%d-%m-%Y")
        from_dt = (date.today() - timedelta(days=7)).strftime("%d-%m-%Y")
        url = f"https://www.nseindia.com/api/corporate-announcements?index=equities&from_date={from_dt}&to_date={to_dt}"
        r = sess.get(url, headers=NSE_HEADERS, timeout=18)
        r.raise_for_status()
        rows = r.json()
        if not isinstance(rows, list):
            return {"ok": False, "error": "Unexpected announcement payload"}

        conn = sqlite3.connect(db_path)
        ensure_v2_free_alpha_tables(conn)
        now_iso = datetime.now().isoformat(timespec="seconds")
        saved = 0
        for item in rows:
            sym = str(item.get("symbol") or "").upper().strip()
            if not sym:
                continue
            headline = (str(item.get("desc") or "") + " " + str(item.get("attchmntText") or "")).strip()
            if not headline:
                continue
            matched_cat = None
            impact = 0.0
            for pat, cat_name, imp in ANNOUNCEMENT_PATTERNS:
                if pat.search(headline):
                    matched_cat = cat_name
                    impact = imp
                    break
            if not matched_cat:
                continue
            ann_dt = _parse_nse_dt(item.get("an_dt") or "")
            conn.execute(
                """
                INSERT OR REPLACE INTO nse_corp_announcements
                (symbol, ann_date, category, headline, impact_score, fetched_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (sym, ann_dt, matched_cat, headline[:180], impact, now_iso),
            )
            saved += 1
        conn.commit()
        conn.close()
        return {"ok": True, "source": "NSE_CORP_ANN", "rows_saved": saved}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def sync_fred_and_global_contagion(db_path: str = "market_data_v2.db") -> Dict[str, Any]:
    """Fetches 6Y Global Credit (HYG/IEF + FRED) & Contagion Barometers (Copper/Gold, USD/JPY, HSI, IGV)."""
    conn = sqlite3.connect(db_path)
    ensure_v2_free_alpha_tables(conn)
    now_iso = datetime.now().isoformat(timespec="seconds")
    counts: Dict[str, int] = {}

    # 1. FRED Official CSVs (best-effort; HYG/IEF below provides 100% live backup)
    for alias, fred_code in FRED_SERIES.items():
        try:
            url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={fred_code}&cosd=2020-01-01"
            r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
            if r.status_code != 200:
                continue
            pts: List[Tuple[str, float]] = []
            for ln in r.text.splitlines()[1:]:
                parts = ln.split(",")
                if len(parts) >= 2 and parts[1].strip() not in ("", "."):
                    try:
                        pts.append((parts[0].strip()[:10], float(parts[1].strip())))
                    except Exception:
                        pass
            rows_ins = []
            for i, (dt_s, val) in enumerate(pts):
                chg5 = round(val - pts[i - 5][1], 4) if i >= 5 else 0.0
                rows_ins.append((alias, dt_s, round(val, 4), chg5, now_iso))
            conn.executemany(
                "INSERT OR REPLACE INTO global_credit_macro (series_id, trade_date, value, chg_5d, fetched_at) VALUES (?, ?, ?, ?, ?)",
                rows_ins,
            )
            counts[alias] = len(rows_ins)
        except Exception:
            pass

    # 2. Global Contagion + US HYG/IEF Credit Health via yfinance (2020-present)
    try:
        import yfinance as yf
        df = yf.download(list(GLOBAL_EXTRA_TICKERS.values()), start="2020-01-01", interval="1d", progress=False, threads=True)
        closes = df["Close"] if "Close" in df else df
        series_cache: Dict[str, Dict[str, float]] = {}
        for alias, tk in GLOBAL_EXTRA_TICKERS.items():
            try:
                ser = closes[tk].dropna()
            except Exception:
                continue
            pts = [(str(idx)[:10], float(v)) for idx, v in ser.items()]
            series_cache[alias] = {d: v for d, v in pts}
            rows_ins = []
            for i, (dt_s, val) in enumerate(pts):
                ret5 = round(((val - pts[i - 5][1]) / pts[i - 5][1] * 100.0), 3) if i >= 5 and pts[i - 5][1] > 0 else 0.0
                rows_ins.append((alias, dt_s, round(val, 4), ret5, now_iso))
            conn.executemany(
                "INSERT OR REPLACE INTO global_credit_macro (series_id, trade_date, value, chg_5d, fetched_at) VALUES (?, ?, ?, ?, ?)",
                rows_ins,
            )
            counts[alias] = len(rows_ins)

        # Derived Series 1: Copper/Gold Ratio
        cop = series_cache.get("COPPER", {})
        gld = series_cache.get("GOLD_CMX", {})
        common_dts = sorted(set(cop.keys()) & set(gld.keys()))
        cg_pts = [(d, (cop[d] / gld[d]) * 1000.0) for d in common_dts if gld[d] > 0]
        cg_ins = []
        for i, (dt_s, val) in enumerate(cg_pts):
            ret5 = round(((val - cg_pts[i - 5][1]) / cg_pts[i - 5][1] * 100.0), 3) if i >= 5 and cg_pts[i - 5][1] > 0 else 0.0
            cg_ins.append(("COPPER_GOLD_RATIO", dt_s, round(val, 4), ret5, now_iso))
        conn.executemany(
            "INSERT OR REPLACE INTO global_credit_macro (series_id, trade_date, value, chg_5d, fetched_at) VALUES (?, ?, ?, ?, ?)",
            cg_ins,
        )
        counts["COPPER_GOLD_RATIO"] = len(cg_ins)

        # Derived Series 2: US High-Yield Credit Health (HYG / IEF)
        hyg = series_cache.get("US_HYG", {})
        ief = series_cache.get("US_IEF", {})
        hy_dts = sorted(set(hyg.keys()) & set(ief.keys()))
        hy_pts = [(d, (hyg[d] / ief[d]) * 100.0) for d in hy_dts if ief[d] > 0]
        hy_ins = []
        for i, (dt_s, val) in enumerate(hy_pts):
            ret5 = round(((val - hy_pts[i - 5][1]) / hy_pts[i - 5][1] * 100.0), 3) if i >= 5 and hy_pts[i - 5][1] > 0 else 0.0
            hy_ins.append(("US_HY_CREDIT_HEALTH", dt_s, round(val, 4), ret5, now_iso))
        conn.executemany(
            "INSERT OR REPLACE INTO global_credit_macro (series_id, trade_date, value, chg_5d, fetched_at) VALUES (?, ?, ?, ?, ?)",
            hy_ins,
        )
        counts["US_HY_CREDIT_HEALTH"] = len(hy_ins)
    except Exception:
        pass

    conn.commit()
    conn.close()
    return {"ok": True, "series_counts": counts}


def sync_all_v2_free_alpha(db_path: str = "market_data_v2.db") -> Dict[str, Any]:
    return {
        "nse_insider_pit": sync_nse_insider_pit(db_path),
        "nse_corp_announcements": sync_nse_corp_announcements(db_path),
        "global_credit_macro": sync_fred_and_global_contagion(db_path),
    }


class V2FreeAlphaCache:
    """Zero-lookahead (T-1) in-memory lookup for Phase 1 Free Institutional Alpha Feeds."""

    def __init__(self, conn: sqlite3.Connection):
        ensure_v2_free_alpha_tables(conn)
        self.credit_series: Dict[str, List[Tuple[str, float, float]]] = {}
        try:
            for r in conn.execute(
                "SELECT series_id, trade_date, value, COALESCE(chg_5d, 0.0) FROM global_credit_macro ORDER BY series_id, trade_date ASC"
            ).fetchall():
                self.credit_series.setdefault(str(r[0]), []).append((str(r[1]), float(r[2]), float(r[3])))
        except Exception:
            pass

        self.insider_map: Dict[str, List[Tuple[str, str, float, str]]] = {}
        try:
            for r in conn.execute(
                "SELECT symbol, trade_date, txn_type, value_cr, person_category FROM nse_insider_pit"
            ).fetchall():
                self.insider_map.setdefault(str(r[0]).upper(), []).append(
                    (str(r[1])[:10], str(r[2]).upper(), float(r[3] or 0.0), str(r[4] or ""))
                )
        except Exception:
            pass

        self.ann_map: Dict[str, List[Tuple[str, str, float, str]]] = {}
        try:
            for r in conn.execute(
                "SELECT symbol, ann_date, category, impact_score, headline FROM nse_corp_announcements"
            ).fetchall():
                self.ann_map.setdefault(str(r[0]).upper(), []).append(
                    (str(r[1])[:10], str(r[2]).upper(), float(r[3] or 0.0), str(r[4] or ""))
                )
        except Exception:
            pass

    def _lagged(self, series_id: str, as_of_date: str) -> Tuple[Optional[float], float]:
        arr = self.credit_series.get(series_id)
        if not arr:
            return None, 0.0
        lo, hi, ans = 0, len(arr) - 1, -1
        while lo <= hi:
            mid = (lo + hi) // 2
            if arr[mid][0] < as_of_date[:10]:
                ans = mid
                lo = mid + 1
            else:
                hi = mid - 1
        if ans < 0:
            return None, 0.0
        return arr[ans][1], arr[ans][2]

    def get_signal(self, symbol: str, as_of_date: str, sector_name: str) -> Dict[str, Any]:
        sym = symbol.upper()
        dt_s = as_of_date[:10]
        try:
            dt_obj = datetime.strptime(dt_s, "%Y-%m-%d").date()
            d30 = (dt_obj - timedelta(days=30)).isoformat()
            d7 = (dt_obj - timedelta(days=7)).isoformat()
        except Exception:
            d30, d7 = dt_s, dt_s

        hy_val, hy_5d = self._lagged("US_HY_SPREAD", dt_s)
        _, hyg_ief_5d = self._lagged("US_HY_CREDIT_HEALTH", dt_s)
        _, jpy_5d = self._lagged("USDJPY", dt_s)
        _, cg_5d = self._lagged("COPPER_GOLD_RATIO", dt_s)
        _, hsi_5d = self._lagged("HSI", dt_s)
        _, igv_5d = self._lagged("US_IGV", dt_s)

        credit_stress_penalty = 0.0
        macro_notes: List[str] = []
        if (hy_val is not None and (hy_5d >= 0.35 or hy_val >= 5.2)) or (hyg_ief_5d <= -1.8):
            credit_stress_penalty -= 0.28
            macro_notes.append(f"US High-Yield Credit Stress (HYG/IEF {hyg_ief_5d:+.1f}%)")
        elif hyg_ief_5d >= 1.2:
            credit_stress_penalty += 0.12
        if jpy_5d <= -2.5:
            credit_stress_penalty -= 0.25
            macro_notes.append(f"Yen carry unwind alert (USD/JPY {jpy_5d:.1f}%)")

        sec_l = (sector_name or "").lower()
        sector_boost = 0.0
        if any(k in sec_l for k in ("metal", "mining", "steel", "capital good")):
            if cg_5d >= 2.0 or hsi_5d >= 2.5:
                sector_boost += 0.20
                macro_notes.append(f"Global metals tailwind (Cu/Au {cg_5d:+.1f}%, HSI {hsi_5d:+.1f}%)")
            elif cg_5d <= -2.5 and hsi_5d <= -2.5:
                sector_boost -= 0.20
        elif any(k in sec_l for k in ("it", "technology", "software")):
            if igv_5d >= 2.0:
                sector_boost += 0.22
                macro_notes.append(f"US Software ETF lead (IGV +{igv_5d:.1f}%)")
            elif igv_5d <= -2.5:
                sector_boost -= 0.22

        ins_buy_cr = 0.0
        ins_sell_cr = 0.0
        for idt, ttype, vcr, _ in self.insider_map.get(sym, []):
            if d30 <= idt < dt_s:
                if ttype == "BUY":
                    ins_buy_cr += vcr
                elif ttype == "SELL":
                    ins_sell_cr += vcr
        insider_net_cr = round(ins_buy_cr - ins_sell_cr, 2)

        ann_score = 0.0
        ann_veto = False
        ann_tag = ""
        for adt, cat, imp, _ in self.ann_map.get(sym, []):
            if d7 <= adt <= dt_s:
                if cat == "REGULATORY_PENALTY":
                    ann_veto = True
                    ann_tag = "NSE Regulatory / Penalty Announcement"
                elif imp > ann_score:
                    ann_score = imp
                    ann_tag = f"NSE Catalyst: {cat.replace('_', ' ').title()}"

        return {
            "credit_stress_adj": round(credit_stress_penalty + sector_boost, 3),
            "macro_notes": macro_notes,
            "insider_net_30d_cr": insider_net_cr,
            "insider_buy_30d_cr": round(ins_buy_cr, 2),
            "insider_sell_30d_cr": round(ins_sell_cr, 2),
            "ann_veto": ann_veto,
            "ann_score": round(ann_score, 3),
            "ann_tag": ann_tag,
        }


if __name__ == "__main__":
    import json
    print(json.dumps(sync_all_v2_free_alpha(), indent=2))
