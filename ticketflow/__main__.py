"""python -m ticketflow verify <sources folder>     check every citation in drafts.json and fill in its text

The /ticketflow skill runs `verify` after drafting and before creating tickets.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from pydantic import ValidationError

from .verify import verify

CONFIG_FILE = Path("config.json")
DRAFTS_FILE = Path("drafts.json")


def check_drafts(folder: Path) -> None:
    config = json.loads(CONFIG_FILE.read_text(encoding="utf-8-sig")) if CONFIG_FILE.exists() else {}
    try:
        problems = verify(DRAFTS_FILE, folder, config)
    except ValidationError as error:
        lines = [f"  {'.'.join(map(str, e['loc'])) or '(file)'}: {e['msg']}" for e in error.errors()]
        sys.exit("\n".join([f"{DRAFTS_FILE} isn't in the right shape (nothing was changed):"] + lines))
    for problem in problems:
        print(problem)
    if problems:
        sys.exit(f"{len(problems)} problem(s), also written into each citation's \"problem\" in {DRAFTS_FILE}.")
    print(f"Every citation in {DRAFTS_FILE} checks out; their text is filled in.")


def main() -> None:
    commands = {"verify": check_drafts}
    if len(sys.argv) != 3 or sys.argv[1] not in commands:
        sys.exit(__doc__)
    commands[sys.argv[1]](Path(sys.argv[2]))


if __name__ == "__main__":
    main()
