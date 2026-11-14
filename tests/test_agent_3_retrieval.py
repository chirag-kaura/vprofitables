"""
tests/test_agent_3_retrieval.py
===============================
Automated Retrieval Test Suite for Agent 3 (core/agents/agent_3_rag.py).
Validates Requirement R2 and R3:
1. load_rules() dynamically loads exclusively from core/data/rules/*.json.
2. Exclusivity check: verifies zero references to obsolete files (structured_trading_rules.json,
   chroma, faiss, stock_market_book.pdf).
3. Multi-domain retrieval accuracy across:
   - Domain 1: Classical Patterns (Edwards & Magee, Murphy)
   - Domain 2: Candlesticks & Tape Reading (Steve Nison, Wyckoff)
   - Domain 3: Gann & Astro Cycles (W.D. Gann)
   - Domain 4: Trader Psychology & Tape (Jesse Livermore, Gann)
4. Deterministic mathematical tool execution (Square of 9, Measured Moves, Celestial Aspects).
5. Zero-match query behavior: returns empty list [] (no cross-domain rule leakage).
6. Complete offline determinism: operates without GROQ_API_KEY.
7. Real-world application scenarios across all 4 tiers of TEST_INFRA.md.
"""

import os
import re
import inspect
from pathlib import Path
from typing import Dict, Any, List
import pytest

