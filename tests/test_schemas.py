"""Checks every validator (`<schema>/<version>/schema.json`) and the examples next to it.

Run with: python -m pytest tests/
"""

import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_DIRS = ["assessment", "quality_dimensions", "quality_indicators", "software"]
SITE_URL = "https://everse.software/schemas"

SCHEMAS = sorted(p for d in SCHEMA_DIRS for p in (ROOT / d).glob("*/schema.json"))
EXAMPLES = sorted(
    (schema, example)
    for schema in SCHEMAS
    for example in schema.parent.glob("example*.json")
)


def rel(path):
    return str(path.relative_to(ROOT))


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def validator(schema_path):
    return Draft202012Validator(
        load(schema_path), format_checker=Draft202012Validator.FORMAT_CHECKER
    )


def test_every_schema_has_a_dev_validator():
    missing = [d for d in SCHEMA_DIRS if not (ROOT / d / "dev" / "schema.json").exists()]
    assert not missing, f"no dev/schema.json for: {', '.join(missing)}"


def test_format_checks_are_installed():
    # Without the optional dependencies, jsonschema skips these formats silently.
    checkers = Draft202012Validator.FORMAT_CHECKER.checkers
    missing = {"uri", "date", "date-time", "email"} - set(checkers)
    assert not missing, (
        f"format checks unavailable: {sorted(missing)}; "
        "install jsonschema[format-nongpl]"
    )


@pytest.mark.parametrize("schema_path", SCHEMAS, ids=rel)
def test_schema_is_valid_json_schema(schema_path):
    Draft202012Validator.check_schema(load(schema_path))


@pytest.mark.parametrize("schema_path", SCHEMAS, ids=rel)
def test_schema_id_matches_its_location(schema_path):
    # Catches a release copied from dev without updating $id.
    expected = f"{SITE_URL}/{schema_path.parent.relative_to(ROOT).as_posix()}/schema.json"
    assert load(schema_path).get("$id") == expected


@pytest.mark.parametrize("schema_path", SCHEMAS, ids=rel)
def test_schema_has_examples(schema_path):
    assert list(schema_path.parent.glob("example*.json")), (
        f"no example*.json next to {rel(schema_path)}"
    )


@pytest.mark.parametrize("schema_path", SCHEMAS, ids=rel)
def test_schema_rejects_empty_document(schema_path):
    assert list(validator(schema_path).iter_errors({})), (
        f"{rel(schema_path)} accepts an empty object"
    )


@pytest.mark.parametrize(
    "schema_path,example_path", EXAMPLES, ids=[rel(e) for _, e in EXAMPLES]
)
def test_example_is_valid(schema_path, example_path):
    errors = sorted(
        validator(schema_path).iter_errors(load(example_path)),
        key=lambda e: list(e.absolute_path),
    )
    assert not errors, "\n".join(
        f"{'/'.join(map(str, e.absolute_path)) or '(root)'}: {e.message}" for e in errors
    )


@pytest.mark.parametrize(
    "schema_dir", ["quality_dimensions", "quality_indicators", "software"]
)
def test_keys_outside_the_spec_are_rejected(schema_dir):
    example = load(ROOT / schema_dir / "dev" / "example.json")
    errors = list(validator(ROOT / schema_dir / "dev" / "schema.json").iter_errors(
        {**example, "notInTheSpec": "x"}
    ))
    assert any(e.validator == "additionalProperties" for e in errors)


def test_dimension_accepts_created():
    example = load(ROOT / "quality_dimensions/dev/example.json")
    schema = ROOT / "quality_dimensions/dev/schema.json"
    assert not list(validator(schema).iter_errors({**example, "created": "2025-04-03"}))
    assert list(validator(schema).iter_errors({**example, "keywords": ["x"]}))
