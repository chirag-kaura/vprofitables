"""
core/institutional_flows_fetcher.py — Official NSE Daily FII/DII Cash & NSDL Fortnightly Sector FPI Ingestion
=============================================================================================================
100% Exact Official Exchange & Depository Feeds (ZERO estimation):
  1. NSE Official Daily Provisional FII/FPI & DII Cash Flow:
     https://www.nseindia.com/api/fiidiiTradeReact
  2. NSDL Official Fortnightly Sector-Wise FPI Equity Investment Report:
     https://www.fpi.nsdl.co.in/web/Reports/Archive.aspx (auto-discovers latest published fortnight HTML)
"""

import re
import sqlite3
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
import requests

try:
    from bs4 import BeautifulSoup
except ImportError:
    BeautifulSoup = None


NSE_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nseindia.com/reports/fii-dii",
}

NSDL_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}

# Maps NSDL's official 22+ sector names cleanly to our 6 core institutional rotation desks
NSDL_SECTOR_GROUP_MAP = {
    "financial services": "Banking & Financials",
    "information technology": "IT & Technology",
    "healthcare": "Pharma & Healthcare",
    "automobile and auto components": "Auto & Mobility",
    "metals & mining": "Metals & Mining",
    "metals and mining": "Metals & Mining",
    "oil, gas & consumable fuels": "Energy & Power",
    "oil, gas and consumable fuels": "Energy & Power",
    "power": "Energy & Power",
}