from core.agents import agent_3_rag
from core.tools.ta_math_engine import (
    calculate_sq9_matrix,
    calculate_measured_move,
    check_active_celestial_aspects,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
RULES_DIR = ROOT_DIR / "core" / "data" / "rules"

EXPECTED_RULEBOOK_NAMES = {
    "1_classical_patterns.json",
    "2_candlesticks_and_tape.json",
    "3_gann_and_astro_cycles.json",
    "4_trader_psychology_tape.json",
}

CANONICAL_DOMAINS = [
    "classical_patterns",
    "candlesticks_and_tape",
    "gann_and_astro_cycles",
    "trader_psychology_tape",
]


@pytest.fixture(autouse=True)
def enforce_offline_environment(monkeypatch):
    """Ensures all tests execute deterministically offline without external API calls."""
    monkeypatch.setenv("GROQ_API_KEY", "")


@pytest.fixture(scope="module")
def loaded_rules() -> List[Dict[str, Any]]:
    """Loads all rules once for module tests and forces fresh cache."""
    rules = agent_3_rag.load_rules(force_reload=True)
    return rules


# ============================================================================
# Tier 1: Core Functionality, Exclusivity & Source Loading
# ============================================================================

def test_load_rules_loads_all_four_rulebooks(loaded_rules):
    """Verify load_rules loads rules from all 4 domain rulebooks with total count >= 50."""
    assert isinstance(loaded_rules, list)
    assert len(loaded_rules) >= 50, f"Expected at least 50 total rules, found {len(loaded_rules)}"

    # Check rule representation from every canonical domain
    domains_present = {r.get("domain") for r in loaded_rules}
    for cd in CANONICAL_DOMAINS:
        assert cd in domains_present, f"Domain '{cd}' missing from loaded rules"


def test_get_active_rulebook_sources_exclusivity():
    """Verify get_active_rulebook_sources returns only the 4 canonical rulebook paths."""
    sources = agent_3_rag.get_active_rulebook_sources()
    assert len(sources) == 4, f"Expected exactly 4 active sources, got {len(sources)}: {sources}"

    source_basenames = {Path(s).name for s in sources}
    assert source_basenames == EXPECTED_RULEBOOK_NAMES, (
        f"Active sources {source_basenames} do not match expected {EXPECTED_RULEBOOK_NAMES}"
    )

    for s in sources:
        assert Path(s).exists(), f"Active source file does not exist: {s}"
        assert "core/data/rules" in Path(s).as_posix() or "core\\data\\rules" in str(Path(s))


def test_agent_3_code_has_no_obsolete_dependencies():
    """Verify agent_3_rag.py contains zero references to obsolete files or legacy vector stores."""
    src = inspect.getsource(agent_3_rag)

    # Obsolete files that must not be referenced
    obsolete_file_patterns = [
        "structured_trading_rules.json",
        "stock_market_book.pdf",
    ]
    for pattern in obsolete_file_patterns:
        assert pattern not in src, f"Obsolete reference '{pattern}' found in agent_3_rag.py"

    # Vector store libraries that must not be imported
    obsolete_import_patterns = [
        r"import\s+chromadb",
        r"from\s+chromadb",
        r"import\s+faiss",
        r"from\s+faiss",
    ]
    for imp_regex in obsolete_import_patterns:
        assert not re.search(imp_regex, src), f"Obsolete import '{imp_regex}' found in agent_3_rag.py"


def test_load_rules_force_reload():
    """Verify force_reload parameter properly clears and re-populates the cache."""
    rules_initial = agent_3_rag.load_rules(force_reload=False)
    rules_reloaded = agent_3_rag.load_rules(force_reload=True)
    assert len(rules_initial) == len(rules_reloaded)
    assert rules_initial[0]["rule_id"] == rules_reloaded[0]["rule_id"]


# ============================================================================
# Tier 1 & 2: Domain 1 — Classical Patterns Retrieval
# ============================================================================

def test_domain_1_double_top_retrieval():
    """Verify Double Top query retrieves classical neckline breakdown rule."""
    query = "What is the volume confirmation and neckline breakdown rule for a Double Top?"
    results = agent_3_rag.search_knowledge_base(query, domain_filter="classical_patterns", top_k=3)
    assert len(results) > 0, "Failed to retrieve any rules for Double Top query"

    top_rule = results[0]
    assert "DOUBLE_TOP" in top_rule["rule_id"]
    assert top_rule["domain"] == "classical_patterns"
    assert "neckline" in top_rule["trigger_conditions"].lower() or "neckline" in top_rule["execution_trigger"].lower()
    assert "target_formula" in top_rule and len(top_rule["target_formula"]) > 5
    assert "volume_confirmation" in top_rule and len(top_rule["volume_confirmation"]) > 5


def test_domain_1_head_and_shoulders_retrieval():
    """Verify Head and Shoulders query retrieves classical H&S reversal rule."""
    query = "Head and Shoulders top reversal neckline breakdown formula"
    results = agent_3_rag.search_knowledge_base(query, domain_filter="classical_patterns", top_k=2)
    assert len(results) > 0

    rule_ids = [r["rule_id"] for r in results]
    assert any("HEAD_AND_SHOULDERS" in rid for rid in rule_ids), f"Expected H&S rule in {rule_ids}"
    top = results[0]
    assert "Edwards & Magee" in top["source_book"] or "Murphy" in top["source_book"]


def test_domain_1_alias_resolution():
    """Verify domain filter aliases ('classical_ta', 'classical') resolve properly."""
    res_alias1 = agent_3_rag.search_knowledge_base("Double Bottom reversal", domain_filter="classical_ta")
    res_alias2 = agent_3_rag.search_knowledge_base("Double Bottom reversal", domain_filter="classical")
    res_canon = agent_3_rag.search_knowledge_base("Double Bottom reversal", domain_filter="classical_patterns")

    assert len(res_alias1) > 0
    assert len(res_alias2) > 0
    assert res_alias1[0]["rule_id"] == res_canon[0]["rule_id"]


# ============================================================================
# Tier 1 & 2: Domain 2 — Candlesticks & Tape Retrieval
# ============================================================================

def test_domain_2_bullish_hammer_retrieval():
    """Verify Bullish Hammer query retrieves Steve Nison candlestick bottom rule."""
    query = "Bullish Hammer bottom reversal lower shadow criteria"
    results = agent_3_rag.search_knowledge_base(query, domain_filter="candlesticks_and_tape", top_k=3)
    assert len(results) > 0

    top_rule = results[0]
    assert "HAMMER" in top_rule["rule_id"]
    assert top_rule["domain"] == "candlesticks_and_tape"
    assert "Steve Nison" in top_rule["source_book"]


def test_domain_2_wyckoff_spring_retrieval():
    """Verify Wyckoff Spring query retrieves Phase C volume absorption rule."""
    query = "Wyckoff accumulation Spring Phase C volume absorption"
    results = agent_3_rag.search_knowledge_base(query, domain_filter="candlesticks_and_tape", top_k=3)
    assert len(results) > 0

    top_rule = results[0]
    assert "WYCKOFF" in top_rule["rule_id"] or "SPRING" in top_rule["rule_id"]
    assert "wyckoff" in top_rule["source_book"].lower() or "tape reading" in top_rule["source_book"].lower()


def test_domain_2_bearish_engulfing_retrieval():
    """Verify Bearish Engulfing pattern retrieval."""
    query = "Bearish Engulfing reversal pattern at market top"
    results = agent_3_rag.search_knowledge_base(query, domain_filter="candlesticks_and_tape", top_k=2)
    assert len(results) > 0
    assert any("ENGULFING" in r["rule_id"] for r in results)


# ============================================================================
# Tier 1 & 2: Domain 3 — Gann & Astro Cycles Retrieval & Math Engine
# ============================================================================

def test_domain_3_square_of_9_retrieval():
    """Verify Square of 9 query retrieves W.D. Gann mathematical spiral rule."""
    query = "Gann Square of 9 degree angles 90 180 cardinal resistance"
    results = agent_3_rag.search_knowledge_base(query, domain_filter="gann_and_astro_cycles", top_k=3)
    assert len(results) > 0

    top_rule = results[0]
    assert "GANN" in top_rule["rule_id"] or "SQ9" in top_rule["rule_id"]
    assert top_rule["domain"] == "gann_and_astro_cycles"
    assert "Gann" in top_rule["source_book"]


def test_domain_3_planetary_aspect_retrieval():
    """Verify planetary hard aspect query retrieves Gann astrological cycle rule."""
    query = "Gann planetary celestial hard aspects square opposition transit"
    results = agent_3_rag.search_knowledge_base(query, domain_filter="gann_and_astro_cycles", top_k=3)
    assert len(results) > 0

    top_rule = results[0]
    assert "ASPECT" in top_rule["rule_id"] or "ASTRO" in top_rule["rule_id"] or "PLANETARY" in top_rule["rule_id"]


def test_domain_3_quantitative_tool_sq9_matrix():
    """Verify run_quantitative_tool computes exact Square of 9 levels deterministically."""
    tool_res = agent_3_rag.run_quantitative_tool("square_of_9", price=25000.0)
    assert tool_res["status"] == "success"
    assert tool_res["anchor_price"] == 25000.0
    assert "square_root" in tool_res
    assert "levels" in tool_res or "primary_cardinal_180_resistance" in tool_res

    # Independent oracle calculation: sqrt(25000) = 158.11388...
    # 180° rotation = (sqrt(25000) + 1.0)^2 = (159.11388)^2 = 25317.23
    assert abs(tool_res["primary_cardinal_180_resistance"] - 25317.23) < 1.0


def test_domain_3_quantitative_tool_measured_move():
    """Verify run_quantitative_tool computes measured move targets deterministically."""
    tool_res = agent_3_rag.run_quantitative_tool(
        "measured_move", pattern="Double Top", breakout_price=24000.0, height=800.0
    )
    assert tool_res["pattern"] == "Double Top"
    assert tool_res["direction"] == "BEARISH"
    assert tool_res["breakout_trigger"] == 24000.0
    assert tool_res["pattern_height"] == 800.0
    # Double Top target = breakout - height = 24000 - 800 = 23200
    assert tool_res["target_100_pct"] == 23200.0
    assert tool_res["target_161_8_pct"] == round(24000.0 - (1.618 * 800.0), 2)
    assert "formula" in tool_res


def test_domain_3_quantitative_tool_celestial_aspects():
    """Verify run_quantitative_tool routes celestial aspects without crashing."""
    tool_res = agent_3_rag.run_quantitative_tool("celestial_aspects")
    assert "active_aspects" in tool_res
    assert isinstance(tool_res["active_aspects"], list)


# ============================================================================
# Tier 1 & 2: Domain 4 — Trader Psychology & Tape Retrieval
# ============================================================================

def test_domain_4_livermore_pivotal_point_retrieval():
    """Verify Jesse Livermore pivotal point query retrieves psychology rule."""
    query = "Jesse Livermore pivotal point line of least resistance"
    results = agent_3_rag.search_knowledge_base(query, domain_filter="trader_psychology_tape", top_k=3)
    assert len(results) > 0

    top_rule = results[0]
    assert "PIVOTAL" in top_rule["rule_id"] or "LIVERMORE" in top_rule["rule_id"]
    assert top_rule["domain"] == "trader_psychology_tape"
    assert "Reminiscences" in top_rule["source_book"] or "Livermore" in top_rule["source_book"]


def test_domain_4_cutting_losses_retrieval():
    """Verify loss cutting and capital preservation query retrieves psychology rule."""
    query = "cutting losses quickly never average down losing positions capital preservation"
    results = agent_3_rag.search_knowledge_base(query, domain_filter="trader_psychology_tape", top_k=3)
    assert len(results) > 0

    rule_ids = [r["rule_id"] for r in results]
    assert any("LOSS" in rid or "CAPITAL" in rid or "RISK" in rid for rid in rule_ids)


def test_domain_4_sitting_tight_patience_retrieval():
    """Verify sitting tight and patience query retrieves Livermore rule."""
    query = "big money is not in individual fluctuations but in sitting tight patience"
    results = agent_3_rag.search_knowledge_base(query, domain_filter="trader_psychology_tape", top_k=2)
    assert len(results) > 0
    assert any("SITTING" in r["rule_id"] or "PATIENCE" in r["rule_id"] or "TREND" in r["rule_id"] for r in results)


# ============================================================================
# Tier 2 & 3: Isolation, Zero-Leakage & Combinatorial Robustness
# ============================================================================

def test_zero_match_query_returns_empty_list():
    """Verify zero-match query returns empty list [] (Bug fix verification: NO cross-domain leakage)."""
    # 1. Nonsense query with no domain filter
    res_none = agent_3_rag.search_knowledge_base("xyzqwerty_gobbledygook_unmatched_123456789")
    assert res_none == [], f"Expected empty list for unmatched query, got: {res_none}"

    # 2. Nonsense query with domain filter
    res_filtered = agent_3_rag.search_knowledge_base(
        "alien_spacecraft_quantum_warp_drive", domain_filter="classical_patterns"
    )
    assert res_filtered == [], f"Expected empty list for unmatched filtered query, got: {res_filtered}"


def test_strict_domain_isolation_no_cross_leakage():
    """Verify queries for one domain do not leak into another when domain_filter is active."""
    # Classical query filtered to trader psychology must return either psychology rules or empty, NEVER classical rules
    res = agent_3_rag.search_knowledge_base("Double Top Neckline Breakdown", domain_filter="trader_psychology_tape")
    for r in res:
        assert r["domain"] == "trader_psychology_tape", (
            f"Cross-domain leakage detected! Got {r['rule_id']} ({r['domain']}) under trader_psychology_tape filter"
        )

    # Gann query filtered to classical_patterns
    res_gann = agent_3_rag.search_knowledge_base("Square of 9 degree rotation", domain_filter="classical_patterns")
    for r in res_gann:
        assert r["domain"] == "classical_patterns"


def test_top_k_parameter_bounds():
    """Verify top_k parameter strictly controls the maximum number of returned rules."""
    for k in [1, 2, 4]:
        res = agent_3_rag.search_knowledge_base("neckline breakout volume", domain_filter="classical_patterns", top_k=k)
        assert len(res) <= k


def test_empty_query_string():
    """Verify empty string or whitespace queries return empty list."""
    assert agent_3_rag.search_knowledge_base("") == []
    assert agent_3_rag.search_knowledge_base("   ") == []


def test_unknown_domain_filter_returns_empty():
    """Verify unknown domain filter gracefully returns empty list without exception."""
    res = agent_3_rag.search_knowledge_base("Double Top", domain_filter="non_existent_crypto_domain")
    assert res == []


# ============================================================================
# Tier 4: Real-World Application Scenarios (Offline ask_textbook Integration)
# ============================================================================

def test_scenario_1_classical_double_top_ask_textbook():
    """Scenario 1: Trader analyzes Double Top breakdown offline."""
    res = agent_3_rag.ask_textbook(
        "What is the volume confirmation and neckline breakdown rule for a Double Top?",
        domain="classical_patterns",
        api_key="",
    )
    assert res["status"] == "success"
    assert len(res["matched_rules"]) > 0
    assert any("Double Top" in r["name"] for r in res["matched_rules"])
    assert "tool_data" in res


def test_scenario_2_wyckoff_spring_ask_textbook():
    """Scenario 2: Trader analyzes Wyckoff Spring and Candlestick absorption offline."""
    res = agent_3_rag.ask_textbook(
        "Explain Wyckoff Spring Phase C volume absorption criteria",
        domain="candlesticks_and_tape",
        api_key="",
    )
    assert res["status"] == "success"
    assert len(res["matched_rules"]) > 0
    assert any("Spring" in r["name"] or "Wyckoff" in r["name"] for r in res["matched_rules"])


def test_scenario_3_gann_sq9_ask_textbook_with_inline_price():
    """Scenario 3: Gann Square of 9 query with numeric price triggers automatic math grounding."""
    res = agent_3_rag.ask_textbook(
        "Calculate the Gann Square of 9 cardinal support and resistance for 24500",
        domain="gann_and_astro_cycles",
        api_key="",
    )
    assert res["status"] == "success"
    assert "gann_square_of_9" in res["tool_data"]
    sq9_data = res["tool_data"]["gann_square_of_9"]
    assert sq9_data["status"] == "success"
    assert sq9_data["anchor_price"] == 24500.0


def test_scenario_4_livermore_pivotal_point_ask_textbook():
    """Scenario 4: Trader requests Livermore pivotal point execution rules offline."""
    res = agent_3_rag.ask_textbook(
        "How did Jesse Livermore define and trade pivotal points?",
        domain="trader_psychology_tape",
        api_key="",
    )
    assert res["status"] == "success"
    assert len(res["matched_rules"]) > 0
    assert any("Pivotal Point" in r["name"] for r in res["matched_rules"])


def test_scenario_5_backwards_compatibility_alias():
    """Scenario 5: Verify verify_reversal_pattern backward compatibility alias."""
    res = agent_3_rag.verify_reversal_pattern(
        "Double Bottom neckline breakout rule",
        domain="classical_patterns",
        api_key="",
    )
    assert res["status"] == "success"
    assert len(res["matched_rules"]) > 0
