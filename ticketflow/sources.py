"""Source files: the Jira items, emails, chat, ADRs, PR discussions and code reports that
tickets are drafted from. One .md or .txt file per source, starting with a header:

    Kind: email
    Author: Priya Raman
    Date: 2026-01-12

    Hi all, ...

The header is the `Key: value` lines before the first blank line. Tickets cite a source by its
path inside the sources folder.

The kinds are the files in SOURCE_TYPES: adr.md means `Kind: adr`. Each one tells Claude how to
collect and weigh that kind of source, so adding a file there adds a kind.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

SOURCE_TYPES = Path(__file__).resolve().parent.parent / ".claude/skills/ticketflow/source-types"

HEADER_LINE = re.compile(r"([A-Za-z][\w-]*):[ \t]*(.*)")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


@dataclass
class Source:
    path: str                  # inside the sources folder, e.g. "email-legal.txt"
    header: dict[str, str]     # keys in lower case
    text: str                  # everything after the header
    problems: list[str] = field(default_factory=list)

    @property
    def kind(self) -> str:
        return self.header.get("kind", "")


def read_header(content: str) -> tuple[dict[str, str], str]:
    """Split a file into its header fields and the text after them.
    No header (the first block isn't all `Key: value` lines) gives ({}, content)."""
    head, _, text = content.partition("\n\n")
    matches = [HEADER_LINE.fullmatch(line.strip()) for line in head.splitlines()]
    if not matches or not all(matches):
        return {}, content
    return {m[1].lower(): m[2].strip() for m in matches}, text


def known_kinds() -> list[str]:
    return sorted(path.stem for path in SOURCE_TYPES.glob("*.md"))


def check(header: dict[str, str], kinds: list[str]) -> list[str]:
    if not header:
        return ["no header: start the file with Kind:, Author: and Date: lines, then a blank line"]
    problems = []
    if header.get("kind", "") not in kinds:
        problems.append(f"Kind should be one of {', '.join(kinds)}, not {header.get('kind', '')!r}")
    if not header.get("author"):
        problems.append("no Author")
    if not DATE.fullmatch(header.get("date", "")):
        problems.append(f"Date should be yyyy-mm-dd, not {header.get('date', '')!r}")
    return problems


def load_sources(folder: str | Path) -> list[Source]:
    """Every .md and .txt file in the folder and its subfolders, by path."""
    folder = Path(folder)
    kinds = known_kinds()
    sources = []
    for path in sorted(folder.rglob("*")):
        if not (path.is_file() and path.suffix.lower() in (".md", ".txt")):
            continue
        # utf-8-sig drops the byte-order mark Notepad adds.
        content = path.read_text(encoding="utf-8-sig", errors="replace").strip()
        header, text = read_header(content)
        sources.append(Source(path.relative_to(folder).as_posix(), header, text.strip(), check(header, kinds)))
    return sources
