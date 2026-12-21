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
import sys
from pathlib import Path

from .adrs import import_adrs
from .codecheck import check_names
from .draft import build_prompt, parse_reply, render
from .sources import gather, load_sources
from .tickets import mark_created, ticked

# Where ticketflow keeps its files. Change a location here and every command follows.
CONFIG_FILE = Path("config.json")
EPICS_FILE = Path(".ticketflow/epics.json")    # written by Claude from Jira
PROMPT_FILE = Path(".ticketflow/prompt.md")    # written by `prompt`, read by Claude
REPLY_FILE = Path(".ticketflow/reply.md")      # Claude's answer to the prompt
DRAFTS_FILE = Path("drafts.md")                # the drafts you review and tick

# The folder settings in config.json, and what each one is for (shown by `config`).
FOLDER_SETTINGS = {
    "research_code": "the research team's codebase (for checks)",
    "team_code": "your team's codebase (scanned before drafting)",
    "adr_repo": "the ADR repository",
    "other_sources": "folder with one subfolder of emails/chat per item, e.g. <folder>/RES-42",
}


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def read_json(path: Path) -> dict:
    """Load a JSON file. A missing file counts as empty."""
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def required_setting(config: dict, key: str) -> str:
    """Get a setting the command can't run without, or stop with a clear message."""
    value = config.get(key)
    if not value:
        sys.exit(f"{key} isn't set in {CONFIG_FILE}.")
    return value


# ---------------------------------------------------------------------------
# The commands. Each one gets the parsed command line and config.json,
# and hands the real work to another module.
# ---------------------------------------------------------------------------

def cmd_config(args, config: dict) -> None:
    """Print every setting, and whether each folder exists and is a git clone."""
    if not config:
        sys.exit(f"No {CONFIG_FILE}. Copy config.example.json to {CONFIG_FILE} and fill it in.")

    for key in ("project", "epic_link_field", "labels", "extra_fields", "adr_path"):
        print(f"{key:16} {config.get(key, '(not set)')}")

    if config.get("team_context"):
        print(f"{'team_context':16} set")
    else:
        print(f"{'team_context':16} (not set)")

    for key, description in FOLDER_SETTINGS.items():
        folder = config.get(key) or ""
        if not folder:
            status = "not set: skipped"
        elif not Path(folder).is_dir():
            status = "MISSING: folder doesn't exist"
        elif key != "other_sources" and not (Path(folder) / ".git").exists():
            status = "WARNING: not a git clone, so it can't be updated"
        else:
            status = "ok"
        print(f"{key:16} {folder or '-':40} {status}  ({description})")

    # The ADR repo can exist while the ADR folder inside it is wrong.
    adr_repo = config.get("adr_repo")
    if adr_repo and Path(adr_repo).is_dir():
        adr_folder = Path(adr_repo) / (config.get("adr_path") or "docs/adr")
        if not adr_folder.is_dir():
            print(f"WARNING: no ADR folder at {adr_folder}. Set adr_path in {CONFIG_FILE}.")


def cmd_gather(args, config: dict) -> None:
    """Start a fresh sources folder and copy in the emails and chat for these keys."""
    gather(args.keys, config.get("other_sources"))


def cmd_sources(args, config: dict) -> None:
    """List the source files in a folder: id, date, author, file name."""
    for source in load_sources(args.folder):
        date = source.date or "undated"
        author = source.author[:20]
        print(f"{source.id:>4}  {date:10}  {author:20}  {source.file}")


def cmd_adrs(args, config: dict) -> None:
    """Copy the chosen ADRs and their pull request discussions into the sources folder."""
    adr_repo = required_setting(config, "adr_repo")
    adr_path = config.get("adr_path") or "docs/adr"
    include_prs = not args.no_prs
    import_adrs(adr_repo, args.folder, adr_path, args.only, include_prs, args.pr)


def cmd_names(args, config: dict) -> None:
    """List code names mentioned in a file that don't exist in the research or team code."""
    code_folder = required_setting(config, f"{args.code}_code")
    text = Path(args.file).read_text(encoding="utf-8")
    check_names(text, code_folder)


