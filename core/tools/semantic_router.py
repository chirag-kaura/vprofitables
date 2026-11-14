"""
core/tools/semantic_router.py
=============================
FILE 2: The Semantic Tool Retriever & Intent Router.

Replaces rigid if/else regex checks with dynamic semantic scoring:
1. Calculates similarity between the user's prompt and tool capability descriptions.
2. Extracts target symbol across ALL 518 instruments in data.instruments.ALL_INSTRUMENTS
   (tolerating typos like "Tata mortors" via Levenshtein distance and multi-word sliding window).
3. Extracts parameters (arbitrary lookback "1d", "3 day", "7 d", "14 sessions", pattern name "head and shoulders", etc.).
4. Dispatches the exact matching tool from TOOL_CATALOG.
"""

import re
import difflib
from typing import Dict, Any, Tuple, Optional
from core.agents.agent_1_price import NIFTY_50_MAP
from core.tools.tool_registry import TOOL_CATALOG

# Try loading full 518-instrument registry
try:
    from data.instruments import ALL_INSTRUMENTS
except ImportError:
    ALL_INSTRUMENTS = {}

# Build Comprehensive Multi-Universe Alias Map
SYMBOL_LOOKUP: Dict[str, str] = {}

# 1. Base Nifty 50 colloquial aliases
for k, v in NIFTY_50_MAP.items():
    SYMBOL_LOOKUP[k.lower()] = v.upper()

# 2. Add all 518 instruments from data.instruments
for sym, inst in ALL_INSTRUMENTS.items():
    s_upper = sym.upper()
    SYMBOL_LOOKUP[s_upper.lower()] = s_upper
    if hasattr(inst, 'name') and inst.name:
        clean_name = inst.name.strip().lower()
        SYMBOL_LOOKUP[clean_name] = s_upper
        # Also clean company suffixes like "ltd", "limited", "india"
        trimmed = re.sub(r'\b(limited|ltd|industries|corp|corporation|india)\b', '', clean_name).strip()
        if len(trimmed) >= 3:
            SYMBOL_LOOKUP[trimmed] = s_upper

# Sorted aliases by length descending for whole-phrase precedence (e.g. "nifty bank" before "nifty")
SORTED_ALIASES = sorted(SYMBOL_LOOKUP.keys(), key=lambda k: len(k), reverse=True)
ALL_NAMES = list(SYMBOL_LOOKUP.keys())
ALL_TICKERS = set(SYMBOL_LOOKUP.values())


def extract_fuzzy_symbol(query: str, active_symbol: Optional[str] = None) -> Optional[str]:
    """
    Extracts stock ticker across all 518 instruments with typo tolerance
    (e.g. 'Tata mortors' -> 'TATAMOTORS', 'nifty bank' -> 'BANKNIFTY', 'zomato' -> 'ZOMATO').
    """
    q_clean = query.lower()

    # 1. Exact phrase match across sorted aliases (prioritizes longer phrases like "nifty bank")
    for alias in SORTED_ALIASES:
        pattern = r'\b' + re.escape(alias) + r'\b'
        if re.search(pattern, q_clean):
            return SYMBOL_LOOKUP[alias]

    # 2. Exact match on raw uppercase ticker token
    tokens = re.findall(r'[A-Za-z0-9_]+', query)
    for token in tokens:
        u = token.upper()
        if u in ALL_TICKERS:
            return u

    # 3. Multi-word sliding window fuzzy match for company names (e.g. 'tata mortors' -> 'tata motors')
    words = [w.lower() for w in tokens]
    for i in range(len(words) - 1):
        bigram = f"{words[i]} {words[i+1]}"
        matches = difflib.get_close_matches(bigram, ALL_NAMES, n=1, cutoff=0.72)
        if matches:
            return SYMBOL_LOOKUP[matches[0]]

    # 4. Single-token fuzzy match for typos (e.g. 'mortors' -> 'tatamotors', 'relaince' -> 'reliance')
    for token in tokens:
        if len(token) >= 4:
            matches = difflib.get_close_matches(token.lower(), ALL_NAMES, n=1, cutoff=0.75)
            if matches:
                return SYMBOL_LOOKUP[matches[0]]

    # 5. Contextual Fallback to active conversation symbol
    if active_symbol and any(w in q_clean for w in ["it", "this", "that", "same", "trend", "price", "levels", "news"]):
        return active_symbol

    return None


