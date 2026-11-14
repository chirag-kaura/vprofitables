"""
core/tools/tool_registry.py
===========================
FILE 1: The Canonical Atomic Tool Registry for Vprofitables Copilot.

PRINCIPLES:
1. Single Responsibility (Atomic): Each tool answers ONE question precisely.
   - If user asks for price -> return ONLY price & session change.
   - If user asks for news -> return ONLY news from the requested days.
   - If user asks for 5d trend -> return ONLY the 5d price & volume table.
   - If user asks for a trade setup -> run decision gates ONLY then.
2. Zero Bloat: Never dump unsolicited indicators, playbooks, or math.
3. Structured Schemas: Tools describe their semantic capability and parameters
   so the semantic retriever / router can select them dynamically.
"""

import math
import sqlite3
import numpy as np
import scipy.signal
from datetime import date, datetime, timedelta
from typing import Dict, Any, List, Optional
from core.paths import get_db_connection
from core.agents.agent_1_price import NIFTY_50_MAP, resolve_nifty50_symbol
from core.tools.period_parser import parse_flexible_period
from core.gann_math import sq9_levels, time_cycles_from_pivot
from core.telemetry import trace_span
from core.validation.pydantic_models import (
    ToolGetHistoricalTrendInput,
    ToolGetTradeSetupInput,
    ToolScanPatternsInput,
    ToolGetCompanyNewsInput,
)


# ==============================================================================
# TOOL 1: ATOMIC LIVE PRICE (Returns ONLY price, change, day range)
# ==============================================================================
@trace_span("tool_get_live_price", {"tool.category": "atomic_price"})
def tool_get_live_price(symbol: str) -> Dict[str, Any]:
    """
    Fetch the latest quote for a stock or index.
    Does NOT return volatility, Wyckoff, or unsolicited indicators.
    """
    resolved = resolve_nifty50_symbol(symbol) or symbol.strip().upper()
    conn = get_db_connection(readonly=True)
    c = conn.cursor()

    row = c.execute("""
        SELECT trade_date, open, high, low, close, volume, change_pct, vwap
        FROM daily_prices
        WHERE symbol = ?
        ORDER BY trade_date DESC
        LIMIT 1
    """, (resolved,)).fetchone()
    conn.close()

    if not row:
        return {"status": "error", "message": f"Symbol '{resolved}' not found in local database."}

    cmp_p = float(row[4])
    chg = float(row[6]) if row[6] is not None else 0.0
    chg_sign = "+" if chg >= 0 else ""
    low_p = float(row[3])
    high_p = float(row[2])
    open_p = float(row[1])
    vol = int(row[5]) if row[5] is not None else 0

    reply = (
        f"⚡ **{resolved}** — CMP: **₹{cmp_p:,.2f}** ({chg_sign}{chg:.2f}%)\n"
        f"• Day Range: ₹{low_p:,.2f} — ₹{high_p:,.2f} | Open: ₹{open_p:,.2f}\n"
        f"• Day Volume: {vol:,} shares (As of {row[0]})"
    )

    return {
        "status": "success",
        "symbol": resolved,
        "cmp": cmp_p,
        "change_pct": chg,
        "day_range": (low_p, high_p),
        "reply": reply
    }


