"""
Adversarial Stress Test Suite for Milestone 1 Production Rulebooks & JSON Schema.

Empirically validates:
1. File existence, raw byte encoding, absence of BOM, and JSON parseability.
2. Draft-07 JSON Schema meta-validity and comprehensive schema compliance.
3. Strict enforcement of all 16 canonical and legacy alias fields with additionalProperties: false.
4. Domain isolation and mapping consistency per file.
5. Rule ID regex conformance, within-file uniqueness, and global uniqueness.
6. Anti-stub and whitespace detection (zero TBD/N/A/TODO/empty/whitespace-only values).
7. Minimum character length enforcement across all text fields.
8. Quantitative parameter and mathematical formula consistency across all 4 trading domains.
9. Source book authorship and chapter attribution fidelity.
10. Adversarial mutant injection testing to prove the JSON schema actively catches invalid data.
"""

import json
import re
from pathlib import Path
import pytest
import jsonschema

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
RULES_DIR = WORKSPACE_ROOT / "core" / "data" / "rules"

RULEBOOK_FILES = {
    "1_classical_patterns.json": "classical_patterns",
    "2_candlesticks_and_tape.json": "candlesticks_and_tape",
    "3_gann_and_astro_cycles.json": "gann_and_astro_cycles",
    "4_trader_psychology_tape.json": "trader_psychology_tape",
}
SCHEMA_FILE = "rulebook.schema.json"

REQUIRED_FIELDS = [
    "rule_id",
    "domain",
    "source_book",
    "chapter",
    "name",
    "market_context",
    "trigger_conditions",
    "volume_confirmation",
    "target_formula",
    "invalidation_rules",
    "actionable_takeaway",
    "core_thesis",
    "execution_trigger",
    "volume_filter",
    "measured_target",
    "invalidation",
]

STUB_PATTERN = re.compile(
    r"^(tbd|n/a|na|todo|fixme|placeholder|none|not applicable|unknown|\?+)$",
    re.IGNORECASE,
)
RULE_ID_PATTERN = re.compile(r"^[A-Z0-9_]+$")


