"""
tests/test_rulebook_schema.py
=============================
Pytest companion test suite for trading rulebook schema and structural integrity.
Enforces:
1. Existence of all 4 rulebook files in core/data/rules/
2. Valid JSON parsing and array structures
3. Conformance to Draft-07 JSON Schema (rulebook.schema.json)
4. Strict Pydantic v2 validation across all 16 canonical and legacy alias fields
5. Zero stub / placeholder text and minimum character lengths
6. 100% Global uniqueness of rule_id across all rulebooks
7. Domain-book and author coherence
8. Presence of substantive quantitative formulas and volume confirmation criteria
9. Adversarial rejection of invalid / mutated rule structures
10. Execution of scripts/validate_rulebooks.py CLI validator
"""

import os
import sys
import json
import re
import subprocess
from pathlib import Path
from typing import Dict, Any, List
import pytest
import jsonschema
from pydantic import ValidationError

from scripts.validate_rulebooks import (
    TradingRuleModel,
    validate_all_rulebooks,
    EXPECTED_RULEBOOK_FILES,
    CANONICAL_FIELDS,
    LEGACY_ALIASES,
    ALL_SCHEMA_FIELDS,
    DOMAIN_AUTHOR_KEYWORDS,
    RULE_ID_REGEX,
    STUB_PATTERN,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
RULES_DIR = ROOT_DIR / "core" / "data" / "rules"
SCHEMA_PATH = RULES_DIR / "rulebook.schema.json"


@pytest.fixture(scope="module")
def draft07_schema() -> Dict[str, Any]:
    assert SCHEMA_PATH.exists(), f"Schema file missing at: {SCHEMA_PATH}"
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        schema = json.load(f)
    jsonschema.Draft7Validator.check_schema(schema)
    return schema


@pytest.fixture(scope="module")
def loaded_rulebooks() -> Dict[str, List[Dict[str, Any]]]:
    rulebooks = {}
    for filename in EXPECTED_RULEBOOK_FILES:
        path = RULES_DIR / filename
        assert path.exists(), f"Rulebook file missing: {path}"
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert isinstance(data, list), f"Expected JSON array in {filename}"
        rulebooks[filename] = data
    return rulebooks


# ============================================================================
# Tier 1 & 2: Structural and Schema Validation Tests
# ============================================================================

def test_all_expected_rulebook_files_exist():
    """Verify all 4 domain-specific rulebook files exist in core/data/rules/."""
    for filename in EXPECTED_RULEBOOK_FILES:
        file_path = RULES_DIR / filename
        assert file_path.exists(), f"Missing rulebook file: {file_path}"
        assert file_path.is_file(), f"Path is not a regular file: {file_path}"
        assert file_path.stat().st_size > 500, f"File {file_path} appears empty or truncated"


def test_rulebook_files_valid_utf8_json(loaded_rulebooks):
    """Verify each rulebook is valid UTF-8 JSON array with non-zero rule count."""
    for filename, rules in loaded_rulebooks.items():
        assert isinstance(rules, list), f"{filename} root must be a list"
        assert len(rules) >= 5, f"{filename} should contain substantial rules (found {len(rules)})"


def test_rulebook_draft07_jsonschema_compliance(draft07_schema, loaded_rulebooks):
    """Verify all 4 rulebooks strictly comply with Draft-07 rulebook.schema.json."""
    validator = jsonschema.Draft7Validator(draft07_schema)
    for filename, rules in loaded_rulebooks.items():
        errors = list(validator.iter_errors(rules))
        assert len(errors) == 0, f"{filename} failed schema validation: {[e.message for e in errors[:5]]}"


@pytest.mark.parametrize("filename", list(EXPECTED_RULEBOOK_FILES.keys()))
def test_pydantic_v2_model_validation_per_file(filename, loaded_rulebooks):
    """Validate every rule entry using Pydantic v2 TradingRuleModel."""
    rules = loaded_rulebooks[filename]
    expected_domain = EXPECTED_RULEBOOK_FILES[filename]

    for idx, rule in enumerate(rules):
        rule_id = rule.get("rule_id", f"INDEX_{idx}")
        try:
            model = TradingRuleModel.model_validate(rule)
            assert model.domain == expected_domain, (
                f"{filename} rule {rule_id} domain '{model.domain}' != expected '{expected_domain}'"
            )
        except ValidationError as ve:
            pytest.fail(f"Pydantic validation failed for {filename} rule {rule_id}: {ve}")


def test_required_canonical_and_legacy_fields_present(loaded_rulebooks):
    """Verify all canonical fields and backward compatibility aliases are present."""
    for filename, rules in loaded_rulebooks.items():
        for rule in rules:
            rule_id = rule.get("rule_id", "UNKNOWN")
            for field in ALL_SCHEMA_FIELDS:
                assert field in rule, f"{filename} rule {rule_id} missing required field '{field}'"
                val = rule[field]
                assert isinstance(val, str), f"{filename} rule {rule_id} field '{field}' must be a string"
                assert len(val.strip()) > 0, f"{filename} rule {rule_id} field '{field}' cannot be empty string"


def test_no_extra_unexpected_fields(loaded_rulebooks):
    """Verify no extra / unexpected fields exist outside the 16 defined schema fields."""
    allowed_fields = set(ALL_SCHEMA_FIELDS)
    for filename, rules in loaded_rulebooks.items():
        for rule in rules:
            extra_keys = set(rule.keys()) - allowed_fields
            assert not extra_keys, f"{filename} rule {rule.get('rule_id')} contains unexpected keys: {extra_keys}"


def test_rule_id_pattern_and_format(loaded_rulebooks):
    """Verify rule_id follows strict uppercase alphanumeric and underscore pattern."""
    for filename, rules in loaded_rulebooks.items():
        for rule in rules:
            rule_id = rule.get("rule_id", "")
            assert RULE_ID_REGEX.match(rule_id), f"Invalid rule_id format in {filename}: '{rule_id}'"
            assert len(rule_id) >= 3, f"rule_id too short in {filename}: '{rule_id}'"


def test_global_rule_id_uniqueness(loaded_rulebooks):
    """Verify that every rule_id is globally unique across all 4 rulebooks."""
    seen_rule_ids = set()
    total_rules = 0

    for filename, rules in loaded_rulebooks.items():
        for rule in rules:
            rule_id = rule.get("rule_id")
            assert rule_id not in seen_rule_ids, (
                f"Duplicate rule_id '{rule_id}' found in {filename}! Rule IDs must be globally unique."
            )
            seen_rule_ids.add(rule_id)
            total_rules += 1

    assert total_rules == len(seen_rule_ids)
    assert total_rules >= 45, f"Expected at least 45 rules across 4 books, found {total_rules}"


def test_no_stubs_or_placeholders(loaded_rulebooks):
    """Verify no rule fields contain stub or placeholder tokens like TBD, N/A, TODO, etc."""
    for filename, rules in loaded_rulebooks.items():
        for rule in rules:
            rule_id = rule.get("rule_id", "UNKNOWN")
            for field_name, field_val in rule.items():
                if isinstance(field_val, str):
                    stripped = field_val.strip()
                    assert not STUB_PATTERN.match(stripped), (
                        f"{filename} rule {rule_id} field '{field_name}' contains stub value: '{field_val}'"
                    )


def test_minimum_character_lengths(loaded_rulebooks):
    """Enforce minimum character lengths corresponding to schema definitions."""
    min_lengths = {
        "rule_id": 3,
        "source_book": 3,
        "chapter": 3,
        "name": 3,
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

    for filename, rules in loaded_rulebooks.items():
        for rule in rules:
            rule_id = rule.get("rule_id", "UNKNOWN")
            for field, min_len in min_lengths.items():
                val = rule.get(field, "")
                assert len(val) >= min_len, (
                    f"{filename} rule {rule_id} field '{field}' length {len(val)} < required {min_len}"
                )


def test_domain_book_and_author_coherence(loaded_rulebooks):
    """Verify that domain matches authoritative authors and source publications."""
    for filename, rules in loaded_rulebooks.items():
        expected_domain = EXPECTED_RULEBOOK_FILES[filename]
        allowed_keywords = DOMAIN_AUTHOR_KEYWORDS[expected_domain]

        for rule in rules:
            rule_id = rule.get("rule_id")
            source_lower = rule.get("source_book", "").lower()
            assert any(kw in source_lower for kw in allowed_keywords), (
                f"{filename} rule {rule_id}: source_book '{rule.get('source_book')}' "
                f"does not cite expected author/book for domain '{expected_domain}'"
            )


def test_substantive_quantitative_formulas(loaded_rulebooks):
    """Verify that target_formula contains mathematical calculation terms or price targets."""
    math_signals = ["+", "-", "*", "/", "=", "%", "target", "formula", "project", "distance", "height", "degree", "sq9", "multiplier", "ratio"]
    for filename, rules in loaded_rulebooks.items():
        for rule in rules:
            formula = rule.get("target_formula", "").lower()
            has_math = any(sig in formula for sig in math_signals)
            assert has_math, (
                f"{filename} rule {rule.get('rule_id')} target_formula missing mathematical syntax: '{rule.get('target_formula')}'"
            )


def test_substantive_volume_confirmation(loaded_rulebooks):
    """Verify that volume_confirmation contains volume-specific criteria or tape turnover."""
    volume_signals = ["volume", "rvol", "turnover", "climax", "heavy", "light", "drying", "surge", "expansion", "absorption", "tape"]
    for filename, rules in loaded_rulebooks.items():
        for rule in rules:
            vol = rule.get("volume_confirmation", "").lower()
            has_vol = any(sig in vol for sig in volume_signals)
            assert has_vol, (
                f"{filename} rule {rule.get('rule_id')} volume_confirmation missing volume terms: '{rule.get('volume_confirmation')}'"
            )


# ============================================================================
# Tier 2 & 3: Adversarial Mutant Injection Tests
# ============================================================================

def test_adversarial_rejection_of_missing_field():
    """Verify Pydantic model rejects a rule with a missing required field."""
    valid_sample = {
        "rule_id": "TEST_MUTANT_RULE",
        "domain": "classical_patterns",
        "source_book": "Technical Analysis of Stock Trends (Edwards & Magee)",
        "chapter": "Chapter IX",
        "name": "Test Pattern",
        "market_context": "Uptrend consolidation structure spanning 4 weeks.",
        "trigger_conditions": "Close strictly above resistance level by 3%.",
        "volume_confirmation": "Volume expansion RVOL >= 1.5 on breakout.",
        "target_formula": "Target = Breakout + Height.",
        "invalidation_rules": "Close below support invalidates pattern.",
        "actionable_takeaway": "Enter strictly on confirmed neckline breakout.",
        "core_thesis": "Uptrend consolidation structure.",
        "execution_trigger": "Close strictly above resistance level by 3%.",
        "volume_filter": "Volume expansion RVOL >= 1.5 on breakout.",
        "measured_target": "Target = Breakout + Height.",
        "invalidation": "Close below support invalidates pattern.",
    }

    # Missing target_formula
    mutant = dict(valid_sample)
    del mutant["target_formula"]
    with pytest.raises(ValidationError):
        TradingRuleModel.model_validate(mutant)


def test_adversarial_rejection_of_invalid_domain():
    """Verify Pydantic model rejects a rule with an unknown domain."""
    mutant = {
        "rule_id": "TEST_INVALID_DOMAIN",
        "domain": "crypto_moon_signals",  # Invalid domain
        "source_book": "Technical Analysis of Stock Trends",
        "chapter": "Chapter 1",
        "name": "Invalid Domain Rule",
        "market_context": "Any market context valid length.",
        "trigger_conditions": "Any trigger conditions valid length.",
        "volume_confirmation": "RVOL >= 1.5",
        "target_formula": "Target = Price * 2",
        "invalidation_rules": "Stop loss below entry point.",
        "actionable_takeaway": "Execute trade upon confirmation.",
        "core_thesis": "Any market context valid length.",
        "execution_trigger": "Any trigger conditions valid length.",
        "volume_filter": "RVOL >= 1.5",
        "measured_target": "Target = Price * 2",
        "invalidation": "Stop loss below entry point.",
    }
    with pytest.raises(ValidationError):
        TradingRuleModel.model_validate(mutant)


def test_adversarial_rejection_of_extra_properties():
    """Verify Pydantic model rejects unexpected extra fields (extra='forbid')."""
    mutant = {
        "rule_id": "TEST_EXTRA_PROPERTY",
        "domain": "classical_patterns",
        "source_book": "Technical Analysis of Stock Trends (Edwards & Magee)",
        "chapter": "Chapter IX",
        "name": "Extra Property Test",
        "market_context": "Uptrend consolidation structure spanning 4 weeks.",
        "trigger_conditions": "Close strictly above resistance level by 3%.",
        "volume_confirmation": "Volume expansion RVOL >= 1.5 on breakout.",
        "target_formula": "Target = Breakout + Height.",
        "invalidation_rules": "Close below support invalidates pattern.",
        "actionable_takeaway": "Enter strictly on confirmed neckline breakout.",
        "core_thesis": "Uptrend consolidation structure.",
        "execution_trigger": "Close strictly above resistance level by 3%.",
        "volume_filter": "Volume expansion RVOL >= 1.5 on breakout.",
        "measured_target": "Target = Breakout + Height.",
        "invalidation": "Close below support invalidates pattern.",
        "forbidden_extra_key": "hallucinated value",
    }
    with pytest.raises(ValidationError):
        TradingRuleModel.model_validate(mutant)


def test_adversarial_rejection_of_stub_values():
    """Verify Pydantic model rejects stub tokens such as TBD, N/A, TODO."""
    mutant = {
        "rule_id": "TEST_STUB_TOKEN",
        "domain": "classical_patterns",
        "source_book": "Technical Analysis of Stock Trends (Edwards & Magee)",
        "chapter": "Chapter IX",
        "name": "Stub Value Test",
        "market_context": "Uptrend consolidation structure spanning 4 weeks.",
        "trigger_conditions": "Close strictly above resistance level by 3%.",
        "volume_confirmation": "TBD",  # Stub
        "target_formula": "Target = Breakout + Height.",
        "invalidation_rules": "Close below support invalidates pattern.",
        "actionable_takeaway": "Enter strictly on confirmed neckline breakout.",
        "core_thesis": "Uptrend consolidation structure.",
        "execution_trigger": "Close strictly above resistance level by 3%.",
        "volume_filter": "Volume expansion RVOL >= 1.5 on breakout.",
        "measured_target": "Target = Breakout + Height.",
        "invalidation": "Close below support invalidates pattern.",
    }
    with pytest.raises(ValidationError):
        TradingRuleModel.model_validate(mutant)


# ============================================================================
# CLI Execution Integration Test
# ============================================================================

def test_validate_rulebooks_script_cli_execution():
    """Verify scripts/validate_rulebooks.py runs cleanly as a CLI script with exit code 0."""
    script_path = ROOT_DIR / "scripts" / "validate_rulebooks.py"
    assert script_path.exists(), f"Validator script missing at: {script_path}"

    res = subprocess.run(
        [sys.executable, str(script_path), "--verbose"],
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, f"Validator script returned non-zero ({res.returncode}):\n{res.stdout}\n{res.stderr}"
    assert "ALL RULEBOOKS ARE 100% VALID" in res.stdout
    assert "Files Validated: 4 / 4" in res.stdout


def test_programmatic_validator_api():
    """Verify validate_all_rulebooks programmatic function returns valid report."""
    report = validate_all_rulebooks(rules_dir=RULES_DIR, schema_path=SCHEMA_PATH)
    assert report.is_valid, f"Programmatic validation failed with errors: {report.errors}"
    assert report.files_validated == 4
    assert report.rules_validated >= 50
    assert len(report.all_rule_ids) == report.rules_validated