def cmd_prompt(args, config: dict) -> None:
    """Build the drafting prompt from the sources, the epics and the team context."""
    sources = load_sources(args.folder)
    jira = read_json(EPICS_FILE)
    epics = jira.get("epics", [])
    existing_tickets = jira.get("existing", [])
    team_context = config.get("team_context", "")

    prompt = build_prompt(sources, epics, existing_tickets, team_context)
    PROMPT_FILE.write_text(prompt, encoding="utf-8")
    print(f"Wrote {PROMPT_FILE} ({len(prompt):,} characters).")


def cmd_drafts(args, config: dict) -> None:
    """Check Claude's reply against the sources and write drafts.md for review."""
    sources = load_sources(args.folder)
    reply = REPLY_FILE.read_text(encoding="utf-8")
    tickets, conflicts = parse_reply(reply, sources)

    # Never silently lose your edits: keep the old drafts.md as drafts.previous.md.
    if DRAFTS_FILE.exists():
        backup = DRAFTS_FILE.with_name("drafts.previous.md")
        DRAFTS_FILE.replace(backup)
        print(f"Moved the old {DRAFTS_FILE} to {backup}.")

    drafts = render(tickets, conflicts, sources, config.get("labels", []))
    DRAFTS_FILE.write_text(drafts, encoding="utf-8")

    low_confidence = [t for t in tickets if t.get("confidence") == "low"]
    print(f"Wrote {DRAFTS_FILE}: {len(tickets)} drafts ({len(low_confidence)} low confidence), "
          f"{len(conflicts)} conflicts.")


def cmd_ticked(args, config: dict) -> None:
    """Print the ticked, not yet created tickets as JSON, for Claude to create in Jira."""
    tickets = ticked(DRAFTS_FILE, config)
    print(json.dumps(tickets, indent=2, ensure_ascii=False))


def cmd_mark(args, config: dict) -> None:
    """Record in drafts.md that ticket number n was created in Jira as KEY."""
    mark_created(DRAFTS_FILE, args.n, args.key)


# ---------------------------------------------------------------------------
# The command line: which commands exist and what each one takes
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ticketflow",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,  # keep the docstring's layout
    )
    commands = parser.add_subparsers(dest="command", required=True)

    # Each command gets its own sub-parser. set_defaults(run=...) says which
    # function handles it, so main() can call it without an if/elif chain.

    config = commands.add_parser("config")
    config.set_defaults(run=cmd_config)

    gather_ = commands.add_parser("gather")
    gather_.add_argument("keys", nargs="+", help="one or more Jira keys, e.g. RES-42")
    gather_.set_defaults(run=cmd_gather)

    sources = commands.add_parser("sources")
    sources.add_argument("folder", help="the sources folder that gather printed")
    sources.set_defaults(run=cmd_sources)

    adrs = commands.add_parser("adrs")
    adrs.add_argument("folder", help="the sources folder that gather printed")
    adrs.add_argument("--only", nargs="*", default=[],
                      help="only ADR files whose name contains one of these")
    adrs.add_argument("--no-prs", action="store_true",
                      help="skip pull request discussions")
    adrs.add_argument("--pr", nargs="*", type=int, default=[],
                      help="these PR numbers too: any branch, open or closed")
    adrs.set_defaults(run=cmd_adrs)

    names = commands.add_parser("names")
    names.add_argument("file", help="the file to check, e.g. drafts.md")
    names.add_argument("code", choices=["research", "team"],
                       help="which codebase from config.json to check against")
    names.set_defaults(run=cmd_names)

    prompt = commands.add_parser("prompt")
    prompt.add_argument("folder", help="the sources folder that gather printed")
    prompt.set_defaults(run=cmd_prompt)

    drafts = commands.add_parser("drafts")
    drafts.add_argument("folder", help="the sources folder that gather printed")
    drafts.set_defaults(run=cmd_drafts)

    ticked_ = commands.add_parser("ticked")
    ticked_.set_defaults(run=cmd_ticked)

    mark = commands.add_parser("mark")
    mark.add_argument("n", type=int, help="the ticket's number in drafts.md")
    mark.add_argument("key", help="the Jira key it was created as")
    mark.set_defaults(run=cmd_mark)

    return parser


def main() -> None:
    args = build_parser().parse_args()   # read what was typed, e.g. "mark 3 MYTEAM-12"
    config = read_json(CONFIG_FILE)
    args.run(args, config)               # call the function for that command


if __name__ == "__main__":
    main()
