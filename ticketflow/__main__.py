"""python -m ticketflow <command>

These are the helper commands the /ticketflow skill in Claude Code runs. Claude reads and
creates Jira tickets through your Jira MCP connection; these commands never contact Jira.
Paths left out on the command line come from config.json.

  config                                  show your settings and check the paths exist
  gather  <KEY ...> [--other-sources F]   start a fresh sources folder for this run
  sources <folder>                        show the source files that were loaded
  adrs    <folder> [--repo R] [--pr N ..] copy ADRs + their PR discussions into a sources folder
  names   <ticket file> <dir|research|team>  list code names in a ticket that don't exist in the code
  prompt  <folder> --epics-json FILE      write the drafting prompt (epics fetched by Claude via MCP)
  drafts  <folder> <reply file>           check the AI's reply and write drafts.md for review
  ticked  drafts.md                       print the ticked tickets as JSON
  mark    drafts.md <n> <KEY>             record that ticket n was created as KEY
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .adrs import import_adrs
from .codecheck import check_names
from .draft import build_prompt, parse_reply, render
from .sources import gather, load_sources
from .tickets import mark_created, ticked


def main() -> None:
    p = argparse.ArgumentParser(prog="ticketflow", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", default="config.json")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("config")
    s = sub.add_parser("gather")
    s.add_argument("keys", nargs="+")
    s.add_argument("--other-sources", help="your folder of emails and chat for this item "
                                          "(default: <other_sources>/<KEY> from config.json)")
    sub.add_parser("sources").add_argument("folder")
    s = sub.add_parser("adrs")
    s.add_argument("folder", help="sources folder to write into")
    s.add_argument("--repo", help="local clone of the ADR repository (default: adr_repo in config.json)")
    s.add_argument("--path", help="ADR folder inside the repo (default: adr_path in config.json, else docs/adr)")
    s.add_argument("--only", nargs="*", default=[], help="only ADR files whose name contains one of these")
    s.add_argument("--no-prs", action="store_true", help="skip pull request discussions")
    s.add_argument("--pr", nargs="*", type=int, default=[],
                   help="these PR numbers too: any branch, open or closed, with the ADRs as they are in each PR")
    s = sub.add_parser("names")
    s.add_argument("ticket")
    s.add_argument("code", help='a folder, or "research" / "team" for research_code / team_code in config.json')
    s = sub.add_parser("prompt")
    s.add_argument("folder")
    s.add_argument("--epics-json", help='{"epics": [{"key","summary","description"}], "existing": [{"key","summary"}]}')
    s.add_argument("--out", default="prompt.md")
    s = sub.add_parser("drafts")
    s.add_argument("folder")
    s.add_argument("reply")
    s.add_argument("--out", default="drafts.md")
    sub.add_parser("ticked").add_argument("drafts")
    s = sub.add_parser("mark")
    s.add_argument("drafts")
    s.add_argument("n", type=int)
    s.add_argument("key")
    a = p.parse_args()

    cfg = json.loads(Path(a.config).read_text(encoding="utf-8")) if Path(a.config).exists() else {}

    if a.cmd == "config":
        show_config(cfg, a.config)
    elif a.cmd == "gather":
        gather(a.keys, a.other_sources, cfg.get("other_sources"))
    elif a.cmd == "sources":
        for src in load_sources(a.folder):
            print(f"{src.id:>4}  {src.date or 'undated':10}  {src.author[:20]:20}  {src.file}")
    elif a.cmd == "adrs":
        repo = a.repo or cfg.get("adr_repo") or exit("No ADR repo: pass --repo or set adr_repo in config.json.")
        import_adrs(repo, a.folder, a.path or cfg.get("adr_path") or "docs/adr", a.only, not a.no_prs, a.pr)
    elif a.cmd == "names":
        code = cfg.get(f"{a.code}_code") if a.code in ("research", "team") else a.code
        if not code:
            raise SystemExit(f"{a.code}_code isn't set in config.json.")
        check_names(Path(a.ticket).read_text(encoding="utf-8"), code)
    elif a.cmd == "prompt":
        data = json.loads(Path(a.epics_json).read_text(encoding="utf-8")) if a.epics_json else {}
        text = build_prompt(load_sources(a.folder), data.get("epics", []), data.get("existing", []),
                            cfg.get("team_context", ""))
        Path(a.out).write_text(text, encoding="utf-8")
        print(f"Wrote {a.out} ({len(text):,} characters).")
    elif a.cmd == "drafts":
        sources = load_sources(a.folder)
        tickets, conflicts = parse_reply(Path(a.reply).read_text(encoding="utf-8"), sources)
        out = Path(a.out)
        if out.exists():  # never silently lose your edits
            backup = out.with_name(out.stem + ".previous.md")
            out.replace(backup)
            print(f"Moved the old {out.name} to {backup.name}.")
        out.write_text(render(tickets, conflicts, sources, cfg.get("labels", [])), encoding="utf-8")
        low = sum(t.get("confidence") == "low" for t in tickets)
        print(f"Wrote {a.out}: {len(tickets)} drafts ({low} low confidence), {len(conflicts)} conflicts.")
    elif a.cmd == "ticked":
        print(json.dumps(ticked(a.drafts, cfg), indent=2, ensure_ascii=False))
    else:
        mark_created(a.drafts, a.n, a.key)


PATHS = {  # config key -> what it is
    "research_code": "the research team's codebase (for checks)",
    "team_code": "your team's codebase (scanned before drafting)",
    "adr_repo": "the ADR repository",
    "other_sources": "folder with one subfolder of emails/chat per item, e.g. <folder>/RES-42",
}


def show_config(cfg: dict, path: str) -> None:
    if not cfg:
        raise SystemExit(f"No {path}. Copy config.example.json to {path} and fill it in.")
    for key in ("project", "epic_link_field", "labels", "extra_fields", "adr_path"):
        print(f"{key:16} {cfg.get(key, '(not set)')}")
    print(f"{'team_context':16} {'set' if cfg.get('team_context') else '(not set)'}")
    for key, what in PATHS.items():
        value = cfg.get(key) or ""
        if not value:
            status = "not set: pass it on the command line when needed"
        elif not Path(value).is_dir():
            status = "MISSING: folder doesn't exist"
        elif key != "other_sources" and not (Path(value) / ".git").exists():
            status = "WARNING: not a git clone, so it can't be updated"
        else:
            status = "ok"
        print(f"{key:16} {value or '-':40} {status}  ({what})")
    adr = Path(cfg.get("adr_repo") or "") / (cfg.get("adr_path") or "docs/adr")
    if cfg.get("adr_repo") and Path(cfg["adr_repo"]).is_dir() and not adr.is_dir():
        print(f"WARNING: no ADR folder at {adr}. Set adr_path in config.json.")


if __name__ == "__main__":
    main()
