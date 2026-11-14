import re
from typing import Tuple

def parse_flexible_period(user_query: str, default_period: str = "3mo") -> Tuple[str, int]:
    """
    Extracts custom time horizons from natural user queries.
    Returns:
        (period_str, requested_days)
    Examples:
        "last 5 days trend" -> ("5d", 5)
        "10 day analysis" -> ("10d", 10)
        "2 weeks performance" -> ("10d", 10)
        "1 month" -> ("1mo", 22)
        "3 months" -> ("3mo", 65)
        "6 months" -> ("6mo", 130)
        "1 year" -> ("1y", 252)
    """
    q = user_query.lower()

    # Exact N days match (e.g. "5 days", "10-day", "last 7 trading sessions", "3 days")
    days_match = re.search(r'\b(?:last\s+|past\s+)?(\d+)\s*(?:d|day|days|trading\s+days|sessions|bars)\b', q)
    if days_match:
        n = int(days_match.group(1))
        n = max(2, min(n, 1250)) # clamp between 2 days and 5 years
        return f"{n}d", n

    # Exact N weeks match (e.g. "2 weeks", "3 weeks")
    weeks_match = re.search(r'\b(?:last\s+|past\s+)?(\d+)\s*(?:w|week|weeks)\b', q)
    if weeks_match:
        w = int(weeks_match.group(1))
        n = max(2, min(w * 5, 1250))
        return f"{n}d", n

    # Exact N months match (e.g. "2 months", "4 months")
    months_match = re.search(r'\b(?:last\s+|past\s+)?(\d+)\s*(?:m|mo|month|months)\b', q)
    if months_match:
        m = int(months_match.group(1))
        if m == 1: return "1mo", 22
        if m == 3: return "3mo", 65
        if m == 6: return "6mo", 130
        if m == 12: return "1y", 252
        return f"{m * 22}d", m * 22

    # Fixed presets
    if any(w in q for w in ["1 month", "1mo", "one month", "monthly"]):
        return "1mo", 22
    if any(w in q for w in ["3 month", "3mo", "quarter", "quarterly"]):
        return "3mo", 65
    if any(w in q for w in ["6 month", "6mo", "half year"]):
        return "6mo", 130
    if any(w in q for w in ["1 year", "1y", "one year", "annual"]):
        return "1y", 252
    if any(w in q for w in ["2 year", "2y"]):
        return "2y", 500

    # Fallback to default
    if default_period == "1mo": return "1mo", 22
    if default_period == "6mo": return "6mo", 130
    if default_period == "1y": return "1y", 252
    return "3mo", 65
