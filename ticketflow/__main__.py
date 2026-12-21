"""python -m ticketflow sources <sources folder>    list the sources and any problems in their headers
python -m ticketflow verify <sources folder>     check the citations in drafts.md and mark problems

The /ticketflow skill runs `sources` before drafting, and `verify` after drafting and before
creating tickets.
"""
from __future__ import annotations

import sys
from pathlib import Path

from .sources import load_sources
from .verify import verify

DRAFTS_FILE = Path("drafts.md")


def list_sources(folder: Path) -> None:
    sources = load_sources(folder)
    for s in sources:
        print(f"{s.path:40} {s.kind:15} {s.header.get('date', ''):10}  {s.header.get('author', '')}")
    problems = [f"{s.path}: {problem}" for s in sources for problem in s.problems]
    if problems:
        sys.exit("\n".join(["", "Problems:"] + problems))


def check_drafts(folder: Path) -> None:
    problems = verify(DRAFTS_FILE, folder)
    for p in problems:
        where = f"{p['file']}: " if p["file"] else ""
        print(f"Ticket {p['ticket']}: {where}{p['problem']}")
    if problems:
        sys.exit(f"{len(problems)} problem(s), marked (CHECK: ...) in {DRAFTS_FILE}.")
    print(f"Every citation in {DRAFTS_FILE} checks out.")


def main() -> None:
    commands = {"sources": list_sources, "verify": check_drafts}
    if len(sys.argv) != 3 or sys.argv[1] not in commands:
        sys.exit(__doc__)
    commands[sys.argv[1]](Path(sys.argv[2]))


if __name__ == "__main__":
    main()
