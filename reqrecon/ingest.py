"""Step 0: turn a folder of raw sources into a list of Message objects.

No AI here. Everything we can get deterministically (who, when, where) we take
from the files themselves, so the model can never hallucinate it.

Supported formats
-----------------
*.eml   Email files. Quoted replies ("> ..." and "On ... wrote:") are dropped so the
        same text isn't extracted twice. (See README exercise 2: this loses older
        messages if you only saved the last email of a thread.)
*.md    ADRs and other docs. Reads "Date:", "Status:" and "Deciders:/Author:" lines.
*.csv   Chat exports with columns: timestamp, author, text
*.txt   Any of:
          - chat lines:     [2026-03-03 10:15] Alice Tan: message
          - pasted emails:  starting with "From:", "Date:", "Subject:" headers
          - plain notes:    become one message
        Several items can go in one .txt, separated by a line of "====".
"""
from __future__ import annotations

import csv
import re
from datetime import datetime
from email import policy
from email.parser import BytesParser, Parser
from email.utils import parseaddr, parsedate_to_datetime
from pathlib import Path

from .schema import Message

CHAT_LINE = re.compile(r"^\[(?P<ts>[^\]]+)\]\s*(?P<author>[^:\]]{1,80}):\s?(?P<text>.*)$")
REPLY_HEADER = re.compile(r"^(On .{5,200} wrote:|-{2,}\s*Original Message\s*-{2,}|From:\s.+)$", re.I)
SEPARATOR = re.compile(r"^={4,}\s*$", re.M)
META_LINE = re.compile(
    r"^\s*[-*]?\s*\**(?P<key>Date|Deciders?|Authors?|Owner|Status)\**\s*:\s*\**\s*(?P<val>.+?)\s*$",
    re.I | re.M,
)


def normalize_ts(raw: str) -> str:
    """Best-effort ISO 8601 so timestamps sort correctly. Returns the raw text if unknown."""
    raw = (raw or "").strip()
    if not raw:
        return ""
    try:
        return parsedate_to_datetime(raw).isoformat()  # RFC 2822 email dates
    except (TypeError, ValueError, IndexError):
        pass
    for fmt in (None, "%d/%m/%Y %H:%M", "%d/%m/%Y", "%d %b %Y", "%d %B %Y", "%b %d, %Y"):
        try:
            dt = datetime.fromisoformat(raw) if fmt is None else datetime.strptime(raw, fmt)
            return dt.isoformat()
        except ValueError:
            continue
    return raw


def strip_quoted_reply(body: str) -> str:
    kept = []
    for line in body.splitlines():
        s = line.strip()
        if REPLY_HEADER.match(s):
            break  # everything below is the older thread
        if s.startswith(">"):
            continue
        kept.append(line)
    return "\n".join(kept).strip()


def _header(msg, name: str) -> str:
    try:
        return str(msg[name] or "")
    except Exception:  # malformed headers in pasted emails
        return ""


def _email_to_dict(msg) -> dict:
    body_part = msg.get_body(preferencelist=("plain", "html"))
    body = body_part.get_content() if body_part is not None else ""
    if body_part is not None and body_part.get_content_type() == "text/html":
        body = re.sub(r"<[^>]+>", " ", body)
    name, addr = parseaddr(_header(msg, "From"))
    return dict(
        source_type="email",
        author=name or addr or "unknown",
        timestamp=normalize_ts(_header(msg, "Date")),
        title=_header(msg, "Subject"),
        text=strip_quoted_reply(body),
    )


def _load_eml(path: Path) -> list[dict]:
    with path.open("rb") as f:
        return [_email_to_dict(BytesParser(policy=policy.default).parse(f))]


def _load_markdown(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8", errors="replace")
    meta: dict[str, str] = {}
    for m in META_LINE.finditer(text):
        key = m.group("key").lower()
        key = "author" if key.startswith(("decider", "author", "owner")) else key
        meta.setdefault(key, m.group("val").strip("* "))
    heading = re.search(r"^#\s+(.+)$", text, re.M)
    title = heading.group(1).strip() if heading else path.stem
    if "status" in meta:
        title += f" [status: {meta['status']}]"  # an ADR's status matters: superseded ADRs don't count
    is_adr = path.name.lower().startswith("adr") or bool(
        re.search(r"\bADR\b|architecture decision", text[:600], re.I)
    )
    return [dict(
        source_type="adr" if is_adr else "doc",
        author=meta.get("author", "unknown"),
        timestamp=normalize_ts(meta.get("date", "")),
        title=title,
        text=text.strip(),
    )]


def _parse_chat(text: str, channel: str) -> list[dict]:
    items: list[dict] = []
    for line in text.splitlines():
        m = CHAT_LINE.match(line.strip())
        if m:
            items.append(dict(
                source_type="chat",
                author=m.group("author").strip(),
                timestamp=normalize_ts(m.group("ts")),
                title=channel,
                text=m.group("text").strip(),
            ))
        elif items and line.strip():
            items[-1]["text"] += "\n" + line.strip()  # continuation of a multi-line message
    return items


def _load_text(path: Path) -> list[dict]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    items: list[dict] = []
    for chunk in SEPARATOR.split(raw):
        chunk = chunk.strip()
        if not chunk:
            continue
        if re.match(r"^(From|Subject|Date):", chunk, re.I):
            items.append(_email_to_dict(Parser(policy=policy.default).parsestr(chunk)))
        elif chat := _parse_chat(chunk, path.stem):
            items.extend(chat)
        else:
            items.append(dict(source_type="doc", author="unknown", timestamp="", title=path.stem, text=chunk))
    return items


def _load_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    items = []
    for row in rows:
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        if row.get("text"):
            items.append(dict(
                source_type="chat",
                author=row.get("author") or "unknown",
                timestamp=normalize_ts(row.get("timestamp", "")),
                title=path.stem,
                text=row["text"],
            ))
    return items


LOADERS = {".eml": _load_eml, ".md": _load_markdown, ".txt": _load_text, ".csv": _load_csv}


def load_folder(folder: str | Path) -> list[Message]:
    folder = Path(folder)
    raw: list[dict] = []
    for path in sorted(folder.rglob("*")):
        loader = LOADERS.get(path.suffix.lower())
        if loader is None or not path.is_file():
            continue
        for item in loader(path):
            if item["text"].strip():
                raw.append({**item, "source_file": path.relative_to(folder).as_posix()})
    # Chronological order matters: later statements can supersede earlier ones.
    # Undated items go last. (ISO strings sort correctly as text.)
    raw.sort(key=lambda m: (m["timestamp"] == "", m["timestamp"], m["source_file"]))
    return [Message(id=f"M{i}", **m) for i, m in enumerate(raw, 1)]
