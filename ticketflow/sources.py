"""Load your ADRs, emails and messages: one .txt or .md file per source. No AI.

Put these lines near the top of each file so the AI knows who said it and when:

    Author: Ken Lim
    Date: 2026-02-10

Use yyyy-mm-dd dates: sources are sorted by date, so the AI can tell which decision is newest.
"""
from __future__ import annotations

import re
import shutil
from dataclasses import dataclass
from pathlib import Path

SOURCE_EXTENSIONS = (".txt", ".md")
HEADER_LINES = 15          # Author: and Date: must be within the first 15 lines
WORK_FOLDER = Path(".ticketflow")

# A Jira key: a letter, then letters/digits/underscores, a dash, and a number. E.g. RES-42.
JIRA_KEY = re.compile(r"[A-Za-z][A-Za-z0-9_]*-\d+")


@dataclass
class Source:
    """One source file, as the drafting prompt sees it."""
    id: str      # S1, S2... oldest first
    file: str    # path inside the sources folder; tickets cite sources by this name
    author: str
    date: str
    text: str


def is_source_file(path: Path) -> bool:
    return path.is_file() and path.suffix.lower() in SOURCE_EXTENSIONS


def find_header_value(text: str, *names: str) -> str:
    """Return the value of a header line such as 'Date: 2026-02-10' near the top of a file.

    Accepts the plain form and the Markdown forms that ADRs often use:
        Date: 2026-02-10
        - Date: 2026-02-10
        **Date:** 2026-02-10
        - **Deciders:** Ken Lim
    `names` are the labels to look for, e.g. ("Author", "From"). Upper or lower case both work.
    Returns "" if there's no such line.
    """
    first_lines = "\n".join(text.splitlines()[:HEADER_LINES])
    pattern = (
        r"^[\s\-*]*"                    # start of a line, then any spaces, list dashes or bold stars
        r"(?:" + "|".join(names) + r")"  # one of the labels, e.g. Author|From
        r"\**\s*:\**\s*"                # the colon, with optional bold stars around it
        r"(.+)$"                        # the value: the rest of the line (captured)
    )
    match = re.search(pattern, first_lines, re.IGNORECASE | re.MULTILINE)
    if not match:
        return ""
    return match.group(1).strip(" *")   # drop leftover spaces and bold stars


def load_sources(folder: str | Path) -> list[Source]:
    """Read every .txt and .md file in the folder (and its subfolders), oldest first.

    Each gets an id, S1, S2..., in date order. Files with no date go last.
    """
    folder = Path(folder)
    found = []
    for path in sorted(folder.rglob("*")):
        if not is_source_file(path):
            continue
        text = path.read_text(encoding="utf-8", errors="replace").strip()
        if not text:
            continue  # skip empty files
        found.append({
            "file": path.relative_to(folder).as_posix(),
            "text": text,
            "author": find_header_value(text, "Author", "From", "Deciders"),
            "date": find_header_value(text, "Date"),
        })

    # Sort by date. yyyy-mm-dd dates sort correctly as text.
    # The key is (no date?, date): False comes before True, so undated files go last.
    found.sort(key=lambda source: (source["date"] == "", source["date"]))

    sources = []
    for number, source in enumerate(found, start=1):
        sources.append(Source(id=f"S{number}", **source))
    return sources


def gather(keys: list[str], other_sources: str | None = None) -> Path:
    """Start a fresh working folder for this run and copy your emails and chat into it.

    The folder is .ticketflow/<KEYS>/sources, e.g. .ticketflow/RES-42/sources. For each key,
    files come from <other_sources>/<KEY> (other_sources is set in config.json); a key with no
    such folder simply has no emails or chat. Claude then adds the Jira items, ADRs and code
    check. Your own folders are only read, never changed.
    """
    for key in keys:
        if not JIRA_KEY.fullmatch(key):
            raise SystemExit(f"{key!r} doesn't look like a Jira key.")

    # Which folders to copy from. With several keys, each key's files go in a subfolder
    # named after it, so files with the same name don't overwrite each other.
    copy_from = []
    if other_sources:
        for key in keys:
            item_folder = Path(other_sources) / key
            if item_folder.is_dir():
                subfolder = key if len(keys) > 1 else ""
                copy_from.append((item_folder, subfolder))

    # Rebuilt from scratch every run, so nothing stale from an earlier run is left behind.
    sources_folder = WORK_FOLDER / "_".join(keys) / "sources"
    if sources_folder.exists():
        shutil.rmtree(sources_folder)
    sources_folder.mkdir(parents=True)

    copied = 0
    for item_folder, subfolder in copy_from:
        for path in item_folder.rglob("*"):
            if not is_source_file(path):
                continue
            target = sources_folder / subfolder / path.relative_to(item_folder)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            copied += 1

    if copy_from:
        origin = ", ".join(folder.as_posix() for folder, _ in copy_from)
    else:
        origin = "no other sources"
    print(f"Sources folder: {sources_folder.as_posix()} ({copied} file(s) copied from {origin})")
    return sources_folder
