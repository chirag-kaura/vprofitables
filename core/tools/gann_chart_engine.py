import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from typing import List, Dict, Any, Optional

def generate_gann_reversal_chart(
    df: pd.DataFrame,
    ticker: str,
    sq9_levels_list: List[Any], # list of Sq9Level objects or dicts
    reversal_dates_list: List[Any], # list of GannCycleDate objects or dicts
    pivot_price: Optional[float] = None,
    pivot_date_str: Optional[str] = None
) -> Dict[str, Any]:
    """
    Builds a dual-panel interactive Plotly Candlestick Chart marked with:
    1. Horizontal dashed Cardinal & Ordinal Square of 9 support & resistance price bands.
    2. Vertical dashed highlight lines & annotations for Gann natural cycle reversal days.
    """
    df_plot = df.copy()
    dates = df_plot.index.strftime("%Y-%m-%d").tolist()

    fig = make_subplots(
        rows=2, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        subplot_titles=(f"📐 {ticker} — Gann Reversal Days & Square of 9 Levels", "📊 Trading Volume"),
        row_heights=[0.74, 0.26]
    )

    # 1. Candlestick Trace
    fig.add_trace(
        go.Candlestick(
            x=dates,
            open=[float(x) for x in df_plot['Open']],
            high=[float(x) for x in df_plot['High']],
            low=[float(x) for x in df_plot['Low']],
            close=[float(x) for x in df_plot['Close']],
            name="Price (OHLC)",
            increasing_line_color="#10b981",
            decreasing_line_color="#ef4444"
        ),
        row=1, col=1
    )

    # 2. Volume Trace
    vol_colors = [
        "#10b981" if float(df_plot['Close'].iloc[i]) >= float(df_plot['Open'].iloc[i]) else "#ef4444"
        for i in range(len(df_plot))
    ]
    fig.add_trace(
        go.Bar(
            x=dates,
            y=[float(x) for x in df_plot['Volume']],
            name="Volume",
            marker_color=vol_colors,
            opacity=0.65
        ),
        row=2, col=1
    )

    # 3. Add Horizontal Square of 9 Price Level Bands
    sq_colors = ["#38bdf8", "#818cf8", "#c084fc", "#f43f5e"]
    for idx, lvl in enumerate(sq9_levels_list[:4]):
        deg = getattr(lvl, "rotation", None) or getattr(lvl, "degree", f"L{idx+1}")
        above_val = getattr(lvl, "above", None)
        below_val = getattr(lvl, "below", None)
        color = sq_colors[idx % len(sq_colors)]

        if above_val:
            fig.add_hline(
                y=float(above_val),
                line_dash="dot",
                line_color=color,
                line_width=1.5,
                annotation_text=f"Sq9 +{deg}: ₹{above_val:,.1f}",
                annotation_position="top right",
                annotation_font=dict(size=10, color=color),
                row=1, col=1
            )
        if below_val:
            fig.add_hline(
                y=float(below_val),
                line_dash="dot",
                line_color=color,
                line_width=1.5,
                annotation_text=f"Sq9 -{deg}: ₹{below_val:,.1f}",
                annotation_position="bottom right",
                annotation_font=dict(size=10, color=color),
                row=1, col=1
            )

    # 4. Add Vertical Lines for Gann Reversal Dates that fall within the chart or near forward edge
    chart_start = dates[0]
    chart_end = dates[-1]

    for cycle in reversal_dates_list[:4]:
        dt_obj = getattr(cycle, "calendar_date", None)
        c_label = getattr(cycle, "cycle_name", "Gann Turn")
        if dt_obj:
            dt_str = dt_obj.strftime("%Y-%m-%d")
            # If the reversal date is within historical range, plot vertical line
            if chart_start <= dt_str <= chart_end:
                fig.add_vline(
                    x=dt_str,
                    line_dash="dash",
                    line_color="#f59e0b",
                    line_width=2,
                    annotation_text=f"Turn ({c_label})",
                    annotation_position="top left",
                    annotation_font=dict(size=10, color="#f59e0b"),
                    row=1, col=1
                )

    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="#090d16",
        plot_bgcolor="#090d16",
        xaxis_rangeslider_visible=False,
        showlegend=False,
        margin=dict(l=45, r=25, t=35, b=25),
        height=420
    )

    return fig.to_dict()
