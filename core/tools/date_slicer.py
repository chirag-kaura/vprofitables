import re
from datetime import datetime, date
from typing import Optional, Tuple

def parse_date_range(query: str, anchor_year: int = 2026) -> Optional[Tuple[str, str]]:
    """
    Extracts date range slices from natural user queries.
    Handles:
    - "from 8 oct to 27 oct" / "from 8th oct to 27th oct"
    - "between 08 Oct 2026 and 27 Oct 2026"
    - "from 2026-10-08 to 2026-10-27"
    - "8 oct to 27 oct"
    """
    q = query.lower()

    # Pattern 1: ISO dates "2026-10-08 to 2026-10-27"
    iso_match = re.search(r'(\d{4}-\d{2}-\d{2})\s*(?:to|and|-)\s*(\d{4}-\d{2}-\d{2})', q)
    if iso_match:
        return iso_match.group(1), iso_match.group(2)

    # Pattern 2: "8 oct to 27 oct" or "8th oct to 27th oct" or "from 8 oct to 27 oct"
    months = {
        'jan': 1, 'january': 1, 'feb': 2, 'february': 2, 'mar': 3, 'march': 3,
        'apr': 4, 'april': 4, 'may': 5, 'jun': 6, 'june': 6, 'jul': 7, 'july': 7,
        'aug': 8, 'august': 8, 'sep': 9, 'september': 9, 'oct': 10, 'october': 10,
        'nov': 11, 'november': 11, 'dec': 12, 'december': 12
    }

    month_names_re = '|'.join(months.keys())
    # Match: (day)(st|nd|rd|th)? (month) to (day)(st|nd|rd|th)? (month) [optional year]
    pat = rf'(?:from|between\s+)?(\d{{1,2}})(?:st|nd|rd|th)?\s+({month_names_re})\s*(?:to|and|-)\s*(\d{{1,2}})(?:st|nd|rd|th)?\s+({month_names_re})(?:\s+(\d{{4}}))?'
    m = re.search(pat, q)
    if m:
        d1, m1_str, d2, m2_str, yr_str = m.groups()
        yr = int(yr_str) if yr_str else anchor_year
        m1 = months[m1_str]
        m2 = months[m2_str]
        try:
            start_dt = date(yr, m1, int(d1)).strftime("%Y-%m-%d")
            end_dt = date(yr, m2, int(d2)).strftime("%Y-%m-%d")
            if start_dt > end_dt:
                start_dt, end_dt = end_dt, start_dt
            return start_dt, end_dt
        except Exception:
            return None

    # Pattern 3: "8 to 27 oct" (shared month at end)
    pat_shared = rf'(?:from|between\s+)?(\d{{1,2}})(?:st|nd|rd|th)?\s*(?:to|and|-)\s*(\d{{1,2}})(?:st|nd|rd|th)?\s+({month_names_re})(?:\s+(\d{{4}}))?'
    m2 = re.search(pat_shared, q)
    if m2:
        d1, d2, m_str, yr_str = m2.groups()
        yr = int(yr_str) if yr_str else anchor_year
        mo = months[m_str]
        try:
            start_dt = date(yr, mo, int(d1)).strftime("%Y-%m-%d")
            end_dt = date(yr, mo, int(d2)).strftime("%Y-%m-%d")
            if start_dt > end_dt:
                start_dt, end_dt = end_dt, start_dt
            return start_dt, end_dt
        except Exception:
            return None

    return None