@pytest.fixture(scope="module")
def schema():
    schema_path = RULES_DIR / SCHEMA_FILE
    assert schema_path.exists(), f"Schema file not found at {schema_path}"
    with open(schema_path, "r", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def all_rulebooks():
    books = {}
    for filename, expected_domain in RULEBOOK_FILES.items():
        filepath = RULES_DIR / filename
        assert filepath.exists(), f"Rulebook not found at {filepath}"
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        books[filename] = {
            "path": filepath,
            "expected_domain": expected_domain,
            "data": data,
        }
    return books


# ==============================================================================
# Category 1: File Existence, Binary Encoding, No BOM & Raw Integrity
# ==============================================================================

def test_all_files_exist_and_non_empty():
    all_files = list(RULEBOOK_FILES.keys()) + [SCHEMA_FILE]
    for filename in all_files:
        path = RULES_DIR / filename
        assert path.exists(), f"Required file {filename} does not exist in {RULES_DIR}"
        size = path.stat().st_size
        assert size > 500, f"File {filename} is suspiciously small ({size} bytes)"


def test_no_utf8_or_utf16_bom():
    all_files = list(RULEBOOK_FILES.keys()) + [SCHEMA_FILE]
    for filename in all_files:
        path = RULES_DIR / filename
        raw_bytes = path.read_bytes()
        assert not raw_bytes.startswith(b"\xef\xbb\xbf"), (
            f"File {filename} contains a UTF-8 Byte Order Mark (BOM)"
        )
        assert not raw_bytes.startswith(b"\xff\xfe"), (
            f"File {filename} contains a UTF-16 LE BOM"
        )
        assert not raw_bytes.startswith(b"\xfe\xff"), (
            f"File {filename} contains a UTF-16 BE BOM"
        )


def test_strict_utf8_decoding_and_no_illegal_control_chars():
    all_files = list(RULEBOOK_FILES.keys()) + [SCHEMA_FILE]
    for filename in all_files:
        path = RULES_DIR / filename
        raw_bytes = path.read_bytes()
        # Strictly decodes as UTF-8
        text = raw_bytes.decode("utf-8")
        assert len(text) > 0

        # Scan for unescaped raw control characters (ASCII 0x00 to 0x1F, except \t, \n, \r)
        illegal_control_chars = [
            b for b in raw_bytes
            if b < 32 and b not in (ord("\t"), ord("\n"), ord("\r"))
        ]
        assert len(illegal_control_chars) == 0, (
            f"File {filename} contains {len(illegal_control_chars)} illegal control character bytes: "
            f"{set(illegal_control_chars)}"
        )


def test_json_parseability_and_root_structures(all_rulebooks, schema):
    assert isinstance(schema, dict), "rulebook.schema.json root must be a JSON object"
    assert schema.get("type") == "array", "Schema root type must specify 'array'"

    total_rules = 0
    for filename, book in all_rulebooks.items():
        data = book["data"]
        assert isinstance(data, list), f"{filename} root must be a JSON list/array"
        assert len(data) >= 8, f"{filename} contains fewer than 8 rules ({len(data)})"
        total_rules += len(data)

    assert total_rules >= 45, f"Expected at least 45 total rules, found {total_rules}"


# ==============================================================================
# Category 2: JSON Schema Meta-Validation & Compliance
# ==============================================================================

def test_schema_meta_validity(schema):
    """Verify that rulebook.schema.json is a valid Draft-07 JSON Schema."""
    jsonschema.Draft7Validator.check_schema(schema)


def test_rulebooks_strictly_validate_against_schema(all_rulebooks, schema):
    validator = jsonschema.Draft7Validator(schema)
    validation_errors = []

    for filename, book in all_rulebooks.items():
        data = book["data"]
        for idx, rule in enumerate(data):
            rule_id = rule.get("rule_id", f"INDEX_{idx}")
            for error in validator.iter_errors([rule]):
                validation_errors.append(
                    f"{filename} [rule {rule_id}]: {error.message} (path: {list(error.path)})"
                )

    assert len(validation_errors) == 0, (
        f"Encountered {len(validation_errors)} schema validation errors:\n"
        + "\n".join(validation_errors[:20])
    )


def test_required_16_fields_present_and_no_additional_properties(all_rulebooks):
    expected_keys_set = set(REQUIRED_FIELDS)

    for filename, book in all_rulebooks.items():
        for rule in book["data"]:
            rule_id = rule.get("rule_id", "UNKNOWN")
            rule_keys = set(rule.keys())

            missing = expected_keys_set - rule_keys
            extra = rule_keys - expected_keys_set

            assert not missing, f"{filename} rule {rule_id} is missing required fields: {missing}"
            assert not extra, f"{filename} rule {rule_id} has disallowed extra fields: {extra}"


# ==============================================================================
# Category 3: Domain Isolation & Mapping
# ==============================================================================

def test_domain_isolation_per_file(all_rulebooks):
    for filename, book in all_rulebooks.items():
        expected_domain = book["expected_domain"]
        for rule in book["data"]:
            rule_id = rule["rule_id"]
            actual_domain = rule["domain"]
            assert actual_domain == expected_domain, (
                f"Domain mismatch in {filename} for rule {rule_id}: "
                f"expected '{expected_domain}', got '{actual_domain}'"
            )


# ==============================================================================
# Category 4: Rule ID Syntax & Global Uniqueness
# ==============================================================================

def test_rule_id_syntax_and_length(all_rulebooks):
    for filename, book in all_rulebooks.items():
        for rule in book["data"]:
            rule_id = rule["rule_id"]
            assert RULE_ID_PATTERN.match(rule_id), (
                f"Rule ID '{rule_id}' in {filename} violates regex pattern ^[A-Z0-9_]+$"
            )
            assert len(rule_id) >= 3, f"Rule ID '{rule_id}' is shorter than 3 characters"


def test_within_file_rule_id_uniqueness(all_rulebooks):
    for filename, book in all_rulebooks.items():
        ids = [rule["rule_id"] for rule in book["data"]]
        duplicates = [rid for rid in ids if ids.count(rid) > 1]
        assert not duplicates, (
            f"Duplicate rule IDs found within {filename}: {set(duplicates)}"
        )


def test_global_rule_id_uniqueness(all_rulebooks):
    all_ids = []
    for filename, book in all_rulebooks.items():
        for rule in book["data"]:
            all_ids.append((rule["rule_id"], filename))

    id_counts = {}
    for rid, fname in all_ids:
        id_counts.setdefault(rid, []).append(fname)

    collisions = {rid: fnames for rid, fnames in id_counts.items() if len(fnames) > 1}
    assert not collisions, f"Global rule ID collisions detected across files: {collisions}"
    assert len(all_ids) == len(id_counts), "Total rules count does not match unique IDs count"


def test_rule_name_global_uniqueness(all_rulebooks):
    names = {}
    for filename, book in all_rulebooks.items():
        for rule in book["data"]:
            name = rule["name"].strip().lower()
            names.setdefault(name, []).append((rule["rule_id"], filename))

    duplicate_names = {name: occs for name, occs in names.items() if len(occs) > 1}
    assert not duplicate_names, (
        f"Duplicate rule names detected across files: {duplicate_names}"
    )


# ==============================================================================
# Category 5: Anti-Stub, Whitespace & Content Quality
# ==============================================================================

def test_no_empty_or_whitespace_strings(all_rulebooks):
    for filename, book in all_rulebooks.items():
        for rule in book["data"]:
            rule_id = rule["rule_id"]
            for field, val in rule.items():
                assert isinstance(val, str), (
                    f"{filename} [{rule_id}] field '{field}' is not a string: {type(val)}"
                )
                assert len(val.strip()) > 0, (
                    f"{filename} [{rule_id}] field '{field}' is empty or whitespace-only"
                )


def test_no_stub_or_placeholder_content(all_rulebooks):
    for filename, book in all_rulebooks.items():
        for rule in book["data"]:
            rule_id = rule["rule_id"]
            for field, val in rule.items():
                stripped = val.strip()
                assert not STUB_PATTERN.match(stripped), (
                    f"{filename} [{rule_id}] field '{field}' contains stub value: '{stripped}'"
                )
                assert "lorem ipsum" not in stripped.lower(), (
                    f"{filename} [{rule_id}] field '{field}' contains placeholder lorem ipsum"
                )


def test_minimum_character_lengths(all_rulebooks):
    min_length_spec = {
        "rule_id": 3,
        "name": 3,
        "source_book": 3,
        "chapter": 3,
        "market_context": 10,
        "trigger_conditions": 10,
        "volume_confirmation": 5,
        "target_formula": 5,
        "invalidation_rules": 10,
        "actionable_takeaway": 10,
        "core_thesis": 10,
        "execution_trigger": 10,
        "volume_filter": 5,
        "measured_target": 5,
        "invalidation": 10,
    }

    for filename, book in all_rulebooks.items():
        for rule in book["data"]:
            rule_id = rule["rule_id"]
            for field, min_len in min_length_spec.items():
                val = rule[field]
                actual_len = len(val.strip())
                assert actual_len >= min_len, (
                    f"{filename} [{rule_id}] field '{field}' length {actual_len} is below "
                    f"required minimum {min_len}: '{val}'"
                )


# ==============================================================================
# Category 6: Domain Mathematical & Quantitative Parameter Consistency
# ==============================================================================

def test_classical_patterns_mathematical_parameters(all_rulebooks):
    classical_rules = all_rulebooks["1_classical_patterns.json"]["data"]
    for rule in classical_rules:
        rid = rule["rule_id"]
        target = rule["target_formula"]
        trigger = rule["trigger_conditions"]
        volume = rule["volume_confirmation"]

        # Classical target formula must specify mathematical operations or projections
        has_math_op = any(op in target for op in ["=", "+", "-", "*", "/", "Target", "objective", "Height"])
        assert has_math_op, f"Classical rule {rid} target_formula lacks mathematical operators: '{target}'"

        # Trigger conditions must have numerical/percentage or close penetration criteria
        has_numeric_trigger = bool(re.search(r"(\d+(\.\d+)?%|\bclose\b|\bbreakout\b|\bbreakdown\b|\bpenetration\b)", trigger, re.IGNORECASE))
        assert has_numeric_trigger, f"Classical rule {rid} trigger_conditions lacks concrete criteria: '{trigger}'"

        # Volume confirmation must have volume criteria (RVOL, turnover, drying, surge)
        has_volume_metric = bool(re.search(r"(RVOL|volume|turnover|expansion|drying|surge)", volume, re.IGNORECASE))
        assert has_volume_metric, f"Classical rule {rid} volume_confirmation lacks volume metrics: '{volume}'"


def test_candlesticks_and_tape_parameters(all_rulebooks):
    candle_rules = all_rulebooks["2_candlesticks_and_tape.json"]["data"]
    for rule in candle_rules:
        rid = rule["rule_id"]
        trigger = rule["trigger_conditions"]
        invalidation = rule["invalidation_rules"]

        # Must mention candle morphology (shadow, body, wick, close, open, ratio) or tape dynamics (absorption, climax, spread, delta, phase)
        has_morphology = bool(re.search(
            r"(shadow|body|wick|close|open|candle|ratio|absorption|climax|spread|volume|delta|phase|spring|utad|sos)",
            trigger,
            re.IGNORECASE,
        ))
        assert has_morphology, f"Candlestick/Tape rule {rid} lacks structural morphology in trigger: '{trigger}'"

        # Invalidation must specify concrete stop level or threshold
        has_invalidation_level = bool(re.search(
            r"(\d+(\.\d+)?%|stop|close|low|high|below|above|breach)",
            invalidation,
            re.IGNORECASE,
        ))
        assert has_invalidation_level, f"Candlestick/Tape rule {rid} lacks concrete invalidation level: '{invalidation}'"


def test_gann_and_astro_cycles_parameters(all_rulebooks):
    gann_rules = all_rulebooks["3_gann_and_astro_cycles.json"]["data"]
    for rule in gann_rules:
        rid = rule["rule_id"]
        trigger = rule["trigger_conditions"]
        target = rule["target_formula"]

        # Gann rules must reference concrete numerical angles, degrees, harmonic divisions, or time units
        has_gann_metrics = bool(re.search(
            r"(\b\d+°|\b\d+ degrees\b|1x1|2x1|1x2|square of 9|sqrt|\b45\b|\b90\b|\b180\b|\b270\b|\b360\b|\b50%\b|harmonic|octave|aspect|cycle|days|time)",
            trigger + " " + target,
            re.IGNORECASE,
        ))
        assert has_gann_metrics, f"Gann rule {rid} lacks mathematical angles/cycles in trigger/target: '{trigger}'"


def test_trader_psychology_tape_parameters(all_rulebooks):
    psych_rules = all_rulebooks["4_trader_psychology_tape.json"]["data"]
    for rule in psych_rules:
        rid = rule["rule_id"]
        trigger = rule["trigger_conditions"]
        invalidation = rule["invalidation_rules"]

        # Trader psychology rules must enforce concrete trade management parameters (stops, position sizes, tranches, pivotal levels)
        has_trade_params = bool(re.search(
            r"(\d+(\.\d+)?%|point|pivot|stop|loss|profit|tranche|probe|pyramid|risk|close)",
            trigger + " " + invalidation,
            re.IGNORECASE,
        ))
        assert has_trade_params, f"Psychology rule {rid} lacks concrete parameters: '{trigger}' | '{invalidation}'"


# ==============================================================================
# Category 7: Source Book Attribution Fidelity
# ==============================================================================

def test_source_book_attribution_fidelity(all_rulebooks):
    domain_author_keywords = {
        "1_classical_patterns.json": ["edwards", "magee", "murphy"],
        "2_candlesticks_and_tape.json": ["nison", "tape", "wyckoff"],
        "3_gann_and_astro_cycles.json": ["gann"],
        "4_trader_psychology_tape.json": ["livermore", "lefevre", "lefèvre", "reminiscences", "gann"],
    }

    for filename, expected_keywords in domain_author_keywords.items():
        rules = all_rulebooks[filename]["data"]
        for rule in rules:
            rid = rule["rule_id"]
            book_str = rule["source_book"].lower()
            matches = any(kw in book_str for kw in expected_keywords)
            assert matches, (
                f"{filename} rule {rid} has source_book '{rule['source_book']}' "
                f"which does not match expected authors/books {expected_keywords}"
            )


# ==============================================================================
# Category 8: Adversarial Mutant Injection (Negative Testing Against Schema)
# ==============================================================================

def test_schema_rejects_missing_required_field(schema, all_rulebooks):
    validator = jsonschema.Draft7Validator(schema)
    sample_rule = dict(all_rulebooks["1_classical_patterns.json"]["data"][0])
    del sample_rule["actionable_takeaway"]

    errors = list(validator.iter_errors([sample_rule]))
    assert len(errors) > 0, "Schema failed to reject a rule missing required 'actionable_takeaway'"
    assert "actionable_takeaway" in str(errors[0]), f"Unexpected error: {errors[0]}"


def test_schema_rejects_disallowed_additional_property(schema, all_rulebooks):
    validator = jsonschema.Draft7Validator(schema)
    sample_rule = dict(all_rulebooks["1_classical_patterns.json"]["data"][0])
    sample_rule["unauthorized_field"] = "malicious payload"

    errors = list(validator.iter_errors([sample_rule]))
    assert len(errors) > 0, "Schema failed to reject a rule containing an unauthorized additionalProperty"
    assert "unauthorized_field" in str(errors[0])


def test_schema_rejects_invalid_domain_enum(schema, all_rulebooks):
    validator = jsonschema.Draft7Validator(schema)
    sample_rule = dict(all_rulebooks["1_classical_patterns.json"]["data"][0])
    sample_rule["domain"] = "crypto_pump_and_dump"

    errors = list(validator.iter_errors([sample_rule]))
    assert len(errors) > 0, "Schema failed to reject a rule with an invalid domain enum value"


def test_schema_rejects_invalid_rule_id_format(schema, all_rulebooks):
    validator = jsonschema.Draft7Validator(schema)
    sample_rule = dict(all_rulebooks["1_classical_patterns.json"]["data"][0])
    sample_rule["rule_id"] = "invalid-rule-with-hyphens-and-lowercase"

    errors = list(validator.iter_errors([sample_rule]))
    assert len(errors) > 0, "Schema failed to reject a rule_id violating uppercase alphanumeric pattern"


def test_schema_rejects_short_string(schema, all_rulebooks):
    validator = jsonschema.Draft7Validator(schema)
    sample_rule = dict(all_rulebooks["1_classical_patterns.json"]["data"][0])
    sample_rule["name"] = "AB"  # minLength: 3

    errors = list(validator.iter_errors([sample_rule]))
    assert len(errors) > 0, "Schema failed to reject a rule with name shorter than minLength 3"


def test_schema_rejects_non_array_root(schema, all_rulebooks):
    validator = jsonschema.Draft7Validator(schema)
    sample_rule = dict(all_rulebooks["1_classical_patterns.json"]["data"][0])

    errors = list(validator.iter_errors(sample_rule))  # passing dict instead of list
    assert len(errors) > 0, "Schema failed to reject a non-array root element"


if __name__ == "__main__":
    pytest.main(["-v", __file__])
