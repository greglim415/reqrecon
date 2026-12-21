"""Check the sources each ticket in drafts.md cites, and mark the problems in drafts.md.

Every ticket needs at least one citation in its `### Sources` section, written as:

    - email-legal.txt: "all Atlas data must be stored and processed in the EU region only"

The file must exist in the sources folder, and the quote must appear in it word for word
(differences in spacing, capitals and curly quotes don't count). A failing citation gets a note at
the end of its line, e.g. `(CHECK: quote not found in the file)`; each run clears the old notes
first. The problems are also saved to verify.json next to the sources folder, for lessons.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .sources import load_sources

TICKET = re.compile(r"^## \[[^\]]*\] .*$", re.MULTILINE)                 # e.g. "## [ ] Story: Log approvals"
SOURCES = re.compile(r"^### Sources[ \t]*\n(.*?)(?=^##|\Z)", re.MULTILINE | re.DOTALL)
CITATION = re.compile(r'-\s+(?P<file>[^:]+?):\s+["\u201c](?P<quote>.+)["\u201d]')  # straight or curly quotes
NOTE = re.compile(r" \(CHECK: [^)]*\)$", re.MULTILINE)
PLAIN = str.maketrans("\u2018\u2019\u201c\u201d\u2013\u2014", "''\"\"--")  # curly quotes, dashes


def normalize(text: str) -> str:
    return " ".join(text.translate(PLAIN).lower().split())


def check_citation(line: str, sources: dict[str, str]) -> dict | None:
    """What's wrong with one citation line, or None if it checks out."""
    citation = CITATION.fullmatch(line)
    if not citation:
        return {"file": "", "quote": "", "problem": 'can\'t read this line: write it as - <file>: "<quote>"'}
    file, quote = citation["file"], citation["quote"]
    if file not in sources:
        return {"file": file, "quote": quote, "problem": "no such file in the sources folder"}
    if normalize(quote) not in normalize(sources[file]):
        return {"file": file, "quote": quote, "problem": "quote not found in the file"}
    return None


def verify(drafts: Path, folder: Path) -> list[dict]:
    """Check every ticket's citations, mark the failing ones in drafts.md, and return the problems."""
    sources = {source.path: source.text for source in load_sources(folder)}
    text = NOTE.sub("", drafts.read_text(encoding="utf-8"))  # clear the notes from the last run
    problems, bad_lines = [], {}
    tickets = TICKET.split(text)[1:]  # the text of each ticket, below its "## [ ]" line
    for n, ticket in enumerate(tickets, start=1):
        section = SOURCES.search(ticket)
        citations = [line.strip() for line in (section[1] if section else "").splitlines() if line.strip()]
        if not citations:
            problems.append({"ticket": n, "file": "", "quote": "", "problem": "cites no sources"})
        for line in citations:
            problem = check_citation(line, sources)
            if problem:
                problems.append({"ticket": n, **problem})
                bad_lines[line] = problem["problem"]

    marked = [f"{line} (CHECK: {bad_lines[line.strip()]})" if line.strip() in bad_lines else line
              for line in text.splitlines()]
    drafts.write_text("\n".join(marked) + "\n", encoding="utf-8")
    (folder.parent / "verify.json").write_text(json.dumps(problems, indent=2, ensure_ascii=False), encoding="utf-8")
    return problems
