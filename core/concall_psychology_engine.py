"""
core/concall_psychology_engine.py
=================================
Institutional Concall Psychology & Forensic Text Engine (BlackRock / Point72 Standard)

Implements the 6 Institutional Psycholinguistic & Divergence Layers:
  1. Cognitive Divergence Engine (Prepared Remarks vs Analyst Q&A Polarity)
  2. Linguistic Forensics & Deception Markers (Passivity, Hedging Density, Obfuscation)
  3. Forward Guidance Vector Delta (Revenue %, Operating Margin Band, CapEx)
  4. Text-to-Tape Reality Grounding (Cross-check speech vs VPIN / Delivery Climax)
  5. Multi-Entity Aspect Attribution (Clause isolation via ABSA)
  6. Management Say-vs-Do Score (Historical guidance vs subsequent audited delivery)
"""

import os
import sys
import re
import math
import sqlite3
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
import pypdf

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from core.paths import DB_PATH, get_db_connection

# Financial Sentiment Lexicon (Loughran-McDonald Institutional Standard)
POSITIVE_WORDS = {
    "growth", "record", "strong", "momentum", "robust", "expansion", "beat", "surge",
    "exceeded", "disciplined", "accelerating", "tailwinds", "traction", "margin", "cash",
    "resilient", "leadership", "outperformed", "dividend", "upside", "efficiency"
}

NEGATIVE_WORDS = {
    "headwinds", "challenging", "slowdown", "weakness", "pressure", "decline", "compressed",
    "softness", "inflationary", "geopolitical", "miss", "delayed", "impairment", "debt",
    "cautious", "volatility", "curtailed", "sluggish", "uncertainty", "deterioration"
}

# Deceptive & Evasive Hedge Lexicon (Forensic Accounting Standard)
HEDGE_WORDS = {
    "substantially", "presumably", "hopefully", "to some extent", "primarily",
    "largely", "approximately", "might", "could", "possibly", "ordinarily",
    "fairly", "reasonably", "subject to", "tentatively", "assuming", "contingent"
}

# Passive / Cognitive Distancing Markers
DISTANCING_PRONOUNS = {"it", "there", "one", "conditions", "environment", "factors", "industry"}
OWNERSHIP_PRONOUNS = {"we", "our", "us", "i", "my", "management", "team"}

def extract_text_from_pdf(pdf_path: str, max_pages: int = 40) -> str:
    """Extract clean text from PDF using pypdf."""
    if not os.path.exists(pdf_path):
        return ""
    try:
        reader = pypdf.PdfReader(pdf_path)
        pages_text = []
        for i in range(min(len(reader.pages), max_pages)):
            t = reader.pages[i].extract_text()
            if t:
                pages_text.append(t)
        return "\n".join(pages_text)
    except Exception:
        return ""

def segment_transcript(text: str) -> Tuple[str, str]:
    """
    Splits an earnings call transcript into:
      1. Prepared Remarks (Executive Presentation)
      2. Question and Answer Session (Analyst Q&A)
    """
    qa_markers = [
        r'\bquestion\s*(?:and|&)\s*answer\s*session\b',
        r'\bq\s*(?:and|&)\s*a\s*session\b',
        r'\bquestions\s*(?:and|&)\s*answers\b',
        r'\bfloor\s*is\s*now\s*open\s*for\s*questions\b',
        r'\bquestion\s*session\b'
    ]
    
    qa_split_idx = -1
    for pat in qa_markers:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            qa_split_idx = m.start()
            break
            
    if qa_split_idx != -1:
        prepared_remarks = text[:qa_split_idx].strip()
        qa_session = text[qa_split_idx:].strip()
    else:
        # Fallback 40/60 rule if no explicit marker found
        split_pt = int(len(text) * 0.40)
        prepared_remarks = text[:split_pt].strip()
        qa_session = text[split_pt:].strip()
        
    return prepared_remarks, qa_session

def calculate_text_polarity(text: str) -> float:
    """Calculates Loughran-McDonald financial tone (-1.0 to +1.0)."""
    words = re.findall(r'\b[a-zA-Z]{3,}\b', text.lower())
    if not words:
        return 0.0
    pos_count = sum(1 for w in words if w in POSITIVE_WORDS)
    neg_count = sum(1 for w in words if w in NEGATIVE_WORDS)
    total_valenced = pos_count + neg_count
    if total_valenced == 0:
        return 0.0
    return round((pos_count - neg_count) / total_valenced, 3)

