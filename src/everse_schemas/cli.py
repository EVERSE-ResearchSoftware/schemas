"""everse-validate: check JSON files against the EVERSE metadata schemas."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from everse_schemas.validate import (
    SCHEMAS,
    SchemaError,
    available_versions,
    resolve_version,
    schema_path,
    validate_file,
)

DESCRIPTION = """\
Validate JSON files against the EVERSE metadata schemas.

The schema and its version come from each file's @context, e.g.
https://w3id.org/everse/rsqa/0.0.3 selects the assessment schema, version 0.0.3.
A context without a version (https://w3id.org/everse/rsqi#) selects the newest
released validator, or dev when no release has one yet.

Directories are searched for *.json files. Files found that way whose @context
names no EVERSE schema are skipped; files named on the command line are not.
"""

EXIT_OK, EXIT_INVALID, EXIT_USAGE = 0, 1, 2


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="everse-validate",
        description=DESCRIPTION,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("paths", nargs="*", type=Path, help="JSON files or directories")
    parser.add_argument(
        "-s", "--schema", choices=sorted(SCHEMAS),
        help="validate every file with this schema, whatever its @context says",
    )
    parser.add_argument(
        "--schema-version", metavar="VERSION",
        help="schema version to use, e.g. dev or 0.0.3 (default: from @context)",
    )
    parser.add_argument(
        "--format", choices=["text", "github"],
        default="github" if os.environ.get("GITHUB_ACTIONS") == "true" else "text",
        help="'github' adds error annotations to pull requests (default when run in GitHub Actions)",
    )
    parser.add_argument("-q", "--quiet", action="store_true", help="print only failures")
    parser.add_argument(
        "--list", action="store_true", help="list the schemas and versions available, then exit"
    )
    parser.add_argument(
        "--print-schema", action="store_true",
        help="print the path of the validator for --schema and --schema-version, then exit",
    )
    return parser


def _collect(paths):
    """(path, found_by_search) pairs, in a stable order, without duplicates."""
    seen, files = set(), []
    for path in paths:
        if path.is_dir():
            found = sorted(
                p for p in path.rglob("*.json")
                if not any(part.startswith(".") or part == "node_modules"
                           for part in p.relative_to(path).parts)
            )
            pairs = [(p, True) for p in found]
        else:
            pairs = [(path, False)]
        for p, searched in pairs:
            key = p.resolve()
            if key not in seen:
                seen.add(key)
                files.append((p, searched))
    return files


def _escape(text: str, property_value: bool = False) -> str:
    text = text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    if property_value:
        text = text.replace(":", "%3A").replace(",", "%2C")
    return text


def _report(result, fmt: str, quiet: bool) -> None:
    label = f"{result.schema} {result.version}" if result.version else (result.schema or "")
    if result.ok:
        if not quiet:
            print(f"OK    {result.path} [{label}]")
        return
    if fmt == "github":
        file_prop = _escape(str(result.path), property_value=True)
        if result.problem:
            print(f"::error file={file_prop},title=EVERSE validation::{_escape(result.problem)}")
        for location, message in result.errors:
            title = _escape(f"EVERSE {label}: {location}", property_value=True)
            print(f"::error file={file_prop},title={title}::{_escape(message)}")
    print(f"FAIL  {result.path}" + (f" [{label}]" if label else ""))
    if result.problem:
        print(f"      {result.problem}")
    for location, message in result.errors:
        print(f"      {location}: {message}")


def _list() -> int:
    for name, vocab in SCHEMAS.items():
        versions = available_versions(name)
        default = resolve_version(name) if versions else "-"
        print(f"{name:20} @context https://w3id.org/everse/{vocab}  "
              f"versions: {', '.join(versions) or 'none'} (default: {default})")
    return EXIT_OK


def main(argv=None) -> int:
    args = _parser().parse_args(argv)
    try:
        if args.list:
            return _list()
        if args.print_schema:
            if not args.schema:
                print("everse-validate: --print-schema needs --schema", file=sys.stderr)
                return EXIT_USAGE
            print(schema_path(args.schema, args.schema_version))
            return EXIT_OK
        if args.schema:
            resolve_version(args.schema, args.schema_version)
        elif args.schema_version:
            for name in SCHEMAS:
                if args.schema_version in available_versions(name):
                    break
            else:
                raise SchemaError(f"no schema has a validator for version {args.schema_version}")
    except SchemaError as exc:
        print(f"everse-validate: {exc}", file=sys.stderr)
        return EXIT_USAGE

    if not args.paths:
        print("everse-validate: give at least one file or directory (see --help)", file=sys.stderr)
        return EXIT_USAGE
    missing = [p for p in args.paths if not p.exists()]
    if missing:
        print(f"everse-validate: not found: {', '.join(map(str, missing))}", file=sys.stderr)
        return EXIT_USAGE

    files = _collect(args.paths)
    checked = failed = skipped = 0
    for path, searched in files:
        result = validate_file(
            path, schema=args.schema, version=args.schema_version,
            skip_unknown=searched and not args.schema,
        )
        if result.skipped:
            skipped += 1
            continue
        checked += 1
        failed += not result.ok
        _report(result, args.format, args.quiet)

    summary = f"{checked - failed}/{checked} files valid"
    if skipped:
        summary += f", {skipped} skipped (no EVERSE @context)"
    print(summary)
    if checked == 0:
        print("everse-validate: no EVERSE file found", file=sys.stderr)
        return EXIT_USAGE
    return EXIT_INVALID if failed else EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
