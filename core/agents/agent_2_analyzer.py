import re
"""
Agent 2: Quantitative, Extrema & Risk Specialist (Institutional Grade)
- Upgraded with Institutional Deliverables:
  1. Actionable Trade Execution Box (Trigger, Invalidation, Targets T1/T2, Risk-to-Reward).
  2. Multi-Confluence Pivot Integration (Queries pivot_levels from market_data_v2.db).
  3. Algorithmic Momentum Divergence Detector (RSI peaks vs Price peaks).
  4. Volume Spread Analysis & Institutional Volume Anomaly checks.
  5. Delivery Volume Conviction & FII/DII Net Open Interest context.
- Dual-Panel Interactive Candlestick + Volume Plotly charts.
- Pure Python (No LangChain/LangGraph).
"""

import os
import math
import json
import sqlite3
from pathlib import Path
from typing import Dict, Any, Optional, List
import pandas as pd
import numpy as np
import yfinance as yf
from scipy.signal import find_peaks
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from groq import Groq
from dotenv import load_dotenv

load_dotenv()

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
DB_PATH = ROOT_DIR / "market_data_v2.db"
GROQ_MODEL = "openai/gpt-oss-120b"


def load_history_df(symbol: str, period: str = "3mo") -> pd.DataFrame:
    """Loads historical OHLCV DataFrame from local database (market_data_v2.db) with yfinance fallback."""
    clean = symbol.strip().upper()
    if clean.endswith(".NS") or clean.endswith(".BO"):
        clean = clean.split(".")[0]

    # Calculate exact row count with a 25-day warmup buffer for indicators
    p_lower = str(period).lower().strip()
    match_d = re.match(r"^(\d+)\s*d$", p_lower)
    if match_d:
        req_days = int(match_d.group(1))
        max_rows = max(req_days + 25, 30)
    else:
        days_map = {"1mo": 45, "3mo": 100, "6mo": 190, "1y": 375, "2y": 750}
        max_rows = days_map.get(p_lower, 100)

    # 1. Query Local DB (Primary Source of Truth)
    if DB_PATH.exists():
        try:
            conn = sqlite3.connect(str(DB_PATH))
            q = """
                SELECT trade_date as Date, open as Open, high as High, low as Low, close as Close, volume as Volume, deliverable_pct 
                FROM daily_prices 
                WHERE symbol = ? 
                ORDER BY trade_date DESC LIMIT ?
            """
            df = pd.read_sql_query(q, conn, params=(clean, max_rows))
            conn.close()
            if not df.empty and len(df) >= 3:
                df['Date'] = pd.to_datetime(df['Date'])
                df.sort_values('Date', inplace=True)
                df.set_index('Date', inplace=True)
                return df
        except Exception:
            pass

    # 2. Fallback to yfinance
    yf_sym = clean
    if not yf_sym.endswith(".NS") and not yf_sym.startswith("^") and yf_sym not in ["GC=F", "CL=F", "SI=F"]:
        yf_sym = f"{clean}.NS"
    try:
        t = yf.Ticker(yf_sym)
        df_yf = t.history(period=period, interval="1d")
        if not df_yf.empty and len(df_yf) >= 15:
            return df_yf.dropna(subset=["Close"]).copy()
    except Exception:
        pass

    return pd.DataFrame()


def calculate_rsi(series: pd.Series, period: int = 14) -> float:
    """Wilder's 14-period Relative Strength Index."""
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1/period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss
    rsi_series = 100 - (100 / (1 + rs))
    latest_rsi = float(rsi_series.dropna().iloc[-1])
    return round(latest_rsi, 2)


