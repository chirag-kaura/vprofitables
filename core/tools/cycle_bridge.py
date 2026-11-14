"""
core/tools/cycle_bridge.py
==========================
Stage 3: Simons Fourier & Gann Cycle Confluence Bridge.

Bridges:
1. Simons Fourier FFT Spectral Decomposition (core/quant_engine.py).
2. Gann Square of 9 angles + Time Cycles (core/gann_math.py).
3. Planetary Rulers and Astrological Confluences.
"""

from datetime import date, timedelta
from typing import Dict, Any, List, Optional
from core.agents.agent_1_price import resolve_nifty50_symbol
from core.quant_engine import fourier_cycle_analysis, get_price_series
from core.gann_math import sq9_levels, time_cycles_from_pivot


def extract_cycle_confluence(symbol: str) -> Dict[str, Any]:
    """
    Extracts Simons dominant Fourier cycles and Gann Square of 9 geometry.
    """
    resolved = resolve_nifty50_symbol(symbol) or symbol.strip().upper()
    yf_ticker = f"{resolved}.NS" if not resolved.endswith(".NS") else resolved

    # Get historical price series (cached / fast)
    pdata = get_price_series(resolved, yf_ticker, years=5)
    if not pdata or len(pdata.get("closes", [])) < 60:
        return {
            "status": "error",
            "symbol": resolved,
            "error": f"Insufficient price series to compute Fourier cycles for {resolved}."
        }

    closes = pdata["closes"]
    dates = pdata["dates"]
    cmp_price = closes[-1]
    latest_date_str = dates[-1]

    # 1. Simons Fourier Analysis
    fourier_res = fourier_cycle_analysis(closes, top_n=4)
    dominant_cycles = []
    for c in fourier_res.get("dominant_cycles", []):
        d_peak = int(c.get("days_to_next_peak", 0))
        d_trough = int(c.get("days_to_next_trough", 0))
        
        target_trough_date = (date.today() + timedelta(days=d_trough)).isoformat()
        target_peak_date = (date.today() + timedelta(days=d_peak)).isoformat()

        dominant_cycles.append({
            "period_days": float(c.get("period_days", 0)),
            "strength_pct": float(c.get("strength_pct", 0)),
            "days_to_next_trough": d_trough,
            "days_to_next_peak": d_peak,
            "target_trough_date": target_trough_date,
            "target_peak_date": target_peak_date,
            "gann_label": c.get("gann_label", ""),
            "planetary_ruler": c.get("planetary_ruler", "")
        })

    # 2. Gann Square of 9 Levels
    sq_list = sq9_levels(cmp_price)
    sq9_targets = []
    for lvl in sq_list:
        sq9_targets.append({
            "degrees": lvl.degrees,
            "above_target": float(lvl.above),
            "below_support": float(lvl.below),
            "above_pct": float(lvl.above_pct),
            "below_pct": float(lvl.below_pct)
        })

    # 3. Time Cycles from Pivot
    time_cycles = []
    try:
        pivot_d = date.fromisoformat(latest_date_str)
        t_cycles = time_cycles_from_pivot(pivot_d, date.today())
        for tc in t_cycles[:4]:
            time_cycles.append({
                "target_date": str(tc.target_date),
                "cycle_days": tc.cycle_days,
                "days_remaining": tc.days_remaining
            })
    except Exception:
        pass

    return {
        "status": "success",
        "symbol": resolved,
        "as_of_date": latest_date_str,
        "cmp": cmp_price,
        "dominant_cycles": dominant_cycles,
        "sq9_targets": sq9_targets,
        "time_cycles": time_cycles
    }


def format_cycle_response(data: Dict[str, Any]) -> str:
    """Formats the Fourier & Gann cycle analysis into an institutional report."""
    if data.get("status") == "error":
        return f"⚠️ **Data Notice:** {data.get('error')}"

    sym = data["symbol"]
    cmp_p = data["cmp"]
    cycles = data.get("dominant_cycles", [])
    sq9 = data.get("sq9_targets", [])

    # Format Top Cycles Table
    c_lines = [
        "| Harmonic Period | Spectral Power | Cycle Phase / Target Date | Planetary Confluence |",
        "| :--- | :--- | :--- | :--- |"
    ]
    for c in cycles:
        if c["days_to_next_trough"] < c["days_to_next_peak"]:
            phase_str = f"⏳ **Trough Bottoming in {c['days_to_next_trough']}d** ({c['target_trough_date']})"
        else:
            phase_str = f"🚀 **Peak Expected in {c['days_to_next_peak']}d** ({c['target_peak_date']})"
        c_lines.append(
            f"| **{c['period_days']} Days** | **{c['strength_pct']:.1f}%** | {phase_str} | {c['gann_label']} / {c['planetary_ruler']} |"
        )
    cycle_table = "\n".join(c_lines)

    # Format Sq9 Levels Table
    sq_lines = [
        "| Spiral Angle | Resistance Target | Support Invalidation |",
        "| :--- | :--- | :--- |"
    ]
    for s in sq9:
        sq_lines.append(
            f"| **{s['degrees']}° Spiral** | ₹{s['above_target']:,.2f} (+{s['above_pct']}%) | ₹{s['below_support']:,.2f} (-{s['below_pct']}%) |"
        )
    sq_table = "\n".join(sq_lines)

    return f"""### 📐 Simons Fourier FFT & Gann Cycle Geometry: **{sym}** (CMP: ₹{cmp_p:,.2f})

---

#### 1️⃣ Jim Simons Fourier Spectral Decomposition (Dominant Cycles)
{cycle_table}

---

#### 2️⃣ W.D. Gann Square of 9 Mathematical Matrix
{sq_table}

---

#### 🎯 Cycle Synchronization Playbook
- **Next Reversal Window Confluence:** Dominant cycle bottom expected around **{cycles[0]['target_trough_date'] if cycles else 'Next 5-10 Days'}**.
- **Geometry Invalidation:** Break below the **90° support (₹{sq9[0]['below_support']:,.2f})** signals cycle failure.
"""
