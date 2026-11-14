"""
core/agents/agent_3_rag.py
==========================
Agent 3: Institutional Technical Analysis Knowledge & Quantitative Verification Specialist

Resolutions Implemented:
1. Anti-Contamination Rule Cards: Operates strictly and exclusively on atomic structured
   trading rules extracted from the 4 domain rulebooks in core/data/rules/:
   - 1_classical_patterns.json (Edwards & Magee, John J. Murphy)
   - 2_candlesticks_and_tape.json (Steve Nison, Studies in Tape Reading, Richard Wyckoff)
   - 3_gann_and_astro_cycles.json (W.D. Gann)
   - 4_trader_psychology_tape.json (Reminiscences of a Stock Operator, Truth of the Stock Tape)
2. Deterministic Mathematical Grounding:
   - Square of 9 exact degree calculator (no hallucinated formulas).
   - Measured move exact target projections (100% and 161.8%).
3. Live Ephemeris Coupling: Bridges static Gann/Astro principles with real-time planetary aspects
   computed directly via core.ephemeris.
4. Domain Partitioning & Zero-Leakage:
   - 'classical_patterns' (reversals, necklines, measured targets)
   - 'candlesticks_and_tape' (hammers, engulfing, wyckoff springs, volume absorption)
   - 'gann_and_astro_cycles' (square of 9 mathematical spirals, planetary aspect windows)
   - 'trader_psychology_tape' (pivotal points, line of least resistance, loss cutting, discipline)
   - Unmatched queries return empty list [] without cross-domain fallback contamination.
5. Low Latency (<300ms) and In-Memory Vector / Metadata Indexing.
"""

import os
import re
import json
import math
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from datetime import date
from dotenv import load_dotenv
from groq import Groq

# Import deterministic tools
from core.tools.ta_math_engine import (
    calculate_sq9_matrix,
    calculate_measured_move,
    check_active_celestial_aspects,
)
from core.agents.agent_1_price import fetch_nifty50_price

load_dotenv()

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
RULES_DIR = ROOT_DIR / "core" / "data" / "rules"

RULEBOOK_REGISTRY: Dict[str, Path] = {
    "classical_patterns": RULES_DIR / "1_classical_patterns.json",
    "candlesticks_and_tape": RULES_DIR / "2_candlesticks_and_tape.json",
    "gann_and_astro_cycles": RULES_DIR / "3_gann_and_astro_cycles.json",
    "trader_psychology_tape": RULES_DIR / "4_trader_psychology_tape.json",
}

DOMAIN_ALIASES: Dict[str, str] = {
    "classical_ta": "classical_patterns",
    "classical_patterns": "classical_patterns",
    "classical": "classical_patterns",
    "candlestick_tape": "candlesticks_and_tape",
    "candlesticks_and_tape": "candlesticks_and_tape",
    "candlestick": "candlesticks_and_tape",
    "candlesticks": "candlesticks_and_tape",
    "gann_cycles": "gann_and_astro_cycles",
    "gann_and_astro_cycles": "gann_and_astro_cycles",
    "gann": "gann_and_astro_cycles",
    "astro": "gann_and_astro_cycles",
    "astro_cycles": "gann_and_astro_cycles",
    "trader_psychology": "trader_psychology_tape",
    "trader_psychology_tape": "trader_psychology_tape",
    "psychology": "trader_psychology_tape",
    "tape_reading": "trader_psychology_tape",
}

DOMAIN_BONUS_TERMS: Dict[str, List[str]] = {
    "classical_patterns": [
        "double top", "head and shoulders", "triangle", "rectangle",
        "flag", "pennant", "breakout", "neckline", "wedge",
    ],
    "candlesticks_and_tape": [
        "hammer", "engulfing", "shooting star", "morning star", "evening star",
        "dark cloud", "piercing", "absorption", "climax", "wyckoff", "spring",
        "utad", "sos", "phase c", "phase d",
    ],
    "gann_and_astro_cycles": [
        "square of 9", "square of nine", "sq9", "1x1", "angle", "aspect",
        "gann", "cycle", "calculator", "planetary",
    ],
    "trader_psychology_tape": [
        "livermore", "pivotal point", "least resistance", "tape reading",
        "cutting losses", "average down", "pyramid", "sitting tight",
        "discipline", "patience",
    ],
}

GROQ_MODEL = "openai/gpt-oss-120b"
ROUTER_MODEL = "openai/gpt-oss-20b"

