"""Extract one version's section from CHANGELOG.md.

Used by the release workflow both to produce the GitHub Release body and to
refuse a tag the changelog says nothing about.  A missing or empty section
exits non-zero: a version consumers cannot evaluate is not ready to be pinned.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

CHANGELOG = Path(__file__).resolve().parent.parent / "CHANGELOG.md"


def section(text: str, version: str) -> str:
    """Return the body under ``## [version]``, without its heading."""

    heading = re.compile(rf"^## \[{re.escape(version)}\][^\n]*$", re.MULTILINE)
    match = heading.search(text)
    if match is None:
        raise SystemExit(f"CHANGELOG.md has no '## [{version}]' section")

    rest = text[match.end() :]
    following = re.search(r"^## ", rest, re.MULTILINE)
    body = (rest[: following.start()] if following else rest).strip()

    if not body:
        raise SystemExit(f"CHANGELOG.md section for {version} is empty")
    return body


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", help="version to extract, without a leading 'v'")
    parser.add_argument("--out", type=Path, help="write here instead of stdout")
    args = parser.parse_args()

    body = section(CHANGELOG.read_text(encoding="utf-8"), args.version)
    if args.out:
        args.out.write_text(body + "\n", encoding="utf-8")
        print(f"wrote {len(body.splitlines())} lines of notes for {args.version} to {args.out}")
    else:
        sys.stdout.write(body + "\n")


if __name__ == "__main__":
    main()