def detect_rsi_divergences(df: pd.DataFrame) -> str:
    """Detects Bullish or Bearish divergence between price peaks/troughs and 14-day RSI."""
    if len(df) < 20:
        return "No Divergence (Insufficient data)"
        
    delta = df['Close'].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss
    rsi = (100 - (100 / (1 + rs))).dropna()
    
    closes = df.loc[rsi.index, 'Close'].values
    rsi_vals = rsi.values
    
    # Bearish Divergence: Price Higher High, RSI Lower High
    price_peaks, _ = find_peaks(closes, distance=5)
    if len(price_peaks) >= 2:
        p1, p2 = price_peaks[-2], price_peaks[-1]
        if closes[p2] > closes[p1] and rsi_vals[p2] < rsi_vals[p1] - 2:
            return f"⚠️ Bearish Divergence: Price printed higher swing high (₹{closes[p2]:,.2f} vs ₹{closes[p1]:,.2f}) while RSI weakened ({rsi_vals[p2]:.1f} vs {rsi_vals[p1]:.1f}). Momentum exhaustion alert."
            
    # Bullish Divergence: Price Lower Low, RSI Higher Low
    price_troughs, _ = find_peaks(-closes, distance=5)
    if len(price_troughs) >= 2:
        t1, t2 = price_troughs[-2], price_troughs[-1]
        if closes[t2] < closes[t1] and rsi_vals[t2] > rsi_vals[t1] + 2:
            return f"🟢 Bullish Divergence: Price formed lower swing low (₹{closes[t2]:,.2f} vs ₹{closes[t1]:,.2f}) while RSI formed higher low ({rsi_vals[t2]:.1f} vs {rsi_vals[t1]:.1f}). Upside reversal setup."

    return "No active momentum divergence (RSI aligns with prevailing price structure)"


def query_institutional_context(symbol: str) -> Dict[str, Any]:
    """Queries DB for proprietary pivot levels, volume anomalies, delivery %, and FII/DII positioning."""
    clean = symbol.strip().upper().replace(".NS", "").replace(".BO", "")
    info = {
        "confluence_pivots": [],
        "volume_anomalies": [],
        "delivery_pct": None,
        "fii_sentiment": None
    }
    if not DB_PATH.exists():
        return info

    try:
        conn = sqlite3.connect(str(DB_PATH))
        c = conn.cursor()

        # 1. Pivot Levels from proprietary engine
        pivots = c.execute(
            "SELECT label, pivot_price, description FROM pivot_levels WHERE symbol = ? LIMIT 6",
            (clean,)
        ).fetchall()
        info["confluence_pivots"] = [f"{p[0]}: ₹{p[1]:,.2f} ({p[2]})" for p in pivots]

        # 2. Volume Anomalies
        anomalies = c.execute(
            "SELECT trade_date, vol_ratio, signal, candle_type FROM volume_anomalies "
            "WHERE symbol = ? ORDER BY trade_date DESC LIMIT 3",
            (clean,)
        ).fetchall()
        info["volume_anomalies"] = [f"{a[0]}: {a[2]}x volume anomaly ({a[1]}, {a[3]})" for a in anomalies]

        # 3. Delivery % from daily_prices
        deliv = c.execute(
            "SELECT deliverable_pct FROM daily_prices WHERE symbol = ? AND deliverable_pct IS NOT NULL "
            "ORDER BY trade_date DESC LIMIT 1",
            (clean,)
        ).fetchone()
        if deliv and deliv[0] is not None:
            info["delivery_pct"] = round(float(deliv[0]), 2)

        # 4. FII / DII Index Positioning from participant_oi
        fii = c.execute(
            "SELECT trade_date, future_index_long, future_index_short FROM participant_oi "
            "WHERE client_type = 'FII' ORDER BY trade_date DESC LIMIT 1"
        ).fetchone()
        if fii and fii[1] and fii[2]:
            ratio = round(fii[1] / fii[2], 2)
            bias = "Bullish (>1.2)" if ratio > 1.2 else ("Bearish (<0.8)" if ratio < 0.8 else "Neutral")
            info["fii_sentiment"] = f"FII Index Long/Short Ratio: {ratio} ({bias}) as of {fii[0]}"

        conn.close()
    except Exception:
        pass

    return info


