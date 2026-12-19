"""python -m ticketflow <command>   (run with -h for help)

  sources <folder>                      show what was loaded
  prompt  <folder> [--epic KEY ...]     write prompt.md to paste into your AI tool
  drafts  <folder> <reply file>         turn the AI's reply into drafts.md for review
  push    drafts.md [--yes]             create the ticked tickets in Jira (dry run without --yes)
  csv     drafts.md                     ticked tickets -> tickets.csv for Jira's CSV importer

  For Claude Code with a Jira MCP connection (see .claude/skills/ticketflow):
  prompt  <folder> --epics-json FILE    epics + existing tickets fetched via MCP, as JSON
  ticked  drafts.md                     print the ticked tickets as JSON
  mark    drafts.md <n> <KEY>           record that ticket n was created as KEY

  names   <ticket text file> <code dir>  check which code names in a ticket exist in the code
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .draft import build_prompt, parse_reply, render
from .codecheck import check_names
from .jira import Jira, export_csv, mark_created, parse_drafts, push, ticked
from .sources import load_sources


def main() -> None:
    p = argparse.ArgumentParser(prog="ticketflow", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", default="config.json")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("sources").add_argument("folder")
    s = sub.add_parser("prompt")
    s.add_argument("folder")
    s.add_argument("--epic", nargs="*", default=[], help="epic keys to read from Jira")
    s.add_argument("--epics-json", help='{"epics": [{"key","summary","description"}], "existing": [{"key","summary"}]}')
    s.add_argument("--out", default="prompt.md")
    s = sub.add_parser("drafts")
    s.add_argument("folder")
    s.add_argument("reply")
    s.add_argument("--out", default="drafts.md")
    s = sub.add_parser("push")
    s.add_argument("drafts")
    s.add_argument("--yes", action="store_true", help="really create the tickets")
    s = sub.add_parser("csv")
    s.add_argument("drafts")
    s.add_argument("--out", default="tickets.csv")
    sub.add_parser("ticked").add_argument("drafts")
    s = sub.add_parser("names")
    s.add_argument("ticket")
    s.add_argument("code")
    s = sub.add_parser("mark")
    s.add_argument("drafts")
    s.add_argument("n", type=int)
    s.add_argument("key")
    a = p.parse_args()

    cfg = json.loads(Path(a.config).read_text(encoding="utf-8")) if Path(a.config).exists() else {}

    if a.cmd == "sources":
        for src in load_sources(a.folder):
            print(f"{src.id:>4}  {src.date or 'undated':10}  {src.author[:20]:20}  {src.file}")
    elif a.cmd == "prompt":
        epics, existing = [], []
        if a.epics_json:
            data = json.loads(Path(a.epics_json).read_text(encoding="utf-8"))
            epics, existing = data.get("epics", []), data.get("existing", [])
        if a.epic:
            jira = Jira(cfg)
            for key in a.epic:
                epics.append(jira.issue(key))
                existing += jira.children(key)
        text = build_prompt(load_sources(a.folder), epics, existing, cfg.get("team_context", ""))
        Path(a.out).write_text(text, encoding="utf-8")
        print(f"Wrote {a.out} ({len(text):,} characters). Paste it into your AI tool, "
              f"save the reply as reply.md, then run: python -m ticketflow drafts {a.folder} reply.md")
    elif a.cmd == "drafts":
        sources = load_sources(a.folder)
        tickets, conflicts = parse_reply(Path(a.reply).read_text(encoding="utf-8"), sources)
        out = Path(a.out)
        if out.exists():  # never silently lose your edits
            backup = out.with_name(out.stem + ".previous.md")
            out.replace(backup)
            print(f"Moved the old {out.name} to {backup.name}.")
        Path(a.out).write_text(render(tickets, conflicts, sources, cfg.get("labels", [])), encoding="utf-8")
        low = sum(t.get("confidence") == "low" for t in tickets)
        print(f"Wrote {a.out}: {len(tickets)} drafts ({low} low confidence), {len(conflicts)} conflicts.")
    elif a.cmd == "push":
        push(a.drafts, cfg, a.yes)
    elif a.cmd == "names":
        check_names(Path(a.ticket).read_text(encoding="utf-8"), a.code)
    elif a.cmd == "ticked":
        print(json.dumps(ticked(a.drafts, cfg), indent=2, ensure_ascii=False))
    elif a.cmd == "mark":
        path = Path(a.drafts)
        tickets = parse_drafts(path.read_text(encoding="utf-8"))
        if not 1 <= a.n <= len(tickets) or tickets[a.n - 1]["mark"] != "x":
            raise SystemExit(f"Ticket {a.n} isn't a ticked, uncreated ticket in {a.drafts}.")
        mark_created(path, tickets[a.n - 1], a.key)
        print(f"Marked ticket {a.n} as created: {a.key}")
    else:
        export_csv(a.drafts, cfg, a.out)


if __name__ == "__main__":
    main()
