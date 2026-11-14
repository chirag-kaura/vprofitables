"""
scripts/validate_rulebooks.py
=============================
Programmatic Validation Script for Trading Rulebooks.
Enforces strict schema compliance, structural integrity, field lengths,
author-domain coherence, and global rule ID uniqueness across:
1. core/data/rules/1_classical_patterns.json
2. core/data/rules/2_candlesticks_and_tape.json
3. core/data/rules/3_gann_and_astro_cycles.json
4. core/data/rules/4_trader_psychology_tape.json

Can be run as a standalone CLI script:
    python scripts/validate_rulebooks.py [--rules-dir PATH] [--schema PATH] [--verbose]
Returns exit code 0 on pass, non-zero on failure.
"""

import sys
import os
import re
import json
import argparse
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional, Set
import jsonschema
from pydantic import BaseModel, Field, field_validator, ValidationError
from typing import Literal

# Canonical trading domains
DomainType = Literal[
    "classical_patterns",
    "candlesticks_and_tape",
    "gann_and_astro_cycles",
    "trader_psychology_tape",
]

EXPECTED_RULEBOOK_FILES = {
    "1_classical_patterns.json": "classical_patterns",
    "2_candlesticks_and_tape.json": "candlesticks_and_tape",
    "3_gann_and_astro_cycles.json": "gann_and_astro_cycles",
    "4_trader_psychology_tape.json": "trader_psychology_tape",
}

CANONICAL_FIELDS = [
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
]

LEGACY_ALIASES = [
    "core_thesis",
    "execution_trigger",
    "volume_filter",
    "measured_target",
    "invalidation",
]

ALL_SCHEMA_FIELDS = CANONICAL_FIELDS + LEGACY_ALIASES

STUB_PATTERN = re.compile(
    r"^(tbd|n/a|na|todo|fixme|placeholder|none|not applicable|unknown|\?+)$",
    re.IGNORECASE,
)

RULE_ID_REGEX = re.compile(r"^[A-Z0-9_]+$")

# Domain to allowed authoritative authors/books
DOMAIN_AUTHOR_KEYWORDS = {
    "classical_patterns": [
        "edwards", "magee", "murphy", "technical analysis of stock trends",
        "technical analysis of the financial markets"
    ],
    "candlesticks_and_tape": [
        "nison", "wyckoff", "rollo tape", "japanese candlestick",
        "studies in tape reading"
    ],
    "gann_and_astro_cycles": [
        "gann", "wall street stock selector", "truth of the stock tape",
        "45 years", "tunnel thru the air", "master stock market course", "gann_math"
    ],
    "trader_psychology_tape": [
        "reminiscences", "lefevre", "lefèvre", "livermore", "gann",
        "truth of the stock tape", "wyckoff", "how to trade in stocks"
    ],
}


class TradingRuleModel(BaseModel):
    """Pydantic v2 validation model for trading rule schema integrity."""
    rule_id: str = Field(..., min_length=3, pattern=r"^[A-Z0-9_]+$")
    domain: DomainType
    source_book: str = Field(..., min_length=3)
    chapter: str = Field(..., min_length=3)
    name: str = Field(..., min_length=3)
    market_context: str = Field(..., min_length=10)
    trigger_conditions: str = Field(..., min_length=10)
    volume_confirmation: str = Field(..., min_length=5)
    target_formula: str = Field(..., min_length=5)
    invalidation_rules: str = Field(..., min_length=10)
    actionable_takeaway: str = Field(..., min_length=10)

    # Legacy alias fields
    core_thesis: str = Field(..., min_length=10)
    execution_trigger: str = Field(..., min_length=10)
    volume_filter: str = Field(..., min_length=5)
    measured_target: str = Field(..., min_length=5)
    invalidation: str = Field(..., min_length=10)

    model_config = {
        "extra": "forbid"
    }

    @field_validator("*", mode="before")
    @classmethod
    def check_non_empty_and_no_stubs(cls, v: Any, info) -> Any:
        if isinstance(v, str):
            stripped = v.strip()
            if not stripped:
                raise ValueError(f"Field '{info.field_name}' must not be empty or whitespace only")
            if STUB_PATTERN.match(stripped):
                raise ValueError(f"Field '{info.field_name}' contains placeholder/stub: '{v}'")
        return v


class ValidationReport:
    """Collects and formats validation results."""

    def __init__(self):
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.passed_checks: List[str] = []
        self.files_validated: int = 0
        self.rules_validated: int = 0
        self.all_rule_ids: Set[str] = set()

    @property
    def is_valid(self) -> bool:
        return len(self.errors) == 0

    def add_error(self, message: str):
        self.errors.append(message)

    def add_warning(self, message: str):
        self.warnings.append(message)

    def add_passed(self, check_name: str):
        self.passed_checks.append(check_name)


