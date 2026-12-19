"""Read drafts.md back (with your edits), list the ticked tickets, and record created keys.
Claude creates the tickets in Jira through your MCP connection; this file never talks to Jira."""
from __future__ import annotations

import re
from pathlib import Path

HEADER = re.compile(r"^## \[(?P<mark>[^\]]*)\] (?P<type>[\w -]+?): (?P<summary>.+)$", re.M)


def parse_drafts(text: str) -> list[dict]:
    """Split drafts.md back into tickets, including any edits you made."""
    heads = list(HEADER.finditer(text))
    tickets = []
    for i, m in enumerate(heads):
        body = text[m.end(): heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        fields = dict(re.findall(r"^(Epic|Labels): *(.*)$", body, re.M))
        sections = dict(re.findall(r"^### ([^\n]+)\n(.*?)(?=^### |\Z)", body, re.M | re.S))
        tickets.append({
            "mark": m["mark"].strip().lower(), "header": m.group(0),
            "type": m["type"].strip(), "summary": m["summary"].strip(),
            "epic": fields.get("Epic", "").strip(),
            "labels": [x.strip().replace(" ", "-") for x in fields.get("Labels", "").split(",") if x.strip()],
            "sections": {k.strip(): v.strip() for k, v in sections.items()},
        })
    return tickets


def ticked(drafts: str, cfg: dict) -> list[dict]:
    """The ticked, not yet created tickets as plain JSON, ready for Claude to create via MCP."""
    out = []
    for n, t in enumerate(parse_drafts(Path(drafts).read_text(encoding="utf-8")), 1):
        if t["mark"] != "x":
            continue
        s = t["sections"]
        description = s.get("Description", "")
        for name in ("Acceptance criteria", "Open questions", "Sources"):
            if s.get(name):
                description += f"\n\n**{name}**\n{s[name]}"
        out.append({"n": n, "project": cfg.get("project", ""), "type": t["type"], "summary": t["summary"],
                    "epic": t["epic"], "epic_link_field": cfg.get("epic_link_field", "parent"),
                    "labels": t["labels"], "description": description,
                    "extra_fields": cfg.get("extra_fields", {})})
    return out


def mark_created(drafts: str, n: int, key: str) -> None:
    """Change ticket n's '## [x]' to '## [created KEY]' and save straight away,
    so a retry (or a crash halfway) never creates the same ticket twice."""
    path = Path(drafts)
    text = path.read_text(encoding="utf-8")
    tickets = parse_drafts(text)
    if not 1 <= n <= len(tickets) or tickets[n - 1]["mark"] != "x":
        raise SystemExit(f"Ticket {n} isn't a ticked, uncreated ticket in {drafts}.")
    header = tickets[n - 1]["header"]
    new_header = re.sub(r"^## \[[^\]]*\]", f"## [created {key}]", header)
    path.write_text(text.replace(header, new_header, 1), encoding="utf-8")
    print(f"Marked ticket {n} as created: {key}")