def calculate_stock_metrics(df: pd.DataFrame, ticker: str, focus_days: Optional[int] = None) -> Dict[str, Any]:
    """Computes full quantitative risk, volatility, pivots, and divergence metrics."""
    if len(df) < 3 or "Close" not in df.columns:
        raise ValueError(f"Insufficient historical data for {ticker} (minimum 3 days needed).")

    df = df[df["Close"].notna() & (df["Close"] > 0)].copy()
    returns = df["Close"].pct_change().dropna()

    start_close = float(df["Close"].iloc[0])
    end_close = float(df["Close"].iloc[-1])

    # Drawdown & Volatility
    running_peak = df["Close"].cummax()
    drawdown = (df["Close"] / running_peak) - 1.0
    max_drawdown = float(drawdown.min())

    daily_vol = float(returns.std())
    annualized_vol = daily_vol * math.sqrt(252)

    # Technical Indicators
    current_rsi = calculate_rsi(df["Close"], period=14)
    sma_20 = round(float(df["Close"].rolling(20).mean().dropna().iloc[-1]), 2) if len(df) >= 20 else None
    sma_50 = round(float(df["Close"].rolling(50).mean().dropna().iloc[-1]), 2) if len(df) >= 50 else None

    # Swing Support & Resistance
    low_col = df["Low"] if "Low" in df.columns else df["Close"]
    high_col = df["High"] if "High" in df.columns else df["Close"]
    swing_support = round(float(low_col.iloc[-20:].min()), 2) if len(df) >= 5 else round(float(low_col.min()), 2)
    swing_resistance = round(float(high_col.iloc[-20:].max()), 2) if len(df) >= 5 else round(float(high_col.max()), 2)

    # Momentum Divergence
    divergence_info = detect_rsi_divergences(df)

    # Proprietary DB Intelligence
    inst_context = query_institutional_context(ticker)

    # Build granular recent sessions breakdown for trader focus
    slice_count = focus_days if (focus_days and focus_days <= len(df)) else min(10, len(df))
    recent_slice = df.iloc[-slice_count:].copy()
    recent_sessions = []
    for dt, row in recent_slice.iterrows():
        pct_chg = round(float(returns.loc[dt] * 100), 2) if dt in returns.index else 0.0
        deliv = round(float(row["deliverable_pct"]), 1) if ("deliverable_pct" in row and pd.notna(row["deliverable_pct"])) else None
        recent_sessions.append({
            "date": dt.strftime("%Y-%m-%d"),
            "open": round(float(row["Open"]), 2),
            "high": round(float(row["High"]), 2),
            "low": round(float(row["Low"]), 2),
            "close": round(float(row["Close"]), 2),
            "pct_change": pct_chg,
            "volume": int(row["Volume"]) if pd.notna(row["Volume"]) else 0,
            "deliverable_pct": deliv
        })

    # Execution levels calculation
    risk_per_share = round(max(end_close - swing_support, end_close * 0.015), 2)
    target_1 = round(end_close + (risk_per_share * 1.5), 2)
    target_2 = round(end_close + (risk_per_share * 2.5), 2)
    rr_ratio = "1 : 1.5 to 1 : 2.5"

    return {
        "recent_sessions": recent_sessions,
        "focus_days": slice_count,
        "ticker": ticker,
        "start_date": df.index[0].strftime("%Y-%m-%d"),
        "end_date": df.index[-1].strftime("%Y-%m-%d"),
        "trading_days": int(len(df)),
        "start_price": round(start_close, 2),
        "latest_price": round(end_close, 2),
        "total_return_pct": round(((end_close / start_close) - 1.0) * 100, 2),
        "avg_daily_return_pct": round(float(returns.mean()) * 100, 4),
        "annualized_volatility_pct": round(annualized_vol * 100, 2),
        "max_drawdown_pct": round(max_drawdown * 100, 2),
        "current_rsi_14": current_rsi,
        "sma_20": sma_20,
        "sma_50": sma_50,
        "swing_support": swing_support,
        "swing_resistance": swing_resistance,
        "divergence": divergence_info,
        "confluence_pivots": inst_context.get("confluence_pivots", []),
        "volume_anomalies": inst_context.get("volume_anomalies", []),
        "delivery_pct": inst_context.get("delivery_pct"),
        "fii_sentiment": inst_context.get("fii_sentiment"),
        "trade_execution_setup": {
            "entry_trigger": f"Sustain above ₹{end_close:,.2f}",
            "stop_loss_invalidation": f"₹{swing_support:,.2f} (Daily close below swing low)",
            "target_1": f"₹{target_1:,.2f}",
            "target_2": f"₹{target_2:,.2f}",
            "risk_reward": rr_ratio
        },
        "positive_days": int((returns > 0).sum()),
        "negative_days": int((returns < 0).sum()),
        "best_day_pct": round(float(returns.max()) * 100, 2),
        "worst_day_pct": round(float(returns.min()) * 100, 2)
    }


