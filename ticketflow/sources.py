"""Load your ADRs, emails and messages: one .txt or .md file per source. No AI.

Put these lines near the top of each file so the AI knows who said it and when:

    Author: Ken Lim
    Date: 2026-02-10

Use yyyy-mm-dd dates: sources are sorted by date, so the AI can tell which decision is newest.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Source:
    id: str      # S1, S2... oldest first
    file: str    # also used as the source's name, so name files clearly
    author: str
    date: str
    text: str


def _meta(text: str, *keys: str) -> str:
    """Find a line like 'Date: 2026-02-10' (or '- **Deciders:** Ken') in the first 15 lines."""
    head = "\n".join(text.splitlines()[:15])
    m = re.search(rf"^[\s\-*]*(?:{'|'.join(keys)})\**\s*:\**\s*(.+)$", head, re.I | re.M)
    return m.group(1).strip(" *") if m else ""


def load_sources(folder: str | Path) -> list[Source]:
    folder = Path(folder)
    items = []
    for p in sorted(folder.rglob("*")):
        if p.is_file() and p.suffix.lower() in (".txt", ".md"):
            text = p.read_text(encoding="utf-8", errors="replace").strip()
            if text:
                items.append({"file": p.relative_to(folder).as_posix(), "text": text,
                              "author": _meta(text, "Author", "From", "Deciders"),
                              "date": _meta(text, "Date")})
    items.sort(key=lambda d: (d["date"] == "", d["date"]))  # oldest first, undated last
    return [Source(id=f"S{i}", **d) for i, d in enumerate(items, 1)]


def gather(keys: list[str], other: str | None, base: str | None = None) -> Path:
    """Create a fresh working folder for this run, .ticketflow/<KEYS>/sources, and copy your
    other sources (emails, chat) into it: from `other` if given, else from <base>/<KEY> for each
    key (base = other_sources in config.json). Claude then adds the Jira items, ADRs and code
    check. Your own folders are only read, never changed."""
    import shutil

    for key in keys:
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*-\d+", key):
            raise SystemExit(f"{key!r} doesn't look like a Jira key.")
    if other and not Path(other).is_dir():
        raise SystemExit(f"Other sources folder {other!r} doesn't exist.")
    if other:
        found = [(Path(other), "")]
    else:  # per-item subfolders of the configured base folder; missing ones are fine
        found = [(Path(base) / k, k if len(keys) > 1 else "") for k in keys if base and (Path(base) / k).is_dir()]
    folder = Path(".ticketflow") / "_".join(keys) / "sources"
    if folder.exists():
        shutil.rmtree(folder)  # rebuilt every run, so nothing stale is left behind
    folder.mkdir(parents=True)
    copied = 0
    for src, sub in found:
        for p in src.rglob("*"):
            if p.is_file() and p.suffix.lower() in (".txt", ".md"):
                target = folder / sub / p.relative_to(src)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(p, target)
                copied += 1
    origin = ", ".join(src.as_posix() for src, _ in found) or "no other sources"
    print(f"Sources folder: {folder.as_posix()} ({copied} file(s) copied from {origin})")
    return folder
