"""Fails if a change touches a released version folder.

A released folder is `<schema>/<X.Y.Z>/` that already exists in the base commit.
Adding a new version folder is allowed; changing, adding to or deleting from an
existing one is not.

Usage: python tests/check_released_folders.py <base-commit> [<head-commit>]
"""

import re
import subprocess
import sys

VERSION_DIR = re.compile(r"^([^/]+/[0-9]+\.[0-9]+\.[0-9]+)/")


def git(*args):
    return subprocess.run(
        ["git", *args], check=True, capture_output=True, text=True
    ).stdout


def released_dirs(commit):
    dirs = set()
    for path in git("ls-tree", "-r", "--name-only", commit).splitlines():
        match = VERSION_DIR.match(path)
        if match:
            dirs.add(match.group(1))
    return dirs


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    base = sys.argv[1]
    head = sys.argv[2] if len(sys.argv) == 3 else "HEAD"

    frozen = released_dirs(base)
    changed = git("diff", "--name-only", "--no-renames", f"{base}...{head}").splitlines()

    touched = []
    for path in changed:
        match = VERSION_DIR.match(path)
        if match and match.group(1) in frozen:
            touched.append(path)

    if touched:
        print("These files are in released version folders, which must not change:")
        for path in touched:
            print(f"  {path}")
        print("Make the change in the dev folder and release a new version instead.")
        sys.exit(1)
    print(f"No released version folder changed ({len(frozen)} checked).")


if __name__ == "__main__":
    main()