def generate_candlestick_chart(
    df: pd.DataFrame,
    ticker: str,
    pattern_annotations: Optional[List[Dict[str, Any]]] = None,
    support_level: Optional[float] = None,
    resistance_level: Optional[float] = None
) -> Dict[str, Any]:
    """Builds a dual-panel interactive Plotly Candlestick + Volume Chart."""
    df_plot = df.copy()
    dates = df_plot.index.strftime("%Y-%m-%d").tolist()

    fig = make_subplots(
        rows=2, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        subplot_titles=(f"📈 {ticker} Candlestick & Confluence Pivots", "📊 Trading Volume"),
        row_heights=[0.72, 0.28]
    )

    # Candlestick Trace
    fig.add_trace(
        go.Candlestick(
            x=dates,
            open=[float(x) for x in df_plot['Open']],
            high=[float(x) for x in df_plot['High']],
            low=[float(x) for x in df_plot['Low']],
            close=[float(x) for x in df_plot['Close']],
            name="OHLC",
            increasing_line_color='#26a69a',
            decreasing_line_color='#ef5350'
        ),
        row=1, col=1
    )

    # 20 SMA
    if len(df_plot) >= 20:
        sma_20_vals = df_plot['Close'].rolling(20).mean()
        fig.add_trace(
            go.Scatter(
                x=dates,
                y=[float(x) if pd.notna(x) else None for x in sma_20_vals],
                mode='lines',
                name='20 SMA',
                line=dict(color='#ff9800', width=1.5)
            ),
            row=1, col=1
        )

    # Support & Resistance Horizontal Reference Lines
    if support_level:
        fig.add_hline(
            y=support_level, line_dash="dash", line_color="#00e676",
            annotation_text=f"Support (₹{support_level:,.2f})", annotation_position="bottom right",
            row=1, col=1
        )
    if resistance_level:
        fig.add_hline(
            y=resistance_level, line_dash="dash", line_color="#ff5252",
            annotation_text=f"Resistance (₹{resistance_level:,.2f})", annotation_position="top right",
            row=1, col=1
        )

    # Annotations
    if pattern_annotations:
        for ann in pattern_annotations:
            fig.add_annotation(
                x=ann["x"], y=ann["y"], text=ann["text"], showarrow=True, arrowhead=2,
                font=dict(size=11, color="#ffffff"), bgcolor=ann.get("bgcolor", "#21262d"),
                bordercolor=ann.get("color", "#ffa726"), borderwidth=1.5, row=1, col=1
            )

    # Volume Subplot
    vol_colors = ['#26a69a' if c >= o else '#ef5350' for c, o in zip(df_plot['Close'], df_plot['Open'])]
    fig.add_trace(
        go.Bar(
            x=dates,
            y=[int(float(v)) if pd.notna(v) and v is not None else 0 for v in df_plot['Volume']],
            name="Volume",
            marker_color=vol_colors,
            opacity=0.85
        ),
        row=2, col=1
    )

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#0e1117",
        plot_bgcolor="#161b22",
        margin=dict(l=10, r=10, t=30, b=10),
        xaxis_rangeslider_visible=False,
        height=520,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
    )

    return fig.to_dict()