# Global in-memory rules repository
_RULES_CACHE: Optional[List[Dict[str, Any]]] = None
_RULES_BY_DOMAIN: Dict[str, List[Dict[str, Any]]] = {}
_ACTIVE_SOURCES: List[str] = []


def load_rules(force_reload: bool = False) -> List[Dict[str, Any]]:
    """
    Loads and aggregates structured trading rules dynamically from all 4 domain
    rulebooks in core/data/rules/. Tags each rule with its canonical domain and
    populates both _RULES_CACHE and _RULES_BY_DOMAIN.
    """
    global _RULES_CACHE, _RULES_BY_DOMAIN, _ACTIVE_SOURCES
    if _RULES_CACHE is not None and not force_reload:
        return _RULES_CACHE

    all_rules: List[Dict[str, Any]] = []
    rules_by_domain: Dict[str, List[Dict[str, Any]]] = {domain: [] for domain in RULEBOOK_REGISTRY}
    active_sources: List[str] = []

    for canonical_domain, file_path in RULEBOOK_REGISTRY.items():
        if not file_path.exists():
            continue
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                domain_rules = json.load(f)
            if isinstance(domain_rules, list):
                active_sources.append(str(file_path))
                for rule in domain_rules:
                    raw_domain = rule.get("domain", "")
                    canon = DOMAIN_ALIASES.get(raw_domain, canonical_domain)
                    rule["domain"] = canon
                    all_rules.append(rule)
                    rules_by_domain.setdefault(canon, []).append(rule)
        except Exception:
            continue

    _RULES_CACHE = all_rules
    _RULES_BY_DOMAIN = rules_by_domain
    _ACTIVE_SOURCES = active_sources
    return _RULES_CACHE


def get_active_rulebook_sources() -> List[str]:
    """Returns list of active rulebook file paths loaded as sole sources of truth."""
    if _RULES_CACHE is None:
        load_rules()
    return list(_ACTIVE_SOURCES)


def search_knowledge_base(
    query: str,
    domain_filter: Optional[str] = None,
    top_k: int = 3
) -> List[Dict[str, Any]]:
    """
    Search structured rules repository by domain and semantic keyword matching.
    Exclusively queries the 4 domain rulebooks. Returns [] if no matches are found,
    preventing any cross-domain leakage.
    """
    rules = load_rules()
    if not rules:
        return []

    # Domain filtering with alias resolution
    if domain_filter:
        clean_domain = domain_filter.lower().strip()
        canonical_domain = DOMAIN_ALIASES.get(clean_domain, clean_domain)
        candidate_rules = _RULES_BY_DOMAIN.get(canonical_domain, [])
        if not candidate_rules:
            candidate_rules = [
                r for r in rules
                if DOMAIN_ALIASES.get(r.get("domain", "").lower(), "") == canonical_domain
            ]
    else:
        candidate_rules = rules

    if not candidate_rules:
        return []

    clean_q = query.lower()
    keywords = set(re.findall(r'\b[a-z0-9_]{3,}\b', clean_q))

    scored_rules: List[Tuple[int, Dict[str, Any]]] = []

    for rule in candidate_rules:
        # Schema field resolution with fallback to aliases
        market_context = rule.get("market_context") or rule.get("core_thesis", "")
        trigger_conditions = rule.get("trigger_conditions") or rule.get("execution_trigger", "")
        volume_confirmation = rule.get("volume_confirmation") or rule.get("volume_filter", "")
        target_formula = rule.get("target_formula") or rule.get("measured_target", "")
        invalidation_rules = rule.get("invalidation_rules") or rule.get("invalidation", "")
        actionable_takeaway = rule.get("actionable_takeaway", "")
        rule_name = rule.get("name", "")
        rule_id = rule.get("rule_id", "")
        source_book = rule.get("source_book", "")
        chapter = rule.get("chapter", "")

        searchable_text = (
            f"{rule_id} {rule_name} {market_context} "
            f"{trigger_conditions} {volume_confirmation} {target_formula} "
            f"{invalidation_rules} {actionable_takeaway} {source_book} {chapter}"
        ).lower()

        rule_name_lower = rule_name.lower()

        # Word-level keyword score
        score = sum(1 for kw in keywords if kw in searchable_text)

        # Domain terms bonus (+3) for relevant domain terms
        rule_domain = rule.get("domain", "")
        domain_terms = DOMAIN_BONUS_TERMS.get(rule_domain, [])
        for term in domain_terms:
            if term in clean_q and (term in searchable_text or term in rule_name_lower):
                score += 3
                if term in rule_name_lower:
                    score += 2

        # Check all domain terms for exact rule name matches
        for d_key, term_list in DOMAIN_BONUS_TERMS.items():
            if d_key != rule_domain:
                for term in term_list:
                    if term in clean_q and term in rule_name_lower:
                        score += 3

        if score > 0:
            scored_rules.append((score, rule))

    scored_rules.sort(key=lambda x: x[0], reverse=True)
    if not scored_rules:
        return []
    return [r[1] for r in scored_rules[:top_k]]


