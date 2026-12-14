"""Build the release notes for a katabatic version (release pipeline, stage 3).

The notes come from CHANGELOG.md, which the release gate already requires to be
updated before a release. This script:

  1. finds the CHANGELOG section for the version (a release candidate such as
     1.2.0rc1 uses the 1.2.0 section; it falls back to [Unreleased]),
  2. fails for a final release whose section is missing or empty, so a version
     can't reach the approval gate without notes,
  3. adds install instructions and the verification results from stages 1 and 2,
  4. writes the result to a Markdown file (the GitHub Release body, later) and
     prints it.

Usage:
  python release_notes.py --version 1.2.0 [--changelog CHANGELOG.md]
      [--output RELEASE_NOTES.md] [--result "Label=success" ...]

Standard library only, so it runs on any runner without installing anything.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

REPO_URL = "https://github.com/datascience-works/Katabatic"

_HEADING = re.compile(r"^## \[(?P<name>[^\]]+)\](?P<rest>.*)$")
_BASE_VERSION = re.compile(r"^(\d+\.\d+\.\d+)")
_PRERELEASE = re.compile(r"(a|b|rc|\.dev)\d*$")


class ReleaseNotesError(Exception):
    """The notes can't be built for this version."""


def is_prerelease(version: str) -> bool:
    return bool(_PRERELEASE.search(version))


def base_version(version: str) -> str:
    match = _BASE_VERSION.match(version)
    if not match:
        raise ReleaseNotesError(f"'{version}' is not a version like 1.2.0 or 1.2.0rc1.")
    return match.group(1)


def changelog_sections(text: str) -> dict[str, tuple[str, str]]:
    """Map each '## [name] ...' heading to (rest of heading line, body)."""
    sections: dict[str, tuple[str, str]] = {}
    name = rest = None
    body: list[str] = []
    for line in text.splitlines():
        match = _HEADING.match(line)
        if match:
            if name is not None:
                sections[name] = (rest, "\n".join(body).strip())
            name, rest, body = match.group("name"), match.group("rest").strip(), []
        elif name is not None:
            body.append(line)
    if name is not None:
        sections[name] = (rest, "\n".join(body).strip())
    return sections


def find_section(text: str, version: str) -> tuple[str, str]:
    """Return (section name, body) for the version, or raise ReleaseNotesError."""
    sections = changelog_sections(text)
    base = base_version(version)
    candidates = [version, base] if version != base else [base]
    if is_prerelease(version):
        candidates.append("Unreleased")
    for name in candidates:
        if name in sections and sections[name][1]:
            return name, sections[name][1]
    if is_prerelease(version):
        return "", ""
    raise ReleaseNotesError(
        f"CHANGELOG.md has no entry for {version}. Add a '## [{version}] - YYYY-MM-DD' "
        "section (release gate, section 2) before releasing."
    )


def parse_results(pairs: list[str]) -> list[tuple[str, str]]:
    results = []
    for pair in pairs:
        label, sep, result = pair.rpartition("=")
        if not sep or not label:
            raise ReleaseNotesError(
                f"--result must look like 'Label=success', got '{pair}'."
            )
        results.append((label.strip(), result.strip() or "unknown"))
    return results


def build_notes(version: str, changelog: str, results: list[tuple[str, str]]) -> str:
    section, body = find_section(changelog, version)
    pre = is_prerelease(version)
    lines = [f"# katabatic {version}", ""]

    if pre:
        lines += [
            f"Release candidate for {base_version(version)}, published to TestPyPI only.",
            "",
        ]

    if body:
        if section != version:
            lines += [f"_Changes listed under [{section}] in CHANGELOG.md._", ""]
        lines += [body, ""]
    else:
        lines += ["_No CHANGELOG entry yet for this release candidate._", ""]

    lines += ["## Install", "", "```bash"]
    if pre:
        lines.append(
            "pip install --index-url https://test.pypi.org/simple/ "
            f'--extra-index-url https://pypi.org/simple/ "katabatic=={version}"'
        )
    else:
        lines.append(f'pip install "katabatic=={version}"')
    lines += [
        "```",
        "",
        "Python 3.11. Each model installs as its own extra, e.g. `katabatic[ctgan]`.",
        "",
    ]

    if results:
        lines += ["## Verified before release", "", "| Check | Result |", "|---|---|"]
        lines += [f"| {label} | {result} |" for label, result in results]
        lines.append("")

    lines.append(f"Full changelog: {REPO_URL}/blob/main/CHANGELOG.md")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", required=True)
    parser.add_argument("--changelog", default="CHANGELOG.md", type=Path)
    parser.add_argument("--output", default="RELEASE_NOTES.md", type=Path)
    parser.add_argument("--result", action="append", default=[], metavar="LABEL=RESULT")
    args = parser.parse_args(argv)

    try:
        changelog = args.changelog.read_text(encoding="utf-8")
        notes = build_notes(args.version, changelog, parse_results(args.result))
    except FileNotFoundError:
        print(f"::error::{args.changelog} not found.", file=sys.stderr)
        return 1
    except ReleaseNotesError as exc:
        print(f"::error::{exc}", file=sys.stderr)
        return 1

    args.output.write_text(notes, encoding="utf-8")
    print(notes)
    return 0


if __name__ == "__main__":
    sys.exit(main())
