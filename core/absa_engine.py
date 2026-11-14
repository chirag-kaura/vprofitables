"""
core/absa_engine.py — Aspect-Based Sentiment Analysis & Multi-Entity Disambiguation Engine
Pillar 3 of BlackRock Event-Driven Alpha Framework.

Extracts company-specific clauses and sentiment triples from multi-entity financial headlines.
Prevents assigning broad/mixed sentiment across opposing companies.
"""

import re
from typing import Dict, List, Tuple

def extract_aspect_sentiments(headline: str, entities_map: Dict[str, List[str]]) -> Dict[str, Tuple[float, str]]:
    """
    Given a headline and a map of {Symbol: [keywords/aliases]},
    splits clauses by conjunctions / semicolons and calculates per-entity sentiment.
    Returns: {Symbol: (aspect_score, matched_clause)}
    """
    if not headline:
        return {}

    # Split headline into distinct sentiment clauses
    # Delimiters: semicolons, 'while', 'whereas', 'but', 'as', 'despite'
    clause_delimiters = r';|\bwhile\b|\bwhereas\b|\bbut\b|\bdespite\b|\bon the other hand\b|\bhowever\b'
    raw_clauses = re.split(clause_delimiters, headline, flags=re.IGNORECASE)
    clauses = [c.strip() for c in raw_clauses if c.strip()]
    
    # Financial lexicon for fast clause polarity
    BULLISH_KEYWORDS = ["surge", "surges", "jump", "jumps", "beat", "beats", "rally", "rallies", "profit", "gain", "deal", "win", "wins", "record high", "upgrade", "upgrades"]
    BEARISH_KEYWORDS = ["plunge", "plunges", "drop", "drops", "slump", "slumps", "fall", "falls", "loss", "losses", "cut", "cuts", "probe", "fraud", "miss", "misses", "downgrade"]

    results = {}
    
    for sym, aliases in entities_map.items():
        matched_clause = None
        # Find which clause explicitly mentions this entity
        for cl in clauses:
            cl_low = cl.lower()
            if any(re.search(r'\b' + re.escape(alias.lower()) + r'\b', cl_low) for alias in aliases):
                matched_clause = cl
                break
                
        # If not isolated to one clause, use the whole headline
        eval_text = matched_clause if matched_clause else headline
        eval_low = eval_text.lower()
        
        # Calculate isolated polarity
        pos_hits = sum(1 for w in BULLISH_KEYWORDS if w in eval_low)
        neg_hits = sum(1 for w in BEARISH_KEYWORDS if w in eval_low)
        
        if pos_hits > neg_hits:
            score = min(1.0, 0.4 + (0.2 * pos_hits))
        elif neg_hits > pos_hits:
            score = max(-1.0, -0.4 - (0.2 * neg_hits))
        else:
            score = 0.0
            
        if matched_clause or any(re.search(r'\b' + re.escape(a.lower()) + r'\b', headline.lower()) for a in aliases):
            results[sym] = (round(score, 2), eval_text)
            
    return results
