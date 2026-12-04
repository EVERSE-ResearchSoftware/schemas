"""Tests for the everse-validate command and the functions behind it."""

import json

import pytest

from everse_schemas import detect, resolve_version, validate_file
from everse_schemas.cli import EXIT_INVALID, EXIT_OK, EXIT_USAGE, main
from test_schemas import EXAMPLES, ROOT

INDICATOR = json.loads((ROOT / "quality_indicators/dev/example.json").read_text())


def write(tmp_path, name, document):
    path = tmp_path / name
    path.write_text(json.dumps(document) if not isinstance(document, str) else document)
    return path


@pytest.mark.parametrize(
    "context,expected",
    [
        ("https://w3id.org/everse/rs#", ("software", None)),
        ("https://w3id.org/everse/rsqi#", ("quality_indicators", None)),
        ("https://w3id.org/everse/rsqa/", ("assessment", None)),
        ("https://w3id.org/everse/rsqd/0.0.3", ("quality_dimensions", "0.0.3")),
        ("https://w3id.org/everse/rsqa/dev/", ("assessment", "dev")),
        (["https://w3id.org/everse/rsqa/0.0.3", {"x": "y"}], ("assessment", "0.0.3")),
        ("https://schema.org/", (None, None)),
        (None, (None, None)),
    ],
)
def test_detect(context, expected):
    assert detect({"@context": context}) == expected


def test_unversioned_context_uses_newest_validator():
    # No release ships a schema.json yet, so dev is the newest.
    assert resolve_version("software") == "dev"


@pytest.mark.parametrize("schema_path,example_path", EXAMPLES[:1])
def test_valid_file_exits_ok(schema_path, example_path, capsys):
    assert main([str(example_path)]) == EXIT_OK
    assert "1/1 files valid" in capsys.readouterr().out


def test_all_examples_pass_through_the_cli():
    assert main(["--quiet"] + [str(e) for _, e in EXAMPLES]) == EXIT_OK


def test_invalid_file_reports_location(tmp_path, capsys):
    path = write(tmp_path, "bad.json", {**INDICATOR, "created": "23-05-2025"})
    assert main([str(path)]) == EXIT_INVALID
    out = capsys.readouterr().out
    assert "FAIL" in out and "created:" in out


def test_github_format_emits_annotations(tmp_path, capsys):
    path = write(tmp_path, "bad.json", {**INDICATOR, "created": "23-05-2025"})
    main(["--format", "github", str(path)])
    out = capsys.readouterr().out
    assert f"::error file={path},title=EVERSE quality_indicators dev%3A created::" in out


def test_versioned_context_without_validator_fails(tmp_path):
    path = write(tmp_path, "old.json", {**INDICATOR, "@context": "https://w3id.org/everse/rsqi/0.0.1"})
    result = validate_file(path)
    assert not result.ok and "no validator for quality_indicators version 0.0.1" in result.problem


def test_schema_version_option_overrides_context(tmp_path):
    path = write(tmp_path, "old.json", {**INDICATOR, "@context": "https://w3id.org/everse/rsqi/0.0.1"})
    assert main(["--schema-version", "dev", "--quiet", str(path)]) == EXIT_OK
    assert validate_file(path, version="dev").version == "dev"


def test_named_file_without_context_fails(tmp_path, capsys):
    path = write(tmp_path, "package.json", {"name": "x"})
    assert main([str(path)]) == EXIT_INVALID
    assert "names no EVERSE schema" in capsys.readouterr().out


def test_directory_skips_unrelated_json(tmp_path, capsys):
    write(tmp_path, "package.json", {"name": "x"})
    write(tmp_path, "broken.json", "{not json")
    (tmp_path / "sub").mkdir()
    write(tmp_path / "sub", "indicator.json", INDICATOR)
    (tmp_path / ".git").mkdir()
    write(tmp_path / ".git", "hidden.json", {"name": "x"})
    assert main([str(tmp_path)]) == EXIT_OK
    assert "1/1 files valid, 2 skipped" in capsys.readouterr().out


def test_schema_option_forces_schema(tmp_path):
    path = write(tmp_path, "x.json", {"name": "x"})
    result = validate_file(path, schema="software")
    assert result.schema == "software" and result.errors


def test_usage_errors(tmp_path):
    assert main([]) == EXIT_USAGE
    assert main([str(tmp_path / "missing.json")]) == EXIT_USAGE
    assert main(["--schema", "software", "--schema-version", "9.9.9", str(tmp_path)]) == EXIT_USAGE
    assert main([str(tmp_path)]) == EXIT_USAGE  # empty directory: nothing to check


def test_list(capsys):
    assert main(["--list"]) == EXIT_OK
    out = capsys.readouterr().out
    for name in ("software", "quality_indicators", "quality_dimensions", "assessment"):
        assert name in out
