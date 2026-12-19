"""Read epics from Jira, and create the tickets you ticked in drafts.md.
Uses REST API v2, which both Jira Cloud and Jira Data Center support."""
from __future__ import annotations

import base64
import csv
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


class Jira:
    def __init__(self, cfg: dict):
        self.url = cfg["jira_url"].rstrip("/")
        token = os.environ.get("JIRA_TOKEN") or exit("Set the JIRA_TOKEN environment variable first.")
        if cfg.get("auth") == "basic":  # Jira Cloud: email + API token
            pair = f"{os.environ['JIRA_EMAIL']}:{token}".encode()
            self.auth = "Basic " + base64.b64encode(pair).decode()
        else:  # Jira Data Center: personal access token
            self.auth = f"Bearer {token}"

    def call(self, method: str, path: str, body: dict | None = None) -> dict:
        req = urllib.request.Request(
            self.url + path, method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={"Authorization": self.auth, "Content-Type": "application/json", "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                raw = resp.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"Jira {method} {path}: HTTP {e.code} {e.read().decode(errors='replace')[:400]}")

    def issue(self, key: str) -> dict:
        f = self.call("GET", f"/rest/api/2/issue/{key}?fields=summary,description")["fields"]
        return {"key": key, "summary": f["summary"], "description": f.get("description") or ""}

    def children(self, epic: str) -> list[dict]:
        """Tickets already under an epic. Cloud and Data Center link epics differently,
        and use different search endpoints, so try each combination."""
        found: dict[str, str] = {}
        for jql in (f"parent = {epic}", f'"Epic Link" = {epic}'):
            for endpoint in ("/rest/api/2/search/jql", "/rest/api/2/search"):
                query = urllib.parse.urlencode({"jql": jql, "fields": "summary", "maxResults": 200})
                try:
                    issues = self.call("GET", f"{endpoint}?{query}").get("issues", [])
                except RuntimeError:
                    continue
                found.update({i["key"]: i["fields"]["summary"] for i in issues})
                break
        return [{"key": k, "summary": v} for k, v in found.items()]

    def create(self, payload: dict) -> str:
        return self.call("POST", "/rest/api/2/issue", payload)["key"]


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


def to_payload(t: dict, cfg: dict) -> dict:
    s = t["sections"]
    description = s.get("Description", "")
    for name in ("Acceptance criteria", "Open questions", "Sources"):
        if s.get(name):  # Jira wiki markup: h3. headings, * bullets
            description += f"\n\nh3. {name}\n" + re.sub(r"^- ", "* ", s[name], flags=re.M)
    fields = {"project": {"key": cfg["project"]}, "issuetype": {"name": t["type"]},
              "summary": t["summary"], "description": description, "labels": t["labels"],
              **cfg.get("extra_fields", {})}
    if t["epic"]:
        link = cfg.get("epic_link_field", "parent")  # Cloud: "parent". Data Center: the Epic Link customfield id
        fields[link] = {"key": t["epic"]} if link == "parent" else t["epic"]
    return {"fields": fields}


def push(drafts: str, cfg: dict, really: bool) -> None:
    path = Path(drafts)
    text = path.read_text(encoding="utf-8")
    todo = [t for t in parse_drafts(text) if t["mark"] == "x"]
    if not todo:
        print("Nothing ticked. Change [ ] to [x] on the tickets you want to create.")
        return
    if not really:
        for t in todo:
            print(json.dumps(to_payload(t, cfg), indent=2))
        print(f"\nDry run: {len(todo)} ticket(s) shown above. Add --yes to create them in Jira.")
        return
    jira = Jira(cfg)
    for t in todo:
        key = jira.create(to_payload(t, cfg))
        mark_created(path, t, key)
        print(f"Created {key}: {t['summary']}")


def mark_created(path: Path, t: dict, key: str) -> None:
    """Change '## [x]' to '## [created KEY]' and save straight away,
    so a re-run (or a crash halfway) never creates the same ticket twice."""
    text = path.read_text(encoding="utf-8")
    new_header = re.sub(r"^## \[[^\]]*\]", f"## [created {key}]", t["header"])
    path.write_text(text.replace(t["header"], new_header, 1), encoding="utf-8")


def ticked(drafts: str, cfg: dict) -> list[dict]:
    """The ticked tickets as plain JSON with a Markdown description, for creating them some
    other way than the REST API (e.g. Claude Code with a Jira MCP connection)."""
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
                    "epic": t["epic"], "labels": t["labels"], "description": description,
                    "extra_fields": cfg.get("extra_fields", {})})
    return out


def export_csv(drafts: str, cfg: dict, out: str) -> None:
    """For when you can't get an API token: Jira's built-in CSV importer takes this file."""
    todo = [t for t in parse_drafts(Path(drafts).read_text(encoding="utf-8")) if t["mark"] == "x"]
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Summary", "Issue Type", "Description", "Labels", "Epic"])
        for t in todo:
            p = to_payload(t, {**cfg, "project": cfg.get("project", "")})["fields"]
            w.writerow([p["summary"], t["type"], p["description"], " ".join(t["labels"]), t["epic"]])
    print(f"{len(todo)} ticket(s) -> {out}. In Jira: Issues > Import issues from CSV.")