def run_quantitative_tool(tool_name: str, **kwargs) -> Dict[str, Any]:
    """Deterministic tool execution router for mathematical and celestial calculations."""
    tool_clean = tool_name.lower().strip()
    if "sq9" in tool_clean or "square_of_9" in tool_clean or "gann" in tool_clean:
        price = kwargs.get("price", 0.0)
        return calculate_sq9_matrix(float(price))
    elif "measured_move" in tool_clean or "target" in tool_clean:
        pattern = kwargs.get("pattern", "Double Top")
        breakout = kwargs.get("breakout_price", 0.0)
        height = kwargs.get("height", 0.0)
        return calculate_measured_move(pattern, float(breakout), float(height))
    elif "aspect" in tool_clean or "celestial" in tool_clean or "astro" in tool_clean:
        return {"active_aspects": check_active_celestial_aspects()}
    return {"status": "unrecognized_tool"}


def ask_textbook(
    question: str,
    symbol: Optional[str] = None,
    domain: Optional[str] = None,
    api_key: Optional[str] = None
) -> Dict[str, Any]:
    """
    Master Agent 3 entrypoint.
    Executes a 3-step institutional pipeline:
    1. Search structured rule cards (eliminating PDF noise/allegories).
    2. Check if query requires deterministic calculation (Sq9, Measured Move, Live Astro).
       If symbol is provided or identified, fetches live price from Agent 1 and performs exact calculation.
    3. Synthesize an institutional, citation-backed response via Groq.
    """
    groq_api_key = api_key or os.getenv("GROQ_API_KEY")

    # Step 1: Retrieve atomic rule cards
    matched_rules = search_knowledge_base(question, domain_filter=domain, top_k=2)

    # Step 2: Deterministic Tool Grounding
    tool_data = {}
    q_lower = question.lower()

    # Case A: Gann Square of 9 query
    if any(k in q_lower for k in ["square of 9", "sq9", "degree", "cardinal", "gann level"]):
        ref_price = None
        # Try to extract number from query or fetch from live symbol
        num_match = re.search(r'\b\d{3,6}(?:\.\d+)?\b', question)
        if num_match:
            ref_price = float(num_match.group(0))
        elif symbol:
            p_res = fetch_nifty50_price(symbol)
            if p_res and "latest_price" in p_res:
                ref_price = float(p_res["latest_price"])

        if ref_price and ref_price > 0:
            tool_data["gann_square_of_9"] = calculate_sq9_matrix(ref_price)

    # Case B: Planetary cycle / Astro aspect query
    if any(k in q_lower for k in ["aspect", "astro", "mars", "saturn", "jupiter", "celestial", "planetary"]):
        tool_data["active_celestial_aspects"] = check_active_celestial_aspects()

    # Step 3: Response Synthesis with Groq
    if not groq_api_key:
        return {
            "status": "success",
            "matched_rules": matched_rules,
            "tool_data": tool_data,
            "answer": "Groq API key not set. Retrieved structured rules and math tool outputs directly."
        }

    formatted_rule_cards = []
    for r in matched_rules:
        mkt_ctx = r.get("market_context") or r.get("core_thesis", "")
        trigger = r.get("trigger_conditions") or r.get("execution_trigger", "")
        vol = r.get("volume_confirmation") or r.get("volume_filter", "")
        target = r.get("target_formula") or r.get("measured_target", "")
        inval = r.get("invalidation_rules") or r.get("invalidation", "")
        takeaway = r.get("actionable_takeaway", "")
        card = (
            f"[Rule: {r.get('name', '')} | Book: {r.get('source_book', '')} ({r.get('chapter', '')})]\n"
            f"• Market Context / Core Thesis: {mkt_ctx}\n"
            f"• Execution Trigger: {trigger}\n"
            f"• Volume Filter: {vol}\n"
            f"• Target Formula: {target}\n"
            f"• Invalidation: {inval}\n"
            f"• Actionable Takeaway: {takeaway}"
        )
        formatted_rule_cards.append(card)

    rules_context = "\n\n".join(formatted_rule_cards) if formatted_rule_cards else "No matching trading rules found for this query."

    tool_context = ""
    if tool_data:
        tool_context = f"\n\n[Deterministic Engine Math Verification]\n{json.dumps(tool_data, indent=2)}"

    system_prompt = """You are Agent 3, the Institutional Technical Analysis Knowledge & Quantitative Verification Specialist.
Your purpose:
1. Provide precise, actionable trading rules strictly derived from the provided classical rulebooks (Edwards & Magee, Steve Nison, John J. Murphy, Richard Wyckoff, W.D. Gann, Jesse Livermore).
2. NEVER cite vague parables, allegorical stories, or generic motivational filler.
3. If deterministic math outputs (e.g. Square of 9 levels or active celestial aspects) are provided, you MUST cite the exact calculated numbers rather than guessing.
4. Emphasize the exact execution trigger, volume confirmation filter, and stop-loss invalidation level.
5. Structure the output clearly:
   - **Foundational Rule & Author Citation**
   - **Exact Execution Trigger & Volume Requirement**
   - **Target Formula / Calculated Levels**
   - **Strict Invalidation Level (Stop-Loss)**
"""

    user_prompt = f"Trading Query: {question}\n\nRetrieved Rule Cards:\n{rules_context}{tool_context}"

    try:
        client = Groq(api_key=groq_api_key)
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.1,
            max_tokens=700
        )
        answer = response.choices[0].message.content

        return {
            "status": "success",
            "answer": answer,
            "matched_rules": [r["name"] for r in matched_rules],
            "tool_data": tool_data
        }
    except Exception as e:
        return {
            "status": "partial_success",
            "error": str(e),
            "matched_rules": matched_rules,
            "tool_data": tool_data,
            "answer": f"Retrieved structured knowledge, but Groq call encountered: {str(e)}"
        }


