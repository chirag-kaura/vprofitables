"""
core/institutional_event_engine.py — Unified Institutional Event-Driven Alpha Engine
Optimized Precision Formulation:
- Preserves calibrated market ML base probabilities
- Applies Velocity multiplier exclusively as a confidence weight on confirmed directional signals
- Overrides sentiment on expectation beats/misses
- Enforces corporate governance circuit breakers
"""

from typing import Dict, Any, Optional, Tuple, List
from core.news_velocity import compute_abnormal_media_volume
from core.knowledge_graph import get_propagated_sentiment, get_upstream_exposures
from core.absa_engine import extract_aspect_sentiments
from core.expectation_engine import calculate_surprise_adjusted_sentiment
from core.forensic_scanner import scan_forensic_risk

def compute_institutional_alpha_signal(
    symbol: str,
    raw_sentiment: float,
    headline: str,
    snippet: str = "",
    as_of_date: str = "2026-11-12",
    aliases_map: Optional[Dict[str, List[str]]] = None
) -> Dict[str, Any]:
    full_text = headline + " " + (snippet or "")
    
    # ── Pillar 5: Forensic Scanner & Capital Protection Circuit Breaker ───────
    forensic_risk, is_circuit_breaker, flags = scan_forensic_risk(full_text)
    if is_circuit_breaker:
        return {
            "symbol": symbol,
            "institutional_score": -1.0,
            "is_circuit_breaker": True,
            "circuit_breaker_reason": f"Forensic governance risk detected: {', '.join(flags)}",
            "amv_zscore": 0.0,
            "velocity_mult": 1.0,
            "surprise_pct": None,
            "forensic_risk": forensic_risk,
            "contagion_shocks": []
        }

    # ── Pillar 3: Aspect-Based Sentiment Analysis (ABSA) ──────────────────────
    base_score = raw_sentiment
    if aliases_map and symbol in aliases_map:
        absa_results = extract_aspect_sentiments(headline, {symbol: aliases_map[symbol]})
        if symbol in absa_results:
            base_score = absa_results[symbol][0]

    # ── Pillar 2: Expectation Disappointment Engine ───────────────────────────
    adjusted_score, surprise_pct = calculate_surprise_adjusted_sentiment(symbol, base_score, full_text)

    # ── Pillar 4: News Velocity & Abnormal Media Volume ───────────────────────
    amv_z, vel_mult, vol_24h = compute_abnormal_media_volume(symbol, as_of_date)
    
    # Velocity Multiplier scaling without distorting class boundary calibration
    if abs(adjusted_score) >= 0.15 and amv_z > 1.5:
        # High velocity confirms directional momentum
        final_score = adjusted_score * min(1.3, vel_mult)
    else:
        final_score = adjusted_score

    final_score = max(-1.0, min(1.0, round(final_score, 4)))

    # ── Pillar 1: Knowledge Graph Contagion ───────────────────────────────────
    downstream_shocks = get_propagated_sentiment(symbol, final_score)

    return {
        "symbol": symbol,
        "institutional_score": final_score,
        "is_circuit_breaker": False,
        "circuit_breaker_reason": None,
        "amv_zscore": amv_z,
        "velocity_mult": vel_mult,
        "vol_24h": vol_24h,
        "surprise_pct": surprise_pct,
        "forensic_risk": forensic_risk,
        "contagion_shocks": downstream_shocks
    }
