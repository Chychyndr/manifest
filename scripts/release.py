"""Small, dependency-free release and pin utilities."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

VERSION = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
SHA = re.compile(r"[0-9a-f]{40}")
HEADING = re.compile(r"^## \[(.*?)\](?: - \d{4}-\d{2}-\d{2})?$", re.MULTILINE)


def version(value: str) -> tuple[int, int, int]:
    match = VERSION.fullmatch(value)
    if not match:
        raise ValueError("Expected a release tag vMAJOR.MINOR.PATCH")
    return tuple(map(int, match.groups()))


def validate_pin(pin: dict) -> None:
    if not isinstance(pin, dict) or set(pin) != {"version", "commit"}:
        raise ValueError("Invalid release pin")
    version(pin["version"])
    if not SHA.fullmatch(pin["commit"]):
        raise ValueError("Expected a full 40-character commit SHA")


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=root, text=True).strip()


def verified_pin(root: Path, tag: str, commit: str) -> dict:
    pin = {"version": tag, "commit": commit}
    validate_pin(pin)
    if git(root, "rev-parse", "HEAD") != commit or git(root, "rev-parse", f"refs/tags/{tag}^{{commit}}") != commit:
        raise ValueError("Release tag and checked-out commit must match the requested SHA")
    if git(root, "status", "--porcelain", "--untracked-files=all"):
        raise ValueError("Release checkout must be clean")
    return pin


def sections(text: str) -> list[tuple[str, str]]:
    headings = list(HEADING.finditer(text))
    if not headings or headings[0].group(1) != "Unreleased":
        raise ValueError("CHANGELOG.md must start with ## [Unreleased]")
    result = []
    previous = None
    for i, match in enumerate(headings):
        name = match.group(1)
        body = text[match.end():headings[i + 1].start() if i + 1 < len(headings) else len(text)].strip()
        if i:
            current = version(name)
            if previous is not None and current >= previous:
                raise ValueError("Changelog releases must be unique and newest first")
            if not body:
                raise ValueError(f"Missing notes for {name}")
            previous = current
        result.append((name, body))
    return result


def prepare(path: Path, tag: str, date: str) -> None:
    from datetime import date as calendar_date

    next_version = version(tag)
    calendar_date.fromisoformat(date)
    text = path.read_text(encoding="utf-8")
    parsed = sections(text)
    if len(parsed) > 1 and next_version <= version(parsed[1][0]):
        raise ValueError("Version must increase")
    if not parsed[0][1]:
        raise ValueError("Add meaningful Unreleased notes before preparing a release")
    text = text.replace("## [Unreleased]", f"## [Unreleased]\n\n## [{tag}] - {date}", 1)
    path.write_text(text, encoding="utf-8")


def notes(path: Path, tag: str) -> str:
    version(tag)
    parsed = sections(path.read_text(encoding="utf-8"))
    if len(parsed) < 2 or parsed[1][0] != tag or parsed[0][1]:
        raise ValueError("Prepare the requested newest version and clear Unreleased first")
    return parsed[1][1]


def available(state: Path, latest: str) -> bool:
    pin = json.loads(state.read_text(encoding="utf-8")).get("release")
    if pin is None:
        raise ValueError("Install a pinned release before enabling update notifications")
    validate_pin(pin)
    return version(latest) > version(pin["version"])


def main() -> int:
    from datetime import date

    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for action in ("prepare", "notes", "validate"):
        p = sub.add_parser(action)
        p.add_argument("--changelog", type=Path, default=Path("CHANGELOG.md"))
        if action != "validate":
            p.add_argument("tag")
        if action == "prepare":
            p.add_argument("--date", default=date.today().isoformat())
    p = sub.add_parser("available")
    p.add_argument("tag")
    p.add_argument("--state", type=Path, default=Path(".manifest/state.json"))
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            prepare(args.changelog, args.tag, args.date)
        elif args.action == "notes":
            print(notes(args.changelog, args.tag))
        elif args.action == "validate":
            sections(args.changelog.read_text(encoding="utf-8"))
        else:
            print("yes" if available(args.state, args.tag) else "no")
    except (ValueError, OSError, TypeError, KeyError, subprocess.CalledProcessError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
