# Project: Trading Rulebooks Distillation & Agent 3 RAG Reconfiguration

## Architecture
- **Data Layer (`core/data/rules/`)**:
  - `1_classical_patterns.json` (13 rules: Edwards & Magee, John J. Murphy) [CREATED & VERIFIED]
  - `2_candlesticks_and_tape.json` (19 rules: Steve Nison, Studies in Tape Reading, Wyckoff) [CREATED & VERIFIED]
  - `3_gann_and_astro_cycles.json` (10 rules: W.D. Gann works) [CREATED & VERIFIED]
  - `4_trader_psychology_tape.json` (10 rules: Reminiscences of a Stock Operator, Truth of the Stock Tape) [CREATED & VERIFIED]
  - `rulebook.schema.json` (Draft-07 JSON Schema) [CREATED & VERIFIED]
- **Knowledge Retrieval Layer (`core/agents/agent_3_rag.py`)**:
  - In-memory high-throughput deterministic rule retrieval.
  - Multi-file rule aggregation from `core/data/rules/` with canonical domain tagging.
  - Strict domain filtering with zero-leakage fallback (empty list on no match).
  - Deterministic integration with `core.tools.ta_math_engine` (`calculate_sq9_matrix`, `calculate_measured_move`, `check_active_celestial_aspects`).
  - Elimination of obsolete FAISS/Chroma/NSE dependencies.
- **Validation & Test Layer**:
  - `scripts/validate_rulebooks.py` (CLI + API) and `tests/test_rulebook_schema.py` (22 tests) [VERIFIED & PASSING]
  - `tests/test_agent_3_retrieval.py` (28 tests) [VERIFIED & PASSING]
  - Total 50/50 tests passing in 4.19s.

## Feature Inventory
| # | Feature | Description | Milestone | Source | Status |
|---|---------|-------------|-----------|--------|:------:|
| 1 | Classical Patterns Rulebook | `core/data/rules/1_classical_patterns.json` containing classical chart patterns, neckline breakouts, RVOL criteria, and measured move formulas from Edwards & Magee and Murphy | M1 | Survey (Edwards & Magee PDF, Murphy) | DONE |
| 2 | Candlesticks & Tape Rulebook | `core/data/rules/2_candlesticks_and_tape.json` containing candlestick patterns, tape reading dynamics, and Wyckoff phases from Steve Nison and Wyckoff | M1 | Survey (Nison, Studies in Tape Reading, wyckoff_engine.py) | DONE |
| 3 | Gann & Astro Cycles Rulebook | `core/data/rules/3_gann_and_astro_cycles.json` containing Square of 9, Master Calculators, time cycles, and planetary aspects from Gann works | M1 | Survey (wdgannbook.pdf, Tunnel Thru the Air, gann_math.py) | DONE |
| 4 | Trader Psychology & Tape Rulebook | `core/data/rules/4_trader_psychology_tape.json` containing pivotal points, line of least resistance, loss cutting, and tape rules from Livermore and Gann | M1 | Survey (Reminiscences PDF, Gann Speculation Course) | DONE |
| 5 | Agent 3 Multi-Rulebook Loading | Update `load_rules()` in `agent_3_rag.py` to dynamically load all 4 rulebooks from `core/data/rules/` | M2 | Survey (agent_3_rag.py) | DONE |
| 6 | Agent 3 Strict Domain Filtering | Fix zero-match cross-domain leakage fallback (Line 108) and enforce strict domain bounds and expanded keyword indexing | M2 | Survey (agent_3_rag.py) | DONE |
| 7 | Obsolete RAG Source Decoupling | Purge obsolete FAISS/Chroma/NSE references from Agent 3 and ensure zero obsolete dependencies | M2 | Survey (agent_3_rag.py, legacy artifacts) | DONE |
| 8 | Rulebook Programmatic Schema Validator | `scripts/validate_rulebooks.py` and `tests/test_rulebook_schema.py` enforcing presence, valid JSON, required fields, and constraints | M3 | Survey (Pydantic v2 / JSON Schema) | DONE |
| 9 | Agent 3 Automated Retrieval Test Suite | `tests/test_agent_3_retrieval.py` verifying accurate rule retrieval across all 4 domains without external API requirements | M3 | Survey (Pytest / Agent 3 interface) | DONE |
| 10 | 100% E2E Pass & Adversarial Hardening | End-to-end verification of all tests passing and adversarial stress testing against edge queries | M4 | Final Acceptance Criteria | DONE |

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|:------:|
| M1 | Domain Rulebooks Distillation | Extract and author the 4 JSON rulebooks in `core/data/rules/` conforming to strict schema | none | DONE |
| M2 | Agent 3 RAG Reconfiguration | Reconfigure `core/agents/agent_3_rag.py` to exclusively query `core/data/rules/*.json` | M1 | DONE |
| M3 | Programmatic Validation & Retrieval Tests (E2E Track) | Implement `scripts/validate_rulebooks.py`, `tests/test_rulebook_schema.py`, `tests/test_agent_3_retrieval.py`, and `TEST_READY.md` | Interface Contracts | DONE |
| M4 | Final Milestone: 100% E2E Pass & Adversarial Hardening | Execute full test suite, verify 100% pass across all 4 domains, adversarial coverage hardening | M1, M2, M3 | DONE |

