"""Check every citation in drafts.json and fill in the text it cites.

A citation names a file and a range of lines. verify reads those lines from the real file and
writes them into the citation's `text`, so the text you review is always the real thing, never a
copy Claude typed. A citation whose file can't be found (an unknown root, a path outside its
root, a missing file) gets a `problem` instead. Line numbers aren't checked: lines past the end of
the file give an empty or cut-short `text`, so read the text. Code is cited straight from the
codebases in config.json, so code is checked against the code itself.
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterator

from .drafts import Citation, Drafts


def roots(folder: Path, config: dict) -> dict[str, Path]:
    """The places a citation can point into: the sources folder, and each codebase that's set."""
    found = {"sources": folder}
    for key in ("team_code", "reference_code"):
        if config.get(key):
            found[key] = Path(config[key])
    return found


def check(citation: Citation, places: dict[str, Path]) -> str:
    """
    Checks where the source is and whether it exists
    Fills in the citation with the exact text given the line numbers
    """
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
    citation.text = lines[first - 1:last]
    return ""


def citations(drafts: Drafts) -> Iterator[tuple[str, Citation]]:
    """
    Yield per citation the "where it came from e.g. Ticket 1, Conflict 1", and the citation as a tuple 
    """
    for n, conflict in enumerate(drafts.conflicts):
        for citation in conflict.sources:
            yield f"Conflict {n+1}", citation
    for n, ticket in enumerate(drafts.tickets):
        for citation in ticket.sources:
            yield f'Ticket {n+1} "{ticket.summary}"', citation


def verify(drafts_file: Path, folder: Path, config: dict) -> list[str]:
    """
    Given llm-generated jira drafts, validate the shape with pydantic
    Grab all citations from the drafts (citations are sources, and they come from conflicts or tickets)
    Run these citations through a check fn which checks where source is and whether it exists, and grabs the actual text from the source
    Returns list of problem lines
    """
    drafts = Drafts.model_validate_json(drafts_file.read_text(encoding="utf-8-sig"))
    places = roots(folder, config)
    problems = []
    for where, citation in citations(drafts):
        citation.problem = check(citation, places)
        if citation.problem:
            problems.append(f"{where}: {citation.root}/{citation.file}: {citation.problem}")
    drafts_file.write_text(drafts.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return problems
