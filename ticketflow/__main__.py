"""python -m ticketflow <command>

These are the helper commands the /ticketflow skill in Claude Code runs. Claude reads and
creates Jira tickets through your Jira MCP connection; these commands never contact Jira.
Every path comes from config.json.

  config                                   show your settings and check the paths exist
  gather  <KEY ...>                        start a fresh sources folder for this run
  sources <folder>                         show the source files that were loaded
  adrs    <folder> [--only ..] [--pr N ..] copy ADRs + their PR discussions into a sources folder
  names   <file> <research|team>           list code names in a file that don't exist in the code
  prompt  <folder>                         write .ticketflow/prompt.md from .ticketflow/epics.json
  drafts  <folder>                         check .ticketflow/reply.md and write drafts.md for review
  ticked                                   print the ticked tickets in drafts.md as JSON
  mark    <n> <KEY>                        record in drafts.md that ticket n was created as KEY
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

CONFIG = Path("config.json")
EPICS = Path(".ticketflow/epics.json")
PROMPT = Path(".ticketflow/prompt.md")
REPLY = Path(".ticketflow/reply.md")
DRAFTS = Path("drafts.md")

PATHS = {  # config key -> what it is
    "research_code": "the research team's codebase (for checks)",
    "team_code": "your team's codebase (scanned before drafting)",
    "adr_repo": "the ADR repository",
    "other_sources": "folder with one subfolder of emails/chat per item, e.g. <folder>/RES-42",
}


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def need(cfg: dict, key: str) -> str:
    """A setting that this command can't run without."""
    return cfg.get(key) or exit(f"{key} isn't set in {CONFIG}.")


# --- commands: each takes the parsed arguments and config.json ---

def cmd_config(a, cfg: dict) -> None:
    if not cfg:
        exit(f"No {CONFIG}. Copy config.example.json to {CONFIG} and fill it in.")
    for key in ("project", "epic_link_field", "labels", "extra_fields", "adr_path"):
        print(f"{key:16} {cfg.get(key, '(not set)')}")
    print(f"{'team_context':16} {'set' if cfg.get('team_context') else '(not set)'}")
    for key, what in PATHS.items():
        value = cfg.get(key) or ""
        if not value:
            status = "not set: skipped"
        elif not Path(value).is_dir():
            status = "MISSING: folder doesn't exist"
        elif key != "other_sources" and not (Path(value) / ".git").exists():
            status = "WARNING: not a git clone, so it can't be updated"
        else:
            status = "ok"
        print(f"{key:16} {value or '-':40} {status}  ({what})")
    adr = Path(cfg.get("adr_repo") or "") / (cfg.get("adr_path") or "docs/adr")
    if cfg.get("adr_repo") and Path(cfg["adr_repo"]).is_dir() and not adr.is_dir():
        print(f"WARNING: no ADR folder at {adr}. Set adr_path in {CONFIG}.")


def cmd_gather(a, cfg: dict) -> None:
    gather(a.keys, cfg.get("other_sources"))


def cmd_sources(a, cfg: dict) -> None:
    for src in load_sources(a.folder):
        print(f"{src.id:>4}  {src.date or 'undated':10}  {src.author[:20]:20}  {src.file}")


def cmd_adrs(a, cfg: dict) -> None:
    import_adrs(need(cfg, "adr_repo"), a.folder, cfg.get("adr_path") or "docs/adr", a.only, not a.no_prs, a.pr)


def cmd_names(a, cfg: dict) -> None:
    check_names(Path(a.file).read_text(encoding="utf-8"), need(cfg, f"{a.code}_code"))


def cmd_prompt(a, cfg: dict) -> None:
    data = read_json(EPICS)
    text = build_prompt(load_sources(a.folder), data.get("epics", []), data.get("existing", []),
                        cfg.get("team_context", ""))
    PROMPT.write_text(text, encoding="utf-8")
    print(f"Wrote {PROMPT} ({len(text):,} characters).")


def cmd_drafts(a, cfg: dict) -> None:
    sources = load_sources(a.folder)
    tickets, conflicts = parse_reply(REPLY.read_text(encoding="utf-8"), sources)
    if DRAFTS.exists():  # never silently lose your edits
        backup = DRAFTS.with_name(DRAFTS.stem + ".previous.md")
        DRAFTS.replace(backup)
        print(f"Moved the old {DRAFTS} to {backup}.")
    DRAFTS.write_text(render(tickets, conflicts, sources, cfg.get("labels", [])), encoding="utf-8")
    low = sum(t.get("confidence") == "low" for t in tickets)
    print(f"Wrote {DRAFTS}: {len(tickets)} drafts ({low} low confidence), {len(conflicts)} conflicts.")


def cmd_ticked(a, cfg: dict) -> None:
    print(json.dumps(ticked(DRAFTS, cfg), indent=2, ensure_ascii=False))


def cmd_mark(a, cfg: dict) -> None:
    mark_created(DRAFTS, a.n, a.key)


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ticketflow", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def command(name: str, run, *args: tuple[str, dict]) -> None:
        s = sub.add_parser(name)
        s.set_defaults(run=run)
        for flag, opts in args:
            s.add_argument(flag, **opts)

    folder = ("folder", {"help": "the sources folder that gather printed"})
    command("config", cmd_config)
    command("gather", cmd_gather, ("keys", {"nargs": "+"}))
    command("sources", cmd_sources, folder)
    command("adrs", cmd_adrs, folder,
            ("--only", {"nargs": "*", "default": [], "help": "only ADR files whose name contains one of these"}),
            ("--no-prs", {"action": "store_true", "help": "skip pull request discussions"}),
            ("--pr", {"nargs": "*", "type": int, "default": [],
                      "help": "these PR numbers too: any branch, open or closed, with the ADRs as in each PR"}))
    command("names", cmd_names, ("file", {}), ("code", {"choices": ["research", "team"]}))
    command("prompt", cmd_prompt, folder)
    command("drafts", cmd_drafts, folder)
    command("ticked", cmd_ticked)
    command("mark", cmd_mark, ("n", {"type": int}), ("key", {}))
    return p


def main() -> None:
    a = parser().parse_args()
    a.run(a, read_json(CONFIG))


if __name__ == "__main__":
    main()