## Interface Contracts

### Rulebook Schema Contract (`core/data/rules/*.json`)
Every rule entry in each of the 4 rulebooks is a JSON object containing the following keys (with non-empty strings and minimum character lengths):
- `rule_id`: String, uppercase alphanumeric with underscores (e.g. `EM_DOUBLE_TOP_NECKLINE`). Globally unique across all 4 files.
- `domain`: String, one of `classical_patterns`, `candlesticks_and_tape`, `gann_and_astro_cycles`, `trader_psychology_tape`.
- `source_book`: String, title of the source book.
- `chapter`: String, chapter or section name.
- `name`: String, concise pattern/rule name.
- `market_context` (and `core_thesis`): String, prerequisite market regime and trend context.
- `trigger_conditions` (and `execution_trigger`): String, strict executable breakout/entry parameters.
- `volume_confirmation` (and `volume_filter`): String, volume requirements (e.g. RVOL >= 1.3, drying volume).
- `target_formula` (and `measured_target`): String, mathematical formula or numerical price projection.
- `invalidation_rules` (and `invalidation`): String, stop loss / invalidation criteria.
- `actionable_takeaway`: String, direct execution directive.

### Agent 3 Public Interface Contract (`core/agents/agent_3_rag.py`)
- `load_rules(force_reload: bool = False) -> List[Dict[str, Any]]`: Returns aggregated list of 52 rules from `core/data/rules/*.json`.
- `search_knowledge_base(query: str, domain_filter: Optional[str] = None, top_k: int = 3) -> List[Dict[str, Any]]`: Returns ranked list of matching rule dicts. If no match, returns `[]` (never leaks unrelated domain rules).
- `run_quantitative_tool(tool_name: str, **kwargs) -> Dict[str, Any]`: Deterministic math tool router.
- `ask_textbook(question: str, symbol: Optional[str] = None, domain: Optional[str] = None, api_key: Optional[str] = None) -> Dict[str, Any]`: Master entry point returning dict with `status`, `matched_rules`, `tool_data`, `answer`.
- `get_active_rulebook_sources() -> List[str]`: Returns list of active rulebook file paths loaded.

## Code Layout
- `core/data/rules/`:
  - `1_classical_patterns.json`
  - `2_candlesticks_and_tape.json`
  - `3_gann_and_astro_cycles.json`
  - `4_trader_psychology_tape.json`
  - `rulebook.schema.json`
- `core/agents/`:
  - `agent_3_rag.py`
- `scripts/`:
  - `validate_rulebooks.py`
- `tests/`:
  - `test_rulebook_schema.py`
  - `test_agent_3_retrieval.py`
- Root / Metadata:
  - `PROJECT.md`
  - `TEST_INFRA.md`
  - `TEST_READY.md`
