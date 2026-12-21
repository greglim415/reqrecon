"""Check every citation in drafts.json and fill in the text it cites.

A citation names a file and a range of lines. verify reads those lines from the real file and
writes them into the citation's `text`, so the text you review is always the real thing, never a
copy Claude typed. A citation that can't be read gets a `problem` instead. Code is cited straight
from the codebases in config.json, so code is checked against the code itself.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterator

from .drafts import Citation, Drafts

MAX_LINES = 30  # longer citations are hard to review


def roots(folder: Path, config: dict) -> dict[str, Path]:
    """The places a citation can point into: the sources folder, and each codebase that's set."""
    found = {"sources": folder}
    for key in ("team_code", "reference_code"):
        if config.get(key):
            found[key] = Path(config[key])
    return found


def check(citation: Citation, places: dict[str, Path]) -> str:
    """Fill in the citation's text from the real file. Returns what's wrong, or ""."""
    citation.text = []
    if citation.root not in places:
        return f"root should be one of {', '.join(places)}, not {citation.root!r}"
    root = places[citation.root].resolve()
    path = (root / citation.file).resolve()
    if not path.is_relative_to(root):
        return f"the file is outside {citation.root}"
    if not path.is_file():
        return f"no such file in {citation.root}"
    lines = path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    first, _, last = citation.lines.partition("-")   # "12-20" -> 12, 20; "7" -> 7, 7
    first, last = int(first), int(last or first)
    if first > last:
        return f"lines {citation.lines} are the wrong way round: write {last}-{first}"
    if not 1 <= first <= last <= len(lines):
        return f"lines {citation.lines} aren't in the file, which has {len(lines)} lines"
    if last - first + 1 > MAX_LINES:
        return f"cite at most {MAX_LINES} lines at a time"
    citation.text = lines[first - 1:last]
    return ""


def citations(drafts: Drafts) -> Iterator[tuple[str, Citation]]:
    """Every citation, with a name for where it is, e.g. 'Ticket 2 "Log approvals"'."""
    for n, conflict in enumerate(drafts.conflicts, start=1):
        for citation in conflict.sources:
            yield f"Conflict {n}", citation
    for n, ticket in enumerate(drafts.tickets, start=1):
        for citation in ticket.sources:
            yield f'Ticket {n} "{ticket.summary}"', citation


def verify(drafts_file: Path, folder: Path, config: dict) -> list[str]:
    """Load drafts.json (raises pydantic.ValidationError if it's malformed), check and fill in
    every citation, save it, and return one line per problem."""
    drafts = Drafts.model_validate_json(drafts_file.read_text(encoding="utf-8-sig"))
    places = roots(folder, config)
    problems = []
    for where, citation in citations(drafts):
        citation.problem = check(citation, places)
        if citation.problem:
            problems.append(f"{where}: {citation.root}/{citation.file}: {citation.problem}")
    drafts_file.write_text(drafts.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return problems