def validate_file_existence(rules_dir: Path, report: ValidationReport) -> Dict[str, Path]:
    """Verifies that all 4 expected rulebook JSON files exist."""
    found_files = {}
    for filename, expected_domain in EXPECTED_RULEBOOK_FILES.items():
        file_path = rules_dir / filename
        if not file_path.exists():
            report.add_error(f"Missing required rulebook file: {file_path}")
        elif not file_path.is_file():
            report.add_error(f"Path is not a regular file: {file_path}")
        else:
            found_files[filename] = file_path
    
    if len(found_files) == len(EXPECTED_RULEBOOK_FILES):
        report.add_passed(f"All {len(EXPECTED_RULEBOOK_FILES)} expected rulebook files exist")
    return found_files


def load_and_verify_json(file_path: Path, report: ValidationReport) -> Optional[List[Dict[str, Any]]]:
    """Verifies valid JSON syntax and root array structure."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            report.add_error(f"{file_path.name}: Root structure must be a JSON array (list), found {type(data).__name__}")
            return None
        if len(data) == 0:
            report.add_error(f"{file_path.name}: Rulebook array is empty (0 rules)")
            return None
        return data
    except UnicodeDecodeError as ude:
        report.add_error(f"{file_path.name}: UTF-8 decode error: {ude}")
        return None
    except json.JSONDecodeError as jde:
        report.add_error(f"{file_path.name}: Invalid JSON syntax at line {jde.lineno}, col {jde.colno}: {jde.msg}")
        return None
    except Exception as e:
        report.add_error(f"{file_path.name}: Unexpected error reading file: {e}")
        return None


def validate_draft07_schema(
    file_path: Path,
    rules_data: List[Dict[str, Any]],
    schema_data: Dict[str, Any],
    report: ValidationReport
):
    """Validates rules_data against Draft-07 JSON Schema."""
    validator = jsonschema.Draft7Validator(schema_data)
    errors = sorted(validator.iter_errors(rules_data), key=lambda e: e.path)
    if errors:
        for err in errors[:10]:  # limit to first 10 for readability
            rule_idx = err.path[0] if err.path else "root"
            field_name = err.path[1] if len(err.path) > 1 else ""
            report.add_error(
                f"{file_path.name} [Rule #{rule_idx}{f'.{field_name}' if field_name else ''}]: "
                f"Draft-07 Schema violation: {err.message}"
            )
        if len(errors) > 10:
            report.add_error(f"{file_path.name}: ... and {len(errors) - 10} more schema violations")
    else:
        report.add_passed(f"{file_path.name}: Passed Draft-07 JSON Schema validation")


def validate_rule_entry_pydantic(
    file_path: Path,
    idx: int,
    rule: Dict[str, Any],
    report: ValidationReport
) -> Optional[TradingRuleModel]:
    """Validates an individual rule dictionary with Pydantic v2."""
    try:
        model = TradingRuleModel.model_validate(rule)
        return model
    except ValidationError as ve:
        for err in ve.errors():
            loc = " -> ".join(str(p) for p in err["loc"])
            msg = err["msg"]
            report.add_error(f"{file_path.name} [Rule #{idx} ({rule.get('rule_id', 'UNKNOWN')})]: Field '{loc}' failed: {msg}")
        return None


def check_domain_book_coherence(
    file_path: Path,
    expected_domain: str,
    rule_model: TradingRuleModel,
    report: ValidationReport
):
    """Verifies that rule domain matches file domain and citations match authoritative authors."""
    # 1. Domain match
    if rule_model.domain != expected_domain:
        report.add_error(
            f"{file_path.name} [{rule_model.rule_id}]: Domain mismatch! "
            f"Expected '{expected_domain}', got '{rule_model.domain}'"
        )

    # 2. Author / book citation coherence
    allowed_keywords = DOMAIN_AUTHOR_KEYWORDS.get(expected_domain, [])
    source_lower = rule_model.source_book.lower()
    if not any(kw in source_lower for kw in allowed_keywords):
        report.add_error(
            f"{file_path.name} [{rule_model.rule_id}]: Source book '{rule_model.source_book}' "
            f"does not match expected authors for domain '{expected_domain}' (expected one of: {allowed_keywords})"
        )


def check_substantive_content(
    file_path: Path,
    rule_model: TradingRuleModel,
    report: ValidationReport
):
    """Verifies that mathematical formula and volume criteria are substantive."""
    # Formula check: must contain math operator, calculation word, or explicit projection
    formula_lower = rule_model.target_formula.lower()
    math_signals = ["+", "-", "*", "/", "=", "%", "target", "formula", "project", "distance", "height", "degree", "sq9", "multiplier", "ratio"]
    if not any(sig in formula_lower for sig in math_signals):
        report.add_error(
            f"{file_path.name} [{rule_model.rule_id}]: 'target_formula' lacks mathematical calculation terms: '{rule_model.target_formula}'"
        )

    # Volume check: must reference volume dynamics
    volume_lower = rule_model.volume_confirmation.lower()
    volume_signals = ["volume", "rvol", "turnover", "climax", "heavy", "light", "drying", "surge", "expansion", "absorption", "tape"]
    if not any(sig in volume_lower for sig in volume_signals):
        report.add_error(
            f"{file_path.name} [{rule_model.rule_id}]: 'volume_confirmation' lacks volume-specific criteria: '{rule_model.volume_confirmation}'"
        )


def validate_all_rulebooks(
    rules_dir: Optional[Path] = None,
    schema_path: Optional[Path] = None,
    verbose: bool = False
) -> ValidationReport:
    """
    Main programmatic validation routine.
    Validates all rulebooks and returns a ValidationReport.
    """
    report = ValidationReport()
    root_dir = Path(__file__).resolve().parent.parent
    
    if rules_dir is None:
        rules_dir = root_dir / "core" / "data" / "rules"
    else:
        rules_dir = Path(rules_dir).resolve()

    if schema_path is None:
        schema_path = rules_dir / "rulebook.schema.json"
    else:
        schema_path = Path(schema_path).resolve()

    if verbose:
        print(f"[*] Validating Rulebooks in: {rules_dir}")
        print(f"[*] Schema file: {schema_path}")

    # 1. Verify schema file exists
    if not schema_path.exists():
        report.add_error(f"Schema file not found at: {schema_path}")
        return report

    try:
        with open(schema_path, "r", encoding="utf-8") as f:
            schema_data = json.load(f)
        jsonschema.Draft7Validator.check_schema(schema_data)
        report.add_passed("Draft-07 Schema file is valid meta-schema")
    except Exception as e:
        report.add_error(f"Failed to parse or validate schema file {schema_path}: {e}")
        return report

    # 2. Check existence of all 4 rulebook files
    found_files = validate_file_existence(rules_dir, report)
    if not found_files:
        return report

    # 3. Validate each file individually
    for filename, expected_domain in EXPECTED_RULEBOOK_FILES.items():
        if filename not in found_files:
            continue

        file_path = found_files[filename]
        rules_data = load_and_verify_json(file_path, report)
        if rules_data is None:
            continue

        report.files_validated += 1
        num_rules = len(rules_data)
        if verbose:
            print(f"  -> Validating {filename} ({num_rules} rules)...")

        # Draft-07 schema validation
        validate_draft07_schema(file_path, rules_data, schema_data, report)

        # Rule-by-rule Pydantic & deep integrity checks
        for idx, rule_dict in enumerate(rules_data):
            report.rules_validated += 1
            rule_id = rule_dict.get("rule_id", f"INDEX_{idx}")

            # Global uniqueness check
            if rule_id in report.all_rule_ids:
                report.add_error(f"{filename} [Rule #{idx}]: Duplicate rule_id detected: '{rule_id}' (already defined in prior rule/file)")
            else:
                report.all_rule_ids.add(rule_id)

            # Pydantic validation
            model = validate_rule_entry_pydantic(file_path, idx, rule_dict, report)
            if model is not None:
                # Coherence checks
                check_domain_book_coherence(file_path, expected_domain, model, report)
                check_substantive_content(file_path, model, report)

    if report.is_valid:
        report.add_passed(f"Successfully validated {report.rules_validated} rules across {report.files_validated} files with 100% global uniqueness")

    return report


def main() -> int:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(description="Validate trading rulebooks against strict Draft-07 and Pydantic schemas.")
    parser.add_argument("--rules-dir", type=Path, default=None, help="Directory containing rulebook JSON files")
    parser.add_argument("--schema", type=Path, default=None, help="Path to rulebook.schema.json")
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose validation output")
    parser.add_argument("--json", action="store_true", help="Output results in JSON format")

    args = parser.parse_args()

    report = validate_all_rulebooks(rules_dir=args.rules_dir, schema_path=args.schema, verbose=args.verbose)

    if args.json:
        out = {
            "valid": report.is_valid,
            "files_validated": report.files_validated,
            "rules_validated": report.rules_validated,
            "errors": report.errors,
            "warnings": report.warnings,
            "passed_checks": report.passed_checks,
        }
        print(json.dumps(out, indent=2))
        return 0 if report.is_valid else 1

    # Text output
    print("=" * 70)
    print("TRADING RULEBOOKS PROGRAMMATIC VALIDATION REPORT")
    print("=" * 70)
    print(f"Files Validated: {report.files_validated} / {len(EXPECTED_RULEBOOK_FILES)}")
    print(f"Rules Validated: {report.rules_validated}")
    print(f"Total Unique Rule IDs: {len(report.all_rule_ids)}")
    print("-" * 70)

    for p in report.passed_checks:
        print(f"[PASS] {p}")

    if report.warnings:
        print("-" * 70)
        for w in report.warnings:
            print(f"[WARN] {w}")

    if report.errors:
        print("-" * 70)
        print(f"ERRORS ENCOUNTERED ({len(report.errors)}):")
        for err in report.errors:
            print(f"  [FAIL] {err}")
        print("=" * 70)
        print("RESULT: VALIDATION FAILED")
        print("=" * 70)
        return 1
    else:
        print("=" * 70)
        print("RESULT: ALL RULEBOOKS ARE 100% VALID")
        print("=" * 70)
        return 0


if __name__ == "__main__":
    sys.exit(main())