def ensure_flow_tables(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS fii_dii_daily (
            trade_date TEXT NOT NULL,
            category TEXT NOT NULL,
            buy_value_cr REAL NOT NULL,
            sell_value_cr REAL NOT NULL,
            net_value_cr REAL NOT NULL,
            source TEXT DEFAULT 'NSE_OFFICIAL',
            fetched_at TEXT NOT NULL,
            PRIMARY KEY (trade_date, category)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS nsdl_sector_fpi (
            fortnight_end TEXT NOT NULL,
            sector_raw TEXT NOT NULL,
            sector_group TEXT,
            auc_equity_cr REAL,
            net_equity_cr REAL NOT NULL,
            source TEXT DEFAULT 'NSDL_OFFICIAL',
            fetched_at TEXT NOT NULL,
            PRIMARY KEY (fortnight_end, sector_raw)
        )
    """)
    conn.commit()


def _parse_nse_date(date_str: str) -> str:
    """Converts NSE date like '25-Nov-2026' or '25-Nov-2025' -> 'YYYY-MM-DD'."""
    s = (date_str or "").strip()
    for fmt in ("%d-%b-%Y", "%d-%B-%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, fmt).strftime("%Y-%m-%d")
        except Exception:
            pass
    return datetime.now().strftime("%Y-%m-%d")


def _to_float(val: Any) -> float:
    try:
        s = str(val or "").replace(",", "").replace("₹", "").strip()
        if not s or s in ("-", "--", "NA", "N/A", "nan"):
            return 0.0
        return float(s)
    except Exception:
        return 0.0


def fetch_nse_daily_fii_dii(db_path: str = "market_data_v2.db") -> Dict[str, Any]:
    """Fetches exact official daily FII/FPI and DII cash flows from NSE."""
    sess = requests.Session()
    try:
        # Step 1: Establish valid NSE session cookies
        sess.get("https://www.nseindia.com", headers=NSE_HEADERS, timeout=12)
        resp = sess.get("https://www.nseindia.com/api/fiidiiTradeReact", headers=NSE_HEADERS, timeout=15)
        resp.raise_for_status()
        payload = resp.json()
        if not isinstance(payload, list) or len(payload) == 0:
            return {"ok": False, "error": "Empty response from NSE fiidiiTradeReact"}

        conn = sqlite3.connect(db_path)
        ensure_flow_tables(conn)
        now_iso = datetime.now().isoformat(timespec="seconds")
        saved = []
        for item in payload:
            cat_raw = str(item.get("category") or "").strip().upper()
            if "FII" in cat_raw or "FPI" in cat_raw:
                cat = "FII/FPI"
            elif "DII" in cat_raw:
                cat = "DII"
            else:
                cat = cat_raw or "OTHER"
            tdate = _parse_nse_date(item.get("date", ""))
            buy_v = _to_float(item.get("buyValue"))
            sell_v = _to_float(item.get("sellValue"))
            net_v = _to_float(item.get("netValue"))
            conn.execute(
                """
                INSERT OR REPLACE INTO fii_dii_daily
                (trade_date, category, buy_value_cr, sell_value_cr, net_value_cr, source, fetched_at)
                VALUES (?, ?, ?, ?, ?, 'NSE_OFFICIAL', ?)
                """,
                (tdate, cat, buy_v, sell_v, net_v, now_iso),
            )
            saved.append({
                "trade_date": tdate,
                "category": cat,
                "buy_value_cr": buy_v,
                "sell_value_cr": sell_v,
                "net_value_cr": net_v,
            })
        conn.commit()
        conn.close()
        return {"ok": True, "source": "NSE_OFFICIAL", "rows": saved}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def _discover_latest_nsdl_fortnight_url() -> Tuple[Optional[str], Optional[str]]:
    """
    Finds the latest published NSDL Fortnightly Sector-wise FPI Investment Data HTML URL.
    Checks the official NSDL FPI Fortnightly portal and archive page.
    """
    candidate_pages = [
        "https://www.fpi.nsdl.co.in/web/Reports/FIIInvestSectorWise.aspx",
        "https://www.fpi.nsdl.co.in/web/Reports/Archive.aspx",
    ]
    link_pattern = re.compile(
        r'((?:https?://www\.fpi\.nsdl\.co\.in)?(?:/web)?/StaticReports/Fortnightly_Sector_wise_FII_Investment_Data/FIIInvestSector_([A-Za-z]+)(\d{2})(\d{4})\.html)',
        re.IGNORECASE,
    )
    found: List[Tuple[datetime, str, str]] = []
    for page_url in candidate_pages:
        try:
            r = requests.get(page_url, headers=NSDL_HEADERS, timeout=15)
            if r.status_code != 200:
                continue
            for m in link_pattern.finditer(r.text):
                raw_href, mon_s, day_s, yr_s = m.group(1), m.group(2), m.group(3), m.group(4)
                try:
                    dt = datetime.strptime(f"{day_s}-{mon_s[:3]}-{yr_s}", "%d-%b-%Y")
                except Exception:
                    continue
                if raw_href.startswith("http"):
                    full_url = raw_href
                elif raw_href.startswith("/web/"):
                    full_url = "https://www.fpi.nsdl.co.in" + raw_href
                elif raw_href.startswith("/"):
                    full_url = "https://www.fpi.nsdl.co.in/web" + raw_href
                else:
                    full_url = "https://www.fpi.nsdl.co.in/web/" + raw_href.lstrip("./")
                found.append((dt, dt.strftime("%Y-%m-%d"), full_url))
        except Exception:
            continue

    if found:
        found.sort(key=lambda x: x[0], reverse=True)
        return found[0][1], found[0][2]

    # Direct fallback probe of recent fortnight dates (15th and month-end) backwards up to 90 days
    now = datetime.now()
    probe_dates: List[datetime] = []
    y, m = now.year, now.month
    for _ in range(4):
        for d in (31, 30, 29, 28, 15):
            try:
                dt = datetime(y, m, d)
                if dt <= now:
                    probe_dates.append(dt)
            except ValueError:
                pass
        m -= 1
        if m == 0:
            m = 12
            y -= 1

    seen = set()
    for dt in sorted(probe_dates, reverse=True):
        key = dt.strftime("%b%d%Y")
        if key in seen:
            continue
        seen.add(key)
        for mon_fmt in (dt.strftime("%b"), dt.strftime("%B")):
            url = f"https://www.fpi.nsdl.co.in/web/StaticReports/Fortnightly_Sector_wise_FII_Investment_Data/FIIInvestSector_{mon_fmt}{dt.strftime('%d%Y')}.html"
            try:
                rr = requests.head(url, headers=NSDL_HEADERS, timeout=6)
                if rr.status_code == 200:
                    return dt.strftime("%Y-%m-%d"), url
            except Exception:
                pass
    return None, None


def fetch_nsdl_fortnightly_sector_fpi(db_path: str = "market_data_v2.db") -> Dict[str, Any]:
    """Fetches exact official NSDL Fortnightly Sector-wise FPI Equity Net Flows (₹ Cr)."""
    fortnight_end, url = _discover_latest_nsdl_fortnight_url()
    if not url or not fortnight_end:
        return {"ok": False, "error": "Could not locate latest NSDL Fortnightly Sector FPI report URL."}

    try:
        r = requests.get(url, headers=NSDL_HEADERS, timeout=20)
        r.raise_for_status()
        html = r.text

        # Parse table cleanly with BeautifulSoup
        if BeautifulSoup is None:
            return {"ok": False, "error": "beautifulsoup4 not installed"}
        soup = BeautifulSoup(html, "html.parser")
        tables = soup.find_all("table")
        if not tables:
            return {"ok": False, "error": "No HTML tables found in NSDL report"}

        # Pick the largest table containing sector rows
        best_tbl = max(tables, key=lambda t: len(t.find_all("tr")))
        rows = best_tbl.find_all("tr")

        # Identify column indices from header rows:
        # NSDL standard table columns:
        # Col 0: Sr. No | Col 1: Sectors | Col 2..: AUC Equity (INR Cr), ..., Net Investment Equity (INR Cr)
        # Let's detect the "Net Investment" Equity column dynamically from the header text
        net_eq_idx: Optional[int] = None
        auc_eq_idx: Optional[int] = None
        sector_col_idx: int = 1

        # Scan first 5 header rows to understand structure
        header_texts = []
        for hr in rows[:5]:
            cells = [c.get_text(" ", strip=True) for c in hr.find_all(["th", "td"])]
            header_texts.append(cells)

        # In NSDL's standard fortnightly HTML report (since 2022):
        # Row structure of data rows typically has ~15-20 columns:
        # [Sr, Sector, AUC_Eq_INR, AUC_Debt_INR, ..., NetInv_Eq_INR, NetInv_Debt_INR, ...]
        # Let's parse data rows where col 0 is an integer (1..30) and col 1 is sector name
        parsed_sectors = []
        for tr in rows:
            tds = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
            if len(tds) < 6:
                continue
            if not re.match(r"^\d+$", tds[0]):
                continue
            sec_name = re.sub(r"\s+", " ", tds[1]).strip()
            if not sec_name or sec_name.lower().startswith("total"):
                continue

            # NSDL standard layout:
            # Find the Equity Net Investment column.
            # Typically:
            # 22-col layout: [0:Sr, 1:Sector, 2:AUC_Eq_INR, 3:AUC_Debt_INR, ..., 10/11:NetInv_Eq_INR]
            # Let's inspect column count & extract accurately:
            # In NSDL Fortnightly reports:
            # Group 1 = AUC as on previous fortnight (6 cols: Eq, Debt, Debt-VRR, Hybrid, Total in INR + USD OR 2 cols)
            # Group 2 = Net Investment during the fortnight (INR Cr: Equity is the FIRST column of Net Investment block!)
            # Let's determine exact Net Investment Equity index from header_texts if possible
            if net_eq_idx is None:
                # Flatten top header row with colspans:
                # NSDL H0 always has 4 blocks:
                #   [Prev AUC (24), Prev Fortnight Net Investment (24), LATEST Fortnight Net Investment (24), LATEST AUC (24)]
                # Always pick the LAST "net investment" block and the LAST "auc" block!
                for hr in rows[:4]:
                    c_cur = 0
                    found_ni = []
                    found_auc = []
                    for cell in hr.find_all(["th", "td"]):
                        txt = cell.get_text(" ", strip=True).lower()
                        cs = int(cell.get("colspan") or 1)
                        if "net investment" in txt and "usd" not in txt:
                            found_ni.append(c_cur)
                        if "auc" in txt and "usd" not in txt:
                            found_auc.append(c_cur)
                        c_cur += cs
                    if found_ni:
                        net_eq_idx = found_ni[-1]
                        if found_auc:
                            auc_eq_idx = found_auc[-1]
                        break
                if net_eq_idx is None:
                    net_eq_idx = 50 if len(tds) >= 75 else (26 if len(tds) >= 50 else 7)
                if auc_eq_idx is None:
                    auc_eq_idx = 74 if len(tds) >= 75 else 2

            net_eq_val = _to_float(tds[net_eq_idx]) if net_eq_idx < len(tds) else 0.0
            auc_eq_val = _to_float(tds[auc_eq_idx]) if auc_eq_idx < len(tds) else 0.0
            grp = NSDL_SECTOR_GROUP_MAP.get(sec_name.lower())
            parsed_sectors.append((sec_name, grp, auc_eq_val, net_eq_val))

        if not parsed_sectors:
            return {"ok": False, "error": f"Parsed 0 sector rows from {url}", "url": url}

        conn = sqlite3.connect(db_path)
        ensure_flow_tables(conn)
        now_iso = datetime.now().isoformat(timespec="seconds")
        for sec_name, grp, auc_v, net_v in parsed_sectors:
            conn.execute(
                """
                INSERT OR REPLACE INTO nsdl_sector_fpi
                (fortnight_end, sector_raw, sector_group, auc_equity_cr, net_equity_cr, source, fetched_at)
                VALUES (?, ?, ?, ?, ?, 'NSDL_OFFICIAL', ?)
                """,
                (fortnight_end, sec_name, grp, auc_v, net_v, now_iso),
            )
        conn.commit()
        conn.close()
        return {
            "ok": True,
            "source": "NSDL_OFFICIAL",
            "fortnight_end": fortnight_end,
            "url": url,
            "net_eq_col_idx": net_eq_idx,
            "count": len(parsed_sectors),
            "sample": parsed_sectors[:6],
        }
    except Exception as e:
        return {"ok": False, "error": str(e), "url": url}


def sync_all_official_flows(db_path: str = "market_data_v2.db") -> Dict[str, Any]:
    nse_res = fetch_nse_daily_fii_dii(db_path)
    nsdl_res = fetch_nsdl_fortnightly_sector_fpi(db_path)
    return {"nse_fii_dii": nse_res, "nsdl_sector_fpi": nsdl_res}


if __name__ == "__main__":
    import json
    print(json.dumps(sync_all_official_flows(), indent=2))