# Backwards compatibility alias
verify_reversal_pattern = ask_textbook


if __name__ == "__main__":
    import sys
    if sys.platform == "win32" and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    print("Testing Upgraded Agent 3 (Exclusive 4-Rulebook Multi-Domain RAG Engine)...")

    # 0. Active Sources & Rule Count Verification
    rules = load_rules()
    sources = get_active_rulebook_sources()
    print(f"\n--- Loaded {len(rules)} Rules Across {len(sources)} Rulebooks ---")
    for s in sources:
        print(f"  • Source: {s}")

    # 1. Classical Chart Pattern Test
    print("\n--- Test 1: Edwards & Magee Double Top ---")
    res1 = ask_textbook("What is the volume confirmation and neckline breakdown rule for a Double Top?")
    print("Matched rules:", [r.get("name") if isinstance(r, dict) else r for r in res1.get("matched_rules", [])])
    print(res1.get("answer", "")[:400])

    # 2. Trader Psychology & Tape Reading Test (Jesse Livermore)
    print("\n--- Test 2: Jesse Livermore Line of Least Resistance ---")
    res2 = search_knowledge_base("Jesse Livermore line of least resistance", domain_filter="trader_psychology_tape")
    print(f"Retrieved {len(res2)} rules: {[r['name'] for r in res2]}")

    # 3. Candlesticks / Wyckoff Test
    print("\n--- Test 3: Wyckoff Spring and Absorption ---")
    res3 = search_knowledge_base("Wyckoff spring absorption phase c", domain_filter="candlesticks_and_tape")
    print(f"Retrieved {len(res3)} rules: {[r['name'] for r in res3]}")

    # 4. Mathematical Square of 9 Test with Anchor Price
    print("\n--- Test 4: Gann Square of 9 for NIFTY at 25000 ---")
    res4 = ask_textbook("Calculate the Gann Square of 9 resistance and support for 25000")
    print(res4.get("answer", "")[:400])

    # 5. Celestial Aspect Verification Test
    print("\n--- Test 5: Gann Planetary Aspect Verification ---")
    res5 = ask_textbook("Are there any active celestial hard aspects today affecting market volatility?")
    print(res5.get("answer", "")[:400])

    # 6. Zero-Match Leakage Prevention Test
    print("\n--- Test 6: Zero-Match Fallback Leakage Prevention ---")
    res6 = search_knowledge_base("zzqx_quantum_superconducting_flux_9999", domain_filter="classical_patterns")
    print(f"Unmatched query result count: {len(res6)} (Expected: 0)")
    assert len(res6) == 0, f"Expected 0 rules, got {len(res6)}"
    print("Zero-leakage test PASSED!")
