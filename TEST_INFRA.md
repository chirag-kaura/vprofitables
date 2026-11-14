# E2E Test Infra: Trading Rulebooks & Agent 3 RAG

## Test Philosophy
- Opaque-box, requirement-driven. Derived from `ORIGINAL_REQUEST.md` and user-facing requirements, not implementation design.
- Methodology: Category-Partition + Boundary Value Analysis + Pairwise Combinatorial Testing + Real-World Workload Testing across all 4 rulebook domains.

## Feature Inventory
| # | Feature | Source (requirement) | Tier 1 | Tier 2 | Tier 3 |
|---|---------|---------------------|:------:|:------:|:------:|
| 1 | Classical Patterns Rulebook | ORIGINAL_REQUEST §R1 | 5 | 5 | ✓ |
| 2 | Candlesticks & Tape Rulebook | ORIGINAL_REQUEST §R1 | 5 | 5 | ✓ |
| 3 | Gann & Astro Cycles Rulebook | ORIGINAL_REQUEST §R1 | 5 | 5 | ✓ |
| 4 | Trader Psychology & Tape Rulebook | ORIGINAL_REQUEST §R1 | 5 | 5 | ✓ |
| 5 | Agent 3 Exclusivity & Multi-Rulebook Loading | ORIGINAL_REQUEST §R2 | 5 | 5 | ✓ |
| 6 | Schema Validation Automation | ORIGINAL_REQUEST §R3 | 5 | 5 | ✓ |
| 7 | Deterministic Multi-Domain Retrieval | ORIGINAL_REQUEST §R3 | 5 | 5 | ✓ |

## Test Architecture
- **Schema & Rulebook Validator**:
  - Script: `scripts/validate_rulebooks.py`
  - Pytest Suite: `tests/test_rulebook_schema.py`
  - Invocation: `python scripts/validate_rulebooks.py` or `python -m pytest tests/test_rulebook_schema.py`
  - Semantics: Exit 0 on 100% pass, validates all 4 JSON files, parses JSON, checks non-empty required fields, string lengths, unique IDs, and domain-source coherence.
- **Agent 3 Retrieval Test Suite**:
  - Pytest Suite: `tests/test_agent_3_retrieval.py`
  - Invocation: `python -m pytest tests/test_agent_3_retrieval.py`
  - Semantics: Exit 0 on 100% pass, tests domain filtering, keyword matching, zero-match behavior (no cross-domain leakage), and deterministic math engine integration across all 4 domains offline without requiring Groq API keys.

## Real-World Application Scenarios (Tier 4)
| # | Scenario | Features Exercised | Complexity |
|---|----------|--------------------|------------|
| 1 | Classical Reversal with Volume Breakdown (Double Top / H&S) | F1, F5, F7 | Medium |
| 2 | Wyckoff Accumulation Phase C Spring with Candlestick Absorption | F2, F5, F7 | High |
| 3 | Gann Square of 9 Mathematical Price & Time Calculation | F3, F5, F7 | High |
| 4 | Livermore Pivotal Point Trend Trading & Risk Discipline | F4, F5, F7 | Medium |
| 5 | Cross-Domain Multi-Methodology Confluence & Isolation | F1, F2, F3, F4, F5, F7 | High |

## Coverage Thresholds
- Tier 1: ≥5 test cases per feature (35+ test cases)
- Tier 2: ≥5 boundary/corner cases per feature (35+ test cases)
- Tier 3: Pairwise coverage of major feature interactions
- Tier 4: ≥5 realistic application scenarios
- Total Target: Comprehensive test harness with 100% passing rate
