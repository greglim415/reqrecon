"""python -m ticketflow verify <sources folder>

Checks the citations in drafts.md against the sources folder and marks each problem in drafts.md.
The /ticketflow skill runs it after drafting and before creating tickets.
"""
from __future__ import annotations

import sys
from pathlib import Path

from .verify import verify

DRAFTS_FILE = Path("drafts.md")


def main() -> None:
    if len(sys.argv) != 3 or sys.argv[1] != "verify":
        sys.exit(__doc__)
    problems = verify(DRAFTS_FILE, Path(sys.argv[2]))
    for p in problems:
        where = f"{p['file']}: " if p["file"] else ""
        print(f"Ticket {p['ticket']}: {where}{p['problem']}")
    if problems:
        sys.exit(f"{len(problems)} problem(s), marked (CHECK: ...) in {DRAFTS_FILE}.")
    print(f"Every citation in {DRAFTS_FILE} checks out.")


if __name__ == "__main__":
    main()