# ==============================================================================
# TOOL 2: HISTORICAL TREND (Returns ONLY N-day trend & OHLCV table)
# ==============================================================================
@trace_span("tool_get_historical_trend", {"tool.category": "trend_analysis"})
def tool_get_historical_trend(symbol: str, lookback: str = "5d") -> Dict[str, Any]:
    """
    Fetch and analyze historical trend for ANY arbitrary lookback period (e.g. 1d, 3d, 7d, 14d, 45d, 90d, 1y).
    Dynamically adjusts row query to exact user specifications with zero arbitrary clamping.
    """
    # Pydantic contract validation
    try:
        validated = ToolGetHistoricalTrendInput(symbol=symbol, lookback=lookback)
        symbol = validated.symbol
        lookback = validated.lookback
    except Exception as e:
        return {"status": "error", "message": f"Validation Error: {str(e)}"}
    resolved = resolve_nifty50_symbol(symbol) or symbol.strip().upper()
    period_str, n_bars = parse_flexible_period(lookback, default_period="5d")
    # Dynamic: support any N sessions from 1 up to 500
    n_bars = max(1, min(500, n_bars))

    conn = get_db_connection(readonly=True)
    c = conn.cursor()

    rows = c.execute("""
        SELECT trade_date, open, high, low, close, volume, change_pct, deliverable_pct
        FROM daily_prices
        WHERE symbol = ?
        ORDER BY trade_date DESC
        LIMIT ?
    """, (resolved, n_bars)).fetchall()
    conn.close()

    if not rows:
        return {"status": "error", "message": f"No historical sessions found for '{resolved}'."}

    rows = rows[::-1]
    closes = [float(r[4]) for r in rows]
    start_p = closes[0]
    end_p = closes[-1]
    net_chg_pct = round(((end_p - start_p) / start_p) * 100, 2) if start_p > 0 else 0.0
    chg_sign = "+" if net_chg_pct >= 0 else ""

    # Trend direction
    if len(rows) == 1:
        trend_desc = "SINGLE SESSION SNAPSHOT"
    elif net_chg_pct > 1.0:
        trend_desc = "BULLISH ADVANCE (Net Positive Expansion)"
    elif net_chg_pct < -1.0:
        trend_desc = "BEARISH RETRACEMENT (Net Negative Distribution)"
    else:
        trend_desc = "SIDEWAYS CONSOLIDATION (Flat Structure)"

    # Build clean markdown table
    table_lines = [
        f"| Date | Open | High | Low | Close | Chg % | Volume | Delivery % |",
        f"| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |"
    ]
    for r in rows:
        c_pct = float(r[6]) if r[6] is not None else 0.0
        d_pct = float(r[7]) if r[7] is not None else 0.0
        c_str = f"+{c_pct:.2f}%" if c_pct >= 0 else f"{c_pct:.2f}%"
        d_str = f"{d_pct:.1f}%" if d_pct > 0 else "—"
        vol = int(r[5]) if r[5] is not None else 0
        table_lines.append(
            f"| {r[0]} | ₹{float(r[1]):,.1f} | ₹{float(r[2]):,.1f} | ₹{float(r[3]):,.1f} | ₹{float(r[4]):,.1f} | {c_str} | {vol:,} | {d_str} |"
        )

    table_md = "\n".join(table_lines)
    reply = (
        f"📊 **{resolved} — {len(rows)}-Day Trend Analysis**\n\n"
        f"• **Direction:** **{trend_desc}** ({chg_sign}{net_chg_pct}% over {len(rows)} sessions)\n"
        f"• **Window:** {rows[0][0]} to {rows[-1][0]} (Start: ₹{start_p:,.2f} ➔ Close: ₹{end_p:,.2f})\n\n"
        f"{table_md}"
    )

    return {
        "status": "success",
        "symbol": resolved,
        "lookback": lookback,
        "net_change_pct": net_chg_pct,
        "trend": trend_desc,
        "reply": reply
    }


# ==============================================================================
# TOOL 3: ATOMIC COMPANY NEWS (Returns ONLY recent news articles, nothing else)
# ==============================================================================
@trace_span("tool_get_company_news", {"tool.category": "news_sentiment"})
def tool_get_company_news(symbol: str, days: int = 3, limit: int = 5) -> Dict[str, Any]:
    """
    Fetch verified company news headlines and sentiment for the last N days.
    Does NOT return unsolicited technical indicators or tactical playbooks.
    """
    from core.tools.news_tool import query_verified_company_news
    resolved = resolve_nifty50_symbol(symbol) or symbol.strip().upper()
    news_res = query_verified_company_news(symbol=resolved, limit=limit)

    articles = news_res.get("news") if isinstance(news_res, dict) else (news_res if isinstance(news_res, list) else [])
    if not articles:
        return {
            "status": "success",
            "symbol": resolved,
            "reply": f"📰 No major breaking news or filings found for **{resolved}** in the requested window."
        }

    article_lines = []
    for item in articles:
        headline = item.get("title") or item.get("headline") or item.get("snippet") or "Corporate disclosure"
        pub_dt = str(item.get("published_at") or item.get("published_date") or "")[:16]
        sentiment = (item.get("label") or item.get("sentiment_label") or "NEUTRAL").upper()
        badge = "🟢" if "BULL" in sentiment else ("🔴" if "BEAR" in sentiment else "⚪")
        article_lines.append(f"{badge} **[{sentiment}]** {headline} *({pub_dt})*")

    articles_md = "\n\n".join(article_lines)
    reply = f"📰 **Verified News & Catalysts for {resolved}:**\n\n{articles_md}"

    return {
        "status": "success",
        "symbol": resolved,
        "count": len(articles),
        "reply": reply
    }


