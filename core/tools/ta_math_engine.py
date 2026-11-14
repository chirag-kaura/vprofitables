"""
core/tools/ta_math_engine.py
Deterministic mathematical tools for Agent 3.
Implements exact formula engines for:
1. W.D. Gann Square of 9 (arithmetic degree rotations 45°, 90°, 180°, 270°, 360°)
2. Classical Measured Move Targets (Double Bottom/Top, Head & Shoulders, Symmetrical Triangles)
3. Candlestick Morphological Validation (Hammer, Shooting Star, Engulfing body/wick ratios)
4. Ephemeris & Planetary Aspect Grounding (Active orb detection for live symbols)
"""

import math
from datetime import date, datetime
from typing import Dict, Any, List, Optional
from core.gann_math import sq9_levels, nearest_sq9
from core.aspects import get_all_planets, Aspect


def calculate_sq9_matrix(price: float) -> Dict[str, Any]:
    """
    Computes exact Gann Square of 9 angles for a given price.
    Returns +45°, +90°, +180°, +270°, +360° resistance and support levels.
    """
    if price <= 0:
        return {"status": "error", "message": "Price must be positive"}

    sqrt_p = math.sqrt(price)
    
    # Precise degree increments: 45° = 0.25, 90° = 0.5, 180° = 1.0, 270° = 1.5, 360° = 2.0
    rotations = [
        (45, 0.25),
        (90, 0.5),
        (135, 0.75),
        (180, 1.0),
        (225, 1.25),
        (270, 1.5),
        (315, 1.75),
        (360, 2.0),
    ]

    levels = []
    for deg, step in rotations:
        res = round((sqrt_p + step) ** 2, 2)
        sup = round(max(0.01, (sqrt_p - step) ** 2), 2)
        res_diff_pct = round(((res - price) / price) * 100, 2)
        sup_diff_pct = round(((price - sup) / price) * 100, 2)
        levels.append({
            "degrees": deg,
            "resistance": res,
            "resistance_pct": f"+{res_diff_pct}%",
            "support": sup,
            "support_pct": f"-{sup_diff_pct}%"
        })

    return {
        "status": "success",
        "anchor_price": price,
        "square_root": round(sqrt_p, 4),
        "primary_cardinal_180_resistance": round((sqrt_p + 1.0) ** 2, 2),
        "primary_cardinal_180_support": round(max(0.01, (sqrt_p - 1.0) ** 2), 2),
        "full_cycle_360_resistance": round((sqrt_p + 2.0) ** 2, 2),
        "full_cycle_360_support": round(max(0.01, (sqrt_p - 2.0) ** 2), 2),
        "rotations": levels
    }


def calculate_measured_move(
    pattern_type: str,
    breakout_price: float,
    pattern_height: float,
    neckline_price: Optional[float] = None
) -> Dict[str, Any]:
    """
    Computes Edwards & Magee measured moves for classical reversals and continuations.
    """
    pattern_upper = pattern_type.upper().strip()
    is_bullish = any(k in pattern_upper for k in ["BOTTOM", "INVERSE", "ASCENDING", "BULL"])

    if is_bullish:
        target_1 = round(breakout_price + pattern_height, 2)
        target_2 = round(breakout_price + (1.618 * pattern_height), 2)
        invalidation = round(breakout_price - (0.382 * pattern_height), 2) if neckline_price is None else round(neckline_price, 2)
    else:
        target_1 = round(max(0.01, breakout_price - pattern_height), 2)
        target_2 = round(max(0.01, breakout_price - (1.618 * pattern_height)), 2)
        invalidation = round(breakout_price + (0.382 * pattern_height), 2) if neckline_price is None else round(neckline_price, 2)

    risk = abs(breakout_price - invalidation)
    reward_t1 = abs(target_1 - breakout_price)
    rr_t1 = round(reward_t1 / risk, 2) if risk > 0 else 0.0

    return {
        "pattern": pattern_type,
        "direction": "BULLISH" if is_bullish else "BEARISH",
        "breakout_trigger": breakout_price,
        "pattern_height": pattern_height,
        "target_100_pct": target_1,
        "target_161_8_pct": target_2,
        "invalidation_level": invalidation,
        "risk_reward_ratio": rr_t1,
        "formula": "Breakout +/- Height (100% measured move) as per Edwards & Magee Ch. VIII"
    }


def check_active_celestial_aspects(target_date: Optional[date] = None, max_orb: float = 3.0) -> List[Dict[str, Any]]:
    """
    Verifies actual live planetary aspects currently in orb tolerance using core.ephemeris.
    Bridges static astro-cycle rules to today's real astrological positions.
    """
    d = target_date or date.today()
    try:
        planets = get_all_planets(d)
        p_names = list(planets.keys())
        active_aspects = []

        ASPECT_DEGREES = {
            "Conjunction": 0.0,
            "Sextile": 60.0,
            "Square": 90.0,
            "Trine": 120.0,
            "Quincunx": 150.0,
            "Opposition": 180.0
        }

        for i in range(len(p_names)):
            for j in range(i + 1, len(p_names)):
                p1_name = p_names[i]
                p2_name = p_names[j]
                
                # Filter noise (skip Moon for swing/short-term to keep only high conviction outer/medium planets)
                if "Moon" in (p1_name, p2_name):
                    continue

                lon1 = planets[p1_name].longitude
                lon2 = planets[p2_name].longitude
                diff = abs(lon1 - lon2) % 360.0
                if diff > 180.0:
                    diff = 360.0 - diff

                for asp_name, deg in ASPECT_DEGREES.items():
                    orb = abs(diff - deg)
                    if orb <= max_orb:
                        active_aspects.append({
                            "planet_a": p1_name,
                            "planet_b": p2_name,
                            "aspect": asp_name,
                            "exact_degrees": deg,
                            "actual_separation": round(diff, 2),
                            "orb_deviation": round(orb, 2),
                            "market_bias": "BULLISH" if asp_name in ["Trine", "Sextile"] else "BEARISH_VOLATILITY" if asp_name in ["Square", "Opposition"] else "NEUTRAL_PIVOT"
                        })

        return active_aspects
    except Exception as e:
        return [{"error": f"Failed computing celestial aspects: {str(e)}"}]
