#!/usr/bin/env python3
"""Check the vendored `diagram-design` skill against upstream.

Reads the vendoring pin from ``VENDORED.json`` at the skill root (the parent
directory of this ``scripts/`` folder) and:

* (default) queries the GitHub API for the latest commit on the pinned ref and
  reports whether the local copy is up to date.  Network/API failures are
  non-fatal (a warning is printed and the process exits 0) so this never breaks
  CI or autonomous agents.
* (``--verify``) recomputes the local aggregate ``content_sha256`` over the
  vendored files and compares it to the value recorded in ``VENDORED.json``,
  exiting non-zero on a mismatch.

Only the Python standard library is used (``urllib``), so no third-party
dependencies are required.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request

SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENDORED_PATH = os.path.join(SKILL_ROOT, "VENDORED.json")
VENDORED_NAME = os.path.relpath(VENDORED_PATH, SKILL_ROOT)

GITHUB_API = "https://api.github.com/repos/cathrynlavery/diagram-design/commits/main"


def load_vendored():
    """Load and validate VENDORED.json; exit 2 on problems."""
    if not os.path.isfile(VENDORED_PATH):
        sys.stderr.write(
            "ERROR: VENDORED.json not found at %s\n" % VENDORED_PATH
        )
        raise SystemExit(2)
    try:
        with open(VENDORED_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError) as exc:
        sys.stderr.write("ERROR: could not read VENDORED.json: %s\n" % exc)
        raise SystemExit(2)
    for key in ("repo", "commit", "version"):
        if key not in data:
            sys.stderr.write("ERROR: VENDORED.json is missing '%s'\n" % key)
            raise SystemExit(2)
    return data


def aggregate_sha256():
    """Return the canonical aggregate sha256 hex over all vendored files.

    Sorts relative paths and hashes ``relpath + "\\n" + sha256(file) + "\\n"``
    concatenated for every file (excluding VENDORED.json itself).
    """
    rel_paths = []
    for dirpath, _dirnames, filenames in os.walk(SKILL_ROOT):
        for name in filenames:
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, SKILL_ROOT)
            if rel == VENDORED_NAME:
                continue
            rel_paths.append(rel)
    rel_paths.sort()

    digest = hashlib.sha256()
    for rel in rel_paths:
        with open(os.path.join(SKILL_ROOT, rel), "rb") as fh:
            file_hash = hashlib.sha256(fh.read()).hexdigest()
        digest.update((rel + "\n" + file_hash + "\n").encode("utf-8"))
    return digest.hexdigest(), len(rel_paths)


def verify(data):
    """Recompute the local aggregate hash and compare to VENDORED.json."""
    expected = data.get("content_sha256")
    if not expected:
        sys.stderr.write("ERROR: VENDORED.json has no 'content_sha256'\n")
        return 2
    actual, count = aggregate_sha256()
    if actual == expected:
        print(
            "diagram-design integrity OK (%d files, sha256 %s)."
            % (count, actual)
        )
        return 0
    print("INTEGRITY MISMATCH for diagram-design:")
    print("  expected: %s" % expected)
    print("  actual:   %s" % actual)
    print("  files:    %d" % count)
    return 1


def check_upstream(data):
    """Query GitHub for the latest commit and compare against the pin."""
    pinned = data["commit"]
    short_pinned = pinned[:7]
    version = data.get("version", "?")
    req = urllib.request.Request(
        GITHUB_API,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "check_upstream",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            payload = json.load(resp)
        latest = payload["sha"]
    except (urllib.error.URLError, OSError, ValueError, KeyError) as exc:
        sys.stderr.write(
            "WARNING: could not check upstream (%s). Skipping.\n" % exc
        )
        return 0

    if latest == pinned:
        print(
            "diagram-design is up to date (pinned %s, v%s)."
            % (short_pinned, version)
        )
        return 0

    short_latest = latest[:7]
    print(
        "UPDATE AVAILABLE: pinned %s -> latest %s"
        % (short_pinned, short_latest)
    )
    print(
        "Compare: https://github.com/cathrynlavery/diagram-design/compare/%s...%s"
        % (pinned, latest)
    )
    return 1


def main():
    parser = argparse.ArgumentParser(
        description="Check the vendored diagram-design skill against upstream."
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="recompute the local content_sha256 and compare to VENDORED.json",
    )
    args = parser.parse_args()

    data = load_vendored()
    if args.verify:
        raise SystemExit(verify(data))
    raise SystemExit(check_upstream(data))


if __name__ == "__main__":
    main()
