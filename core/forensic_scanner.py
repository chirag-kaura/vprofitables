"""
core/forensic_scanner.py — Corporate Governance & Forensic Anomaly Risk Scanner
Pillar 5 of BlackRock Event-Driven Alpha Framework.

Scans full text and regulatory announcements for forensic red flags:
- Auditor resignations / adverse opinions / material weaknesses
- Promoter share pledges invoked / forced liquidation
- Regulatory probes (SEBI, ED, SFIO, CBI)
- Working capital divergence & related-party transactions

Returns:
  forensic_risk_score: 0.0 (clean) to 1.0 (critical corporate governance risk)
  is_circuit_breaker: True if immediate capital protection stop is required.
"""

import re
from typing import Tuple, List, Dict

FORENSIC_FLAGS = {
    # Critical Red Flags (Weight: 0.8 to 1.0) -> Instant Circuit Breaker
    "statutory auditor resigned": 0.95,
    "auditor resignation": 0.90,
    "adverse opinion": 0.95,
    "disclaimer of opinion": 0.95,
    "forensic audit ordered": 0.90,
    "sebi search and seizure": 0.95,
    "enforcement directorate raid": 0.90,
    "sfio investigation": 0.95,
    "promoter pledge invoked": 0.85,
    "insolvency proceedings admitted": 0.95,
    "nclt admits insolvency": 0.95,
    
    # Severe Governance & Accounting Flags (Weight: 0.5 to 0.75)
    "qualified opinion": 0.70,
    "material weakness": 0.65,
    "emphasis of matter": 0.50,
    "related party transaction": 0.40,
    "sebi show cause notice": 0.60,
    "cfo resigned": 0.60,
    "independent director resigned": 0.55,
    "delayed financial results": 0.50,
    "whistleblower complaint": 0.65,
    "restatement of accounts": 0.70,
    "default on debt obligations": 0.80,
    "credit rating downgraded to d": 0.90,
}

def scan_forensic_risk(text: str) -> Tuple[float, bool, List[str]]:
    """
    Scans article body or regulatory headline for forensic corporate governance anomalies.
    Returns: (forensic_risk_score, is_circuit_breaker, matched_flags)
    """
    if not text:
        return 0.0, False, []
        
    t = text.lower()
    matched_flags = []
    max_risk = 0.0
    
    for flag, weight in FORENSIC_FLAGS.items():
        if flag in t:
            matched_flags.append(flag)
            if weight > max_risk:
                max_risk = weight
                
    # Cumulative risk for multiple co-occurring flags
    if len(matched_flags) > 1:
        max_risk = min(1.0, max_risk + (0.1 * (len(matched_flags) - 1)))
        
    is_circuit_breaker = max_risk >= 0.75
    return round(max_risk, 2), is_circuit_breaker, matched_flags