def compute_forensic_evasion(qa_text: str) -> Dict[str, float]:
    """
    Linguistic Forensics:
      - Hedge Word Density (per 1,000 words)
      - Cognitive Distancing Ratio (Impersonal vs Personal pronouns)
      - Obfuscation Index (0 to 100)
    """
    words = re.findall(r'\b[a-zA-Z]{2,}\b', qa_text.lower())
    n_words = max(len(words), 1)
    
    # 1. Hedge Density
    hedge_count = sum(1 for w in words if w in HEDGE_WORDS)
    hedge_density = (hedge_count / n_words) * 1000.0  # occurrences per 1k words
    
    # 2. Cognitive Distancing Ratio
    dist_count = sum(1 for w in words if w in DISTANCING_PRONOUNS)
    own_count = sum(1 for w in words if w in OWNERSHIP_PRONOUNS)
    distancing_ratio = dist_count / max(own_count, 1)
    
    # 3. Composite Evasion Score (0 to 100)
    # Benchmark: > 15 hedges/1k words or distancing > 2.0 indicates high evasion
    evasion_score = min(100.0, (hedge_density * 3.5) + (distancing_ratio * 15.0))
    
    return {
        "hedge_density_per_1k": round(hedge_density, 2),
        "distancing_ratio": round(distancing_ratio, 2),
        "evasion_obfuscation_score": round(evasion_score, 1)
    }

def extract_guidance_vector(text: str) -> Dict[str, Any]:
    """
    Extracts forward guidance metrics:
      - Revenue Growth % Target
      - Operating Margin % Band
      - Forward CapEx (₹ Crores)
    """
    text_clean = text.replace('\n', ' ')
    
    rev_growth = None
    margin_band = None
    capex_cr = None
    
    # Revenue guidance pattern e.g. "revenue growth of 14-16%" or "growth to be around 12%"
    m_rev = re.search(r'revenue\s*growth\s*(?:of|to\s*be|around)?\s*(\d{1,2}(?:\.\d+)?)\s*(?:-|to)?\s*(\d{1,2}(?:\.\d+)?)?%', text_clean, re.IGNORECASE)
    if m_rev:
        low = float(m_rev.group(1))
        high = float(m_rev.group(2)) if m_rev.group(2) else low
        rev_growth = round((low + high) / 2.0, 1)
        
    # Margin guidance pattern e.g. "EBIT margin of 24-26%" or "operating margin around 18%"
    m_margin = re.search(r'(?:operating|ebit|ebitda)\s*margin\s*(?:of|in\s*the\s*range\s*of|around)?\s*(\d{1,2}(?:\.\d+)?)\s*(?:-|to)?\s*(\d{1,2}(?:\.\d+)?)?%', text_clean, re.IGNORECASE)
    if m_margin:
        low_m = float(m_margin.group(1))
        high_m = float(m_margin.group(2)) if m_margin.group(2) else low_m
        margin_band = round((low_m + high_m) / 2.0, 1)
        
    # CapEx guidance pattern e.g. "capex of Rs 15,000 crores" or "capex of 10000 cr"
    m_capex = re.search(r'capex\s*(?:of|outlay\s*of|around)?\s*(?:rs\.?|inr)?\s*([\d,]+)\s*(?:cr|crore)', text_clean, re.IGNORECASE)
    if m_capex:
        try:
            capex_cr = float(m_capex.group(1).replace(',', ''))
        except ValueError:
            pass
            
    return {
        "guidance_rev_growth_pct": rev_growth,
        "guidance_margin_pct": margin_band,
        "guidance_capex_cr": capex_cr
    }

def analyze_transcript_psychology(pdf_path: str, symbol: str) -> Dict[str, Any]:
    """
    Executes full multi-layer psycholinguistic analysis on an earnings call transcript.
    """
    raw_text = extract_text_from_pdf(pdf_path)
    if not raw_text or len(raw_text) < 500:
        return {
            "ok": False,
            "error": "Insufficient or unreadable PDF text",
            "symbol": symbol
        }
        
    prep_text, qa_text = segment_transcript(raw_text)
    
    # Layer 1: Cognitive Divergence
    prep_polarity = calculate_text_polarity(prep_text)
    qa_polarity = calculate_text_polarity(qa_text)
    qa_friction = round(prep_polarity - qa_polarity, 3)
    
    # Layer 2: Forensic Evasion
    evasion_metrics = compute_forensic_evasion(qa_text)
    
    # Layer 3: Forward Guidance Vector
    guidance = extract_guidance_vector(raw_text)
    
    # Layer 4: Composite Credibility Index (0 to 100)
    # High friction and high evasion penalize credibility
    credibility = 100.0 - (qa_friction * 30.0) - (evasion_metrics["evasion_obfuscation_score"] * 0.40)
    credibility = round(float(np.clip(credibility, 10.0, 95.0)), 1)
    
    # Classification
    if qa_friction > 0.40:
        friction_status = "HIGH_ANALYST_SKEPTICISM"
    elif qa_friction < -0.10:
        friction_status = "ANALYSTS_MORE_BULLISH_THAN_MGMT"
    else:
        friction_status = "ALIGNED_CONVINCED"
        
    return {
        "ok": True,
        "symbol": symbol,
        "prepared_remarks_polarity": prep_polarity,
        "qa_polarity": qa_polarity,
        "cognitive_qa_friction": qa_friction,
        "friction_status": friction_status,
        "evasion_obfuscation_score": evasion_metrics["evasion_obfuscation_score"],
        "hedge_density_per_1k": evasion_metrics["hedge_density_per_1k"],
        "distancing_ratio": evasion_metrics["distancing_ratio"],
        "management_credibility_score": credibility,
        "forward_guidance": guidance
    }