def verify_reversal_pattern(
    ticker: str,
    pattern_name: str = "double_top",
    period: str = "3mo",
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
) -> Dict[str, Any]:
    """Algorithmic pattern recognition on price-volume history with local DB priority and custom date-range slicing."""
    clean_ticker = ticker.strip().upper().replace(".NS", "").replace(".BO", "")

    df = load_history_df(clean_ticker, period=period)
    
    # Apply custom date-range slicing if provided
    if start_date and end_date and not df.empty:
        try:
            df = df.loc[start_date:end_date].copy()
        except Exception:
            pass

    if df.empty or len(df) < 4:
        return {
            "status": "error",
            "ticker": clean_ticker,
            "error": f"Insufficient trading days found for '{clean_ticker}' in the requested window ({len(df)} days found; minimum 4 required)."
        }

    highs = df['High'].values
    lows = df['Low'].values
    closes = df['Close'].values
    volumes = df['Volume'].values
    dates = df.index.strftime("%Y-%m-%d").tolist()
    avg_vol = float(np.mean(volumes[-20:])) if len(volumes) >= 20 else float(np.mean(volumes))

    norm_pattern = pattern_name.lower().replace(" ", "_").replace("-", "_")

    # 1. DOUBLE BOTTOM DETECTION (Bullish Reversal: W-Shape)
    if "bottom" in norm_pattern:
        # Find local troughs (peaks on inverted lows)
        trough_indices, _ = find_peaks(-lows, distance=4)
        if len(trough_indices) >= 2:
            prominent = sorted(trough_indices, key=lambda idx: lows[idx])[:3]
            prominent = sorted(prominent)
            t1_idx, t2_idx = prominent[0], prominent[1]

            t1_price, t1_date, t1_vol = float(lows[t1_idx]), dates[t1_idx], int(volumes[t1_idx])
            t2_price, t2_date, t2_vol = float(lows[t2_idx]), dates[t2_idx], int(volumes[t2_idx])

            price_diff_pct = round(abs(t1_price - t2_price) / max(t1_price, t2_price) * 100, 2)
            vol_change_pct = round(((t2_vol - t1_vol) / t1_vol) * 100, 2) if t1_vol > 0 else 0.0

            # Intervening High (Neckline resistance)
            neck_idx = t1_idx + int(np.argmax(highs[t1_idx:t2_idx + 1]))
            neck_price = float(highs[neck_idx])
            neck_date = dates[neck_idx]

            post_t2_closes = closes[t2_idx:]
            post_t2_vols = volumes[t2_idx:]
            post_t2_dates = dates[t2_idx:]

            breakout_confirmed = False
            breakout_date = None
            vol_expanded = False

            for c_val, v_val, d_str in zip(post_t2_closes, post_t2_vols, post_t2_dates):
                if c_val > neck_price:
                    breakout_confirmed = True
                    breakout_date = d_str
                    vol_expanded = (v_val > avg_vol)
                    break

            pattern_height = neck_price - min(t1_price, t2_price)
            upside_target = round(neck_price + pattern_height, 2)

            is_valid_db = price_diff_pct <= 4.5
            annotations = [
                {"x": t1_date, "y": t1_price, "text": f"Trough 1: ₹{t1_price:,.2f}", "color": "#10b981"},
                {"x": t2_date, "y": t2_price, "text": f"Trough 2: ₹{t2_price:,.2f} ({vol_change_pct:+.1f}% vol)", "color": "#34d399"},
                {"x": neck_date, "y": neck_price, "text": f"Neckline: ₹{neck_price:,.2f}", "color": "#38bdf8"}
            ]

            chart_fig = generate_candlestick_chart(
                df, clean_ticker,
                pattern_annotations=annotations,
                support_level=min(t1_price, t2_price),
                resistance_level=neck_price
            )

            if is_valid_db and breakout_confirmed:
                verdict = "CONFIRMED DOUBLE BOTTOM REVERSAL"
                confidence = "High (Confirmed with Neckline Breakout)" if vol_expanded else "Moderate"
            elif is_valid_db:
                verdict = "POTENTIAL / DEVELOPING DOUBLE BOTTOM"
                confidence = "Watchlist (Troughs formed; awaiting decisive neckline breakout)"
            else:
                verdict = "NO CONFIRMED REVERSAL PATTERN"
                confidence = "Price Extrema deviation exceeds tolerance"

            return {
                "status": "success",
                "ticker": clean_ticker,
                "pattern": "Double Bottom",
                "verdict": verdict,
                "confidence": confidence,
                "trough_1": {"date": t1_date, "price": t1_price, "volume": t1_vol},
                "trough_2": {"date": t2_date, "price": t2_price, "volume": t2_vol},
                "neckline": {"date": neck_date, "price": neck_price},
                "price_diff_pct": price_diff_pct,
                "volume_change_on_peak_2_pct": vol_change_pct,
                "breakout_confirmed": breakout_confirmed,
                "breakdown_confirmed": breakout_confirmed,
                "breakdown_date": breakout_date,
                "vol_expanded_on_breakdown": vol_expanded,
                "downside_target": upside_target,
                "upside_target": upside_target,
                "chart_fig": chart_fig
            }

    # 2. DOUBLE TOP DETECTION (Bearish Reversal: M-Shape)
    if "top" in norm_pattern or norm_pattern in ["double", "reversal"]:
        peak_indices, _ = find_peaks(highs, distance=4)
        if len(peak_indices) >= 2:
            prominent = sorted(peak_indices, key=lambda idx: highs[idx], reverse=True)[:3]
            prominent = sorted(prominent)
            p1_idx, p2_idx = prominent[0], prominent[1]

            p1_price, p1_date, p1_vol = float(highs[p1_idx]), dates[p1_idx], int(volumes[p1_idx])
            p2_price, p2_date, p2_vol = float(highs[p2_idx]), dates[p2_idx], int(volumes[p2_idx])

            price_diff_pct = round(abs(p1_price - p2_price) / max(p1_price, p2_price) * 100, 2)
            vol_change_pct = round(((p2_vol - p1_vol) / p1_vol) * 100, 2) if p1_vol > 0 else 0.0

            neck_idx = p1_idx + int(np.argmin(lows[p1_idx:p2_idx + 1]))
            neck_price = float(lows[neck_idx])
            neck_date = dates[neck_idx]

            post_p2_closes = closes[p2_idx:]
            post_p2_vols = volumes[p2_idx:]
            post_p2_dates = dates[p2_idx:]

            breakdown_confirmed = False
            breakdown_date = None
            vol_expanded = False

            for c_val, v_val, d_str in zip(post_p2_closes, post_p2_vols, post_p2_dates):
                if c_val < neck_price:
                    breakdown_confirmed = True
                    breakdown_date = d_str
                    vol_expanded = (v_val > avg_vol)
                    break

            pattern_height = p1_price - neck_price
            downside_target = round(neck_price - pattern_height, 2)

            is_valid_dt = price_diff_pct <= 4.5
            annotations = [
                {"x": p1_date, "y": p1_price, "text": f"Peak 1: ₹{p1_price:,.2f}", "color": "#f59e0b"},
                {"x": p2_date, "y": p2_price, "text": f"Peak 2: ₹{p2_price:,.2f} ({vol_change_pct:+.1f}% vol)", "color": "#ef5350"},
                {"x": neck_date, "y": neck_price, "text": f"Neckline: ₹{neck_price:,.2f}", "color": "#38bdf8"}
            ]

            chart_fig = generate_candlestick_chart(
                df, clean_ticker,
                pattern_annotations=annotations,
                support_level=neck_price,
                resistance_level=max(p1_price, p2_price)
            )

            if is_valid_dt and breakdown_confirmed:
                verdict = "CONFIRMED DOUBLE TOP REVERSAL"
                confidence = "High (Confirmed with Neckline Breakdown)" if vol_expanded else "Moderate"
            elif is_valid_dt:
                verdict = "POTENTIAL / DEVELOPING DOUBLE TOP"
                confidence = "Watchlist (Peaks formed; awaiting decisive neckline breakdown)"
            else:
                verdict = "NO CONFIRMED REVERSAL PATTERN"
                confidence = "Price Extrema deviation exceeds tolerance"

            return {
                "status": "success",
                "ticker": clean_ticker,
                "pattern": "Double Top",
                "verdict": verdict,
                "confidence": confidence,
                "peak_1": {"date": p1_date, "price": p1_price, "volume": p1_vol},
                "peak_2": {"date": p2_date, "price": p2_price, "volume": p2_vol},
                "neckline": {"date": neck_date, "price": neck_price},
                "price_diff_pct": price_diff_pct,
                "volume_change_on_peak_2_pct": vol_change_pct,
                "breakdown_confirmed": breakdown_confirmed,
                "breakdown_date": breakdown_date,
                "vol_expanded_on_breakdown": vol_expanded,
                "downside_target": downside_target,
                "chart_fig": chart_fig
            }

    # Fallback standard chart
    return {
        "status": "success",
        "ticker": clean_ticker,
        "pattern": pattern_name,
        "verdict": "NO ACTIVE REVERSAL DETECTED",
        "confidence": "Standard consolidation",
        "chart_fig": generate_candlestick_chart(df, clean_ticker)
    }