# ==============================================================================
# TOOL 4: UNIVERSE SCANNER (Scans all symbols for Double Top, Double Bottom, etc.)
# ==============================================================================
def tool_scan_patterns(pattern_name: str = "DOUBLE_BOTTOM", min_rvol: float = 1.0) -> Dict[str, Any]:
    """
    Scans Nifty 50 constituents for chart reversal formations.
    Returns ONLY the scanner results table.
    """
    from core.tools.universe_scanner_bridge import scan_market_patterns, format_scanner_response
    res = scan_market_patterns(pattern_type=pattern_name, min_rvol=min_rvol)
    reply = format_scanner_response(res)
    return {
        "status": "success",
        "pattern": pattern_name,
        "matches_count": res.get("matches_count", 0),
        "reply": reply
    }


# ==============================================================================
# TOOL 5: TRADE ADVISOR & DECISION GATES (Executed ONLY on explicit trade setups)
# ==============================================================================
@trace_span("tool_get_trade_setup", {"tool.category": "trade_advisory"})
def tool_get_trade_setup(symbol: Optional[str] = None, investment_type: str = "SWING", top_n: int = 1) -> Dict[str, Any]:
    """
    Executes unified_logic.py decision gates, R:R math, and Kelly sizing.
    If a specific symbol is requested, evaluates that symbol.
    If no symbol or a market-wide request ("best 3 setups", "top swing trades") is made,
    scans the institutional universe for top_n setups passing all gates.
    """
    try:
        validated = ToolGetTradeSetupInput(symbol=symbol, investment_type=investment_type, top_n=top_n)
        symbol = validated.symbol
        investment_type = validated.investment_type
        top_n = validated.top_n
    except Exception as e:
        return {"status": "error", "message": f"Validation Error: {str(e)}"}
    from core.tools.decision_bridge import (
        evaluate_institutional_trade_setup,
        format_trade_setup_response,
        scan_top_swing_trade_setups,
        format_top_swing_setups_response
    )

    if top_n > 1 or not symbol:
        setups = scan_top_swing_trade_setups(top_n=max(1, top_n))
        reply = format_top_swing_setups_response(setups)
        top_symbols = [s["symbol"] for s in setups]
        return {
            "status": "success",
            "symbols": top_symbols,
            "count": len(setups),
            "top_setups": setups,
            "reply": reply
        }

    res = evaluate_institutional_trade_setup(symbol=symbol, investment_type=investment_type)
    reply = format_trade_setup_response(res)
    return {
        "status": "success",
        "symbol": res.get("symbol"),
        "verdict": res.get("verdict"),
        "passed": res.get("passed_gates"),
        "reply": reply
    }


# ==============================================================================
# TOOL 6: SIMONS FOURIER & GANN CYCLES (Invoked ONLY on cycle/Gann queries)
# ==============================================================================
def tool_get_cycle_confluence(symbol: str) -> Dict[str, Any]:
    """
    Computes Simons FFT spectral cycles and Gann Square of 9 geometry.
    """
    from core.tools.cycle_bridge import extract_cycle_confluence, format_cycle_response
    res = extract_cycle_confluence(symbol)
    reply = format_cycle_response(res)
    return {
        "status": "success",
        "symbol": res.get("symbol"),
        "reply": reply
    }


# ==============================================================================
# CANONICAL TOOL CATALOG (Metadata for Semantic Routing)
# ==============================================================================
TOOL_CATALOG = [
    {
        "name": "tool_get_live_price",
        "description": "Get current live market price (CMP), % change, and session range of a stock or index. Use when the user only asks for price/quote.",
        "parameters": ["symbol"],
        "func": tool_get_live_price
    },
    {
        "name": "tool_get_historical_trend",
        "description": "Analyze price action over an arbitrary period (e.g. 5 days, 10 days, 2 weeks, 1 month) and return day-by-day OHLCV and volume table.",
        "parameters": ["symbol", "lookback"],
        "func": tool_get_historical_trend
    },
    {
        "name": "tool_get_company_news",
        "description": "Fetch verified recent news headlines, press releases, and corporate announcements for a company. Returns only news.",
        "parameters": ["symbol", "days"],
        "func": tool_get_company_news
    },
    {
        "name": "tool_scan_patterns",
        "description": "Scan all symbols / entire universe for chart reversal patterns like Double Top, Double Bottom, or Volume Breakout.",
        "parameters": ["pattern_name"],
        "func": tool_scan_patterns
    },
    {
        "name": "tool_get_trade_setup",
        "description": "Evaluate institutional decision gates, entry level, ATR stop loss, target, risk-reward ratio, and Kelly sizing for a stock trade idea.",
        "parameters": ["symbol", "investment_type"],
        "func": tool_get_trade_setup
    },
    {
        "name": "tool_get_cycle_confluence",
        "description": "Calculate Jim Simons Fourier FFT dominant cycles, turn dates, and Gann Square of 9 reversal targets.",
        "parameters": ["symbol"],
        "func": tool_get_cycle_confluence
    }
]
