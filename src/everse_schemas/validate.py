"""Find the right EVERSE schema for a JSON document and validate it."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Optional

from jsonschema import Draft202012Validator
from jsonschema.exceptions import best_match

# Schema folder -> w3id vocabulary name used in @context
SCHEMAS = {
    "software": "rs",
    "quality_indicators": "rsqi",
    "quality_dimensions": "rsqd",
    "assessment": "rsqa",
}
_VOCABULARIES = {vocab: name for name, vocab in SCHEMAS.items()}

_CONTEXT = re.compile(
    r"^https?://w3id\.org/everse/(?P<vocab>rs|rsqi|rsqd|rsqa)"
    r"(?:#|/|/(?P<version>dev|[0-9]+\.[0-9]+\.[0-9]+)/?)?$"
)
_SEMVER = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")


class SchemaError(Exception):
    """No validator matches the requested schema or version."""


@dataclass
class FileResult:
    path: Path
    schema: Optional[str] = None
    version: Optional[str] = None
    errors: list = field(default_factory=list)  # (location, message) pairs
    problem: Optional[str] = None  # could not load or pick a schema
    skipped: bool = False

    @property
    def ok(self) -> bool:
        return not self.errors and self.problem is None


def data_dir() -> Path:
    """Folder holding <schema>/<version>/schema.json.

    Installed packages carry a copy under everse_schemas/data. When running
    from a checkout of the repository, the schema folders at its root are used.
    """
    packaged = Path(__file__).resolve().parent / "data"
    if packaged.is_dir():
        return packaged
    root = Path(__file__).resolve().parents[2]
    if (root / "software").is_dir():
        return root
    raise SchemaError("cannot find the schema folders; reinstall everse-schemas")


def _version_key(version: str):
    if version == "dev":
        return (1, ())
    return (0, tuple(int(p) for p in version.split(".")))


def available_versions(schema: str) -> list:
    """Versions of `schema` that ship a validator, oldest first, dev last."""
    if schema not in SCHEMAS:
        raise SchemaError(f"unknown schema '{schema}'; choose from {', '.join(SCHEMAS)}")
    folder = data_dir() / schema
    versions = [
        p.parent.name
        for p in folder.glob("*/schema.json")
        if p.parent.name == "dev" or _SEMVER.match(p.parent.name)
    ]
    return sorted(versions, key=_version_key)


def resolve_version(schema: str, requested: Optional[str] = None) -> str:
    """The version to validate with.

    A requested version must have a validator. Without one, the newest
    released version with a validator is used, or dev if none has one yet.
    """
    versions = available_versions(schema)
    if requested:
        if requested not in versions:
            raise SchemaError(
                f"no validator for {schema} version {requested}; "
                f"available: {', '.join(versions) or 'none'}"
            )
        return requested
    released = [v for v in versions if v != "dev"]
    if released:
        return released[-1]
    if "dev" in versions:
        return "dev"
    raise SchemaError(f"no validator for {schema}")


def schema_path(schema: str, version: Optional[str] = None) -> Path:
    return data_dir() / schema / resolve_version(schema, version) / "schema.json"


def detect(document) -> tuple:
    """(schema, version) named by the document's @context, or (None, None).

    The version is None when the context does not carry one, e.g.
    https://w3id.org/everse/rsqi#.
    """
    if not isinstance(document, dict):
        return None, None
    context = document.get("@context")
    candidates = context if isinstance(context, list) else [context]
    for candidate in candidates:
        if isinstance(candidate, str):
            match = _CONTEXT.match(candidate.strip())
            if match:
                return _VOCABULARIES[match["vocab"]], match["version"]
    return None, None


@lru_cache(maxsize=None)
def _validator(path: Path) -> Draft202012Validator:
    with open(path, encoding="utf-8") as f:
        schema = json.load(f)
    return Draft202012Validator(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)


def _leaves(error):
    if not error.context:
        yield error
    for sub in error.context:
        yield from _leaves(sub)


def _closest_cause(error):
    """The sub-error of a oneOf/anyOf failure most likely to explain it.

    A value that fails every branch also fails the "type" check of most of
    them, which says little; a format, pattern or enum failure says more.
    """
    leaves = list(_leaves(error))
    candidates = [e for e in leaves if e.validator != "type"] or leaves
    # Prefer the deepest: for ["cli"], the bad item beats the whole list.
    depth = max(len(e.absolute_path) for e in candidates)
    return best_match(e for e in candidates if len(e.absolute_path) == depth)


def _describe(error) -> tuple:
    location = "/".join(str(p) for p in error.absolute_path) or "(root)"
    message = error.message
    if error.context:
        # "is not valid under any of the given schemas" says little: add the closest cause.
        cause = _closest_cause(error)
        cause_location = "/".join(str(p) for p in cause.absolute_path)
        if cause_location and cause_location != location:
            message += f" ({cause_location}: {cause.message})"
        else:
            message += f" ({cause.message})"
    return location, message


def validate_document(document, schema: str, version: Optional[str] = None) -> list:
    """Errors in `document` as (location, message) pairs, empty when valid."""
    validator = _validator(schema_path(schema, version))
    errors = sorted(validator.iter_errors(document), key=lambda e: list(map(str, e.absolute_path)))
    return [_describe(e) for e in errors]


def validate_file(
    path,
    schema: Optional[str] = None,
    version: Optional[str] = None,
    skip_unknown: bool = False,
) -> FileResult:
    """Validate one JSON file.

    `schema` and `version` override what the file's @context says. With
    `skip_unknown`, a file whose @context names no EVERSE schema is skipped
    instead of reported.
    """
    result = FileResult(path=Path(path))
    try:
        with open(path, encoding="utf-8") as f:
            document = json.load(f)
    except (OSError, UnicodeDecodeError) as exc:
        result.problem = f"cannot read file: {exc}"
        return result
    except json.JSONDecodeError as exc:
        if skip_unknown:
            result.skipped = True
        else:
            result.problem = f"invalid JSON: {exc}"
        return result

    detected_schema, detected_version = detect(document)
    result.schema = schema or detected_schema
    if result.schema is None:
        if skip_unknown:
            result.skipped = True
        else:
            result.problem = (
                "@context names no EVERSE schema (https://w3id.org/everse/rs, rsqi, rsqd "
                "or rsqa); pass --schema to choose one"
            )
        return result

    # A context version only applies when it is the same schema.
    if version is None and detected_schema == result.schema:
        version = detected_version
    try:
        result.version = resolve_version(result.schema, version)
        result.errors = validate_document(document, result.schema, result.version)
    except SchemaError as exc:
        result.problem = str(exc)
        if version and version == detected_version:
            result.problem += " (the version comes from @context; pass --schema-version to override)"
    return result