def analyze_stock(
    ticker: str,
    period: str = "3mo",
    api_key: Optional[str] = None
) -> Dict[str, Any]:
    """Performs institutional quantitative risk analysis with local DB priority."""
    clean_ticker = ticker.strip().upper().replace(".NS", "").replace(".BO", "")

    try:
        df = load_history_df(clean_ticker, period=period)
        if df.empty:
            return {
                "status": "error",
                "ticker": clean_ticker,
                "error": f"No historical market data found for '{clean_ticker}' in database or live feeds."
            }

        # Detect if custom day count was specified (e.g. 5d, 10d)
        focus_days_val = None
        match_p = re.match(r"^(\d+)\s*d$", str(period).lower().strip())
        if match_p:
            focus_days_val = int(match_p.group(1))

        metrics = calculate_stock_metrics(df, clean_ticker, focus_days=focus_days_val)
        metrics["period"] = period
    except Exception as e:
        return {
            "status": "error",
            "ticker": clean_ticker,
            "error": f"Historical calculation failed: {str(e)}"
        }

    groq_api_key = api_key or os.getenv("GROQ_API_KEY")
    if not groq_api_key:
        return {"status": "error", "ticker": clean_ticker, "error": "GROQ_API_KEY is not set."}

    system_prompt = """You are an institutional chief market strategist providing an executive briefing for short-term, swing, and positional traders.
Base your statements strictly on the calculated metrics, volume spread data, and divergence inputs.

STRUCTURE YOUR BRIEFING EXACTLY AS FOLLOWS:
### 1. 📅 Day-by-Day Price & Volume Action (Last {N} Sessions)
- Render a concise Markdown table with columns: `Date | Open | High | Low | Close (₹) | Chg % | Volume | Delivery %` using the `recent_sessions` data.
- State whether the requested period shows higher highs / higher lows (accumulation) or lower highs / lower lows (distribution).

### 2. Market Structure & Wyckoff Regime
- State prevailing market structure (e.g. Bullish Markup, Consolidation Range, Distribution, or Markdown).
- Price position vs. 20 SMA & 50 SMA.

### 3. Momentum & Divergence Detection
- 14-Day RSI reading and tactical zone.
- Report exact momentum divergence findings (State clearly if Bullish/Bearish Divergence exists or if momentum aligns).

### 4. Institutional Conviction (Delivery & Volume Spread)
- Delivery Percentage: (e.g., Delivery % > 40% = Strong Institutional Delivery vs. Speculative churn).
- Volume Anomalies / VSA signals from supplied data.
- FII/DII Net Index Positioning ratio if available.

### 5. Proprietary Confluence & Pivot Levels
- Report nearest Confluence Pivot levels (ATH/ATL/ZigZag pivots).
- 20-Day Swing Support & Swing Resistance.

### 6. 🎯 Actionable Swing Execution Setup
- **Bias:** Bullish / Bearish / Range-Bound
- **Entry Trigger:** Exact breakout/pullback price condition.
- **Stop Loss / Invalidation:** Exact price level below swing support.
- **Target 1 & Target 2:** Exact mathematical projection levels.
- **Risk : Reward:** State calculated ratio.
"""

    user_prompt = f"Analyze the following calculated metrics and institutional inputs for {clean_ticker}:\n\n{json.dumps(metrics, indent=2)}"

    try:
        client = Groq(api_key=groq_api_key)
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.2,
            max_tokens=1100
        )
        report_text = response.choices[0].message.content
        usage = getattr(response, "usage", None)
        token_usage = {
            "prompt_tokens": getattr(usage, "prompt_tokens", 0) if usage else 0,
            "completion_tokens": getattr(usage, "completion_tokens", 0) if usage else 0,
            "total_tokens": getattr(usage, "total_tokens", 0) if usage else 0,
        }

        # Dual-panel Candlestick + Volume chart
        chart_fig = generate_candlestick_chart(
            df,
            clean_ticker,
            support_level=metrics.get("swing_support"),
            resistance_level=metrics.get("swing_resistance")
        )

        return {
            "status": "success",
            "ticker": clean_ticker,
            "period": period,
            "metrics": metrics,
            "report": report_text,
            "chart_fig": chart_fig,
            "token_usage": token_usage
        }

    except Exception as e:
        return {
            "status": "error",
            "ticker": clean_ticker,
            "metrics": metrics,
            "error": f"Groq report generation failed: {str(e)}"
        }