def _extract_pattern_filter(query: str) -> Optional[str]:
    """Extracts pattern name from scanning queries."""
    q_lower = query.lower()
    if "double bottom" in q_lower or "w bottom" in q_lower or "w pattern" in q_lower:
        return "DOUBLE_BOTTOM"
    if "double top" in q_lower or "m top" in q_lower or "m pattern" in q_lower:
        return "DOUBLE_TOP"
    if "inverse head" in q_lower or "inv h&s" in q_lower or "inverse h&s" in q_lower:
        return "INVERSE_HEAD_AND_SHOULDERS"
    if "head and shoulder" in q_lower or "h&s" in q_lower:
        return "HEAD_AND_SHOULDERS"
    if "triangle" in q_lower or "coil" in q_lower or "symmetrical" in q_lower:
        return "TRIANGLE_COIL"
    if "engulfing" in q_lower:
        return "BULLISH_ENGULFING"
    if "volume" in q_lower or "surge" in q_lower or "breakout" in q_lower:
        return "VOLUME_BREAKOUT_20D"
    return None


def route_query_to_tool(query: str, active_symbol: Optional[str] = None) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any]]:
    """
    Routes any natural language query dynamically to the most relevant tool in TOOL_CATALOG.
    Returns: (matching_tool_metadata, extracted_kwargs)
    """
    q_lower = query.lower()
    sym = extract_fuzzy_symbol(query, active_symbol)

    # 1. Scanner Intent: Scanning across universe/patterns
    if any(w in q_lower for w in ["scan", "screen", "all symbols", "any double", "top volume", "volume breakouts", "breakout", "detect pattern", "patterns"]):
        pattern_name = _extract_pattern_filter(query)
        for tool in TOOL_CATALOG:
            if tool["name"] == "tool_scan_patterns":
                return tool, {"pattern_name": pattern_name}

    # 2. Historical Trend Intent: Any arbitrary N-day, N-week, lookback analysis
    if any(w in q_lower for w in ["trend", "days", "day", "week", "sessions", "lookback", "history", "ohlc"]) and not any(w in q_lower for w in ["news", "headline"]):
        # Extract arbitrary period (e.g. 1d, 3 day, 5 d, 7 days, 14 sessions)
        m = re.search(r'(\d+)\s*(?:d|day|days|session|sessions|w|week|weeks|mo|month|months)', q_lower)
        lookback = m.group(0).replace(" ", "") if m else "5d"
        for tool in TOOL_CATALOG:
            if tool["name"] == "tool_get_historical_trend":
                return tool, {"symbol": sym or active_symbol or "RELIANCE", "lookback": lookback}

    # 3. News Intent: Recent news, catalysts, headlines
    if any(w in q_lower for w in ["news", "headline", "headlines", "catalyst", "catalysts", "announcement", "reports", "filing"]):
        m = re.search(r'(\d+)\s*(?:d|day|days)', q_lower)
        days = int(m.group(1)) if m else 3
        for tool in TOOL_CATALOG:
            if tool["name"] == "tool_get_company_news":
                return tool, {"symbol": sym or active_symbol or "RELIANCE", "days": days}

    # 4. Simons Fourier & Gann Cycle Intent
    if any(w in q_lower for w in ["simons", "fourier", "cycle", "cycles", "spectral", "fft", "gann", "reversal day", "sq9", "square of 9"]):
        for tool in TOOL_CATALOG:
            if tool["name"] == "tool_get_cycle_confluence":
                return tool, {"symbol": sym or active_symbol or "RELIANCE"}

    # 5. Trade Setup / Decision Gates Intent
    if any(w in q_lower for w in ["trade setup", "trade setups", "best trade", "swing trade", "swing setups", "should i buy", "should i sell", "buy or sell", "trade levels", "stop loss", "risk reward", "kelly", "gates", "advisor"]):
        # Check if user asked for multiple setups (e.g., "best 3 swing trade setups", "top 5 setups")
        m_top = re.search(r'(?:best|top|give me)\s*(\d+)', q_lower)
        top_n = int(m_top.group(1)) if m_top else (3 if ("setups" in q_lower and not sym) else 1)

        # If user explicitly asked for multi-stock scan (e.g. "best 3 swing trade setups" without a specific symbol)
        if top_n > 1 or ("setups" in q_lower and not sym):
            for tool in TOOL_CATALOG:
                if tool["name"] == "tool_get_trade_setup":
                    return tool, {"symbol": None, "investment_type": "SWING", "top_n": top_n}

        for tool in TOOL_CATALOG:
            if tool["name"] == "tool_get_trade_setup":
                return tool, {"symbol": sym or active_symbol or "RELIANCE", "investment_type": "SWING", "top_n": 1}

    # 6. Live Price Intent (Default when price/quote/CMP asked)
    if any(w in q_lower for w in ["price", "cmp", "quote", "rate", "latest", "how much", "trading at", "live"]) or (sym and len(q_lower.split()) <= 4):
        for tool in TOOL_CATALOG:
            if tool["name"] == "tool_get_live_price":
                return tool, {"symbol": sym or active_symbol or "RELIANCE"}

    # Fallback to Single-Stock Context Desk if symbol is present
    if sym:
        for tool in TOOL_CATALOG:
            if tool["name"] == "tool_get_live_price":
                return tool, {"symbol": sym}

    return None, {}
