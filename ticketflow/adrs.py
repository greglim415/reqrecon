"""Turn ADRs in a git repository, and the discussion on the pull requests that changed them,
into source files. Uses git and the GitHub CLI (gh). Text is copied exactly, never rewritten,
so tickets can quote it.

What ends up in the sources folder:
  <adr>.md                  each ADR as it is on the branch the clone has checked out
  PR-<n>-<adr>.md           an ADR as it is inside pull request n (only for PRs you named
                            with --pr), labelled merged / open / closed, so a proposal is
                            never mistaken for a decision
  PR-<n>-discussion.txt     everything said on pull request n, oldest first
"""
from __future__ import annotations

import base64
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import quote

# ADR folders often hold files that aren't decisions. Skip any whose name contains these words.
NOT_AN_ADR = re.compile(r"readme|index|template", re.IGNORECASE)

# gh fills in {owner} and {repo} from the clone's git remote, so the same calls work for
# github.com and GitHub Enterprise. (Written as {{owner}} inside f-strings below.)
THIS_REPO = "repos/{owner}/{repo}"

HEADER_LINES = 15  # Author: and Date: must be within the first 15 lines, as in sources.py


# ---------------------------------------------------------------------------
# Running git and gh
# ---------------------------------------------------------------------------

def run(command: list[str], folder: Path) -> str:
    """Run a command in a folder and return what it printed. Stop if it fails."""
    result = subprocess.run(command, cwd=folder, capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        short_command = " ".join(command[:3])
        raise SystemExit(f"{short_command} failed: {result.stderr.strip()[:300]}")
    return result.stdout


def github_api(endpoint: str, repo: Path) -> list:
    """GET a GitHub API endpoint through gh, and return the results as one list.

    With --paginate, gh prints one JSON value per page, one after another
    (e.g. `[...] [...]`), which isn't valid JSON as a whole. So we decode the values
    one at a time and join them into a single list.
    """
    output = run(["gh", "api", "--paginate", endpoint], repo).strip()
    decoder = json.JSONDecoder()
    results = []
    position = 0
    while position < len(output):
        value, position = decoder.raw_decode(output, position)  # one page
        while position < len(output) and output[position].isspace():
            position += 1                                       # skip the gap before the next
        if isinstance(value, list):
            results.extend(value)
        else:
            results.append(value)                               # a single object, not a page
    return results


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def has_header(text: str, *names: str) -> bool:
    """True if the file starts with a header line for one of these names, e.g. 'Date:' or
    '- **Deciders:**'. Same line formats as find_header_value in sources.py."""
    first_lines = "\n".join(text.splitlines()[:HEADER_LINES])
    pattern = (
        r"^[\s\-*]*"                    # start of a line, then any spaces, list dashes or bold stars
        r"(?:" + "|".join(names) + r")"  # one of the names
        r"\**\s*:"                      # the colon, with optional bold stars before it
    )
    return re.search(pattern, first_lines, re.IGNORECASE | re.MULTILINE) is not None


def is_adr_file(name: str) -> bool:
    return name.endswith(".md") and not NOT_AN_ADR.search(name)


def real_name(user: dict, repo: Path, known_names: dict[str, str]) -> str:
    """A GitHub user's display name (falls back to their login).
    known_names is a cache, so each person is looked up only once per run."""
    login = user["login"]
    if login not in known_names:
        profile = github_api(f"users/{login}", repo)[0]
        known_names[login] = profile.get("name") or login
    return known_names[login]


def pr_state(pr: dict) -> str:
    """e.g. 'merged into main on 2026-02-10', 'open, not merged into main'."""
    target_branch = pr["base"]["ref"]
    if pr.get("merged_at"):
        return f"merged into {target_branch} on {pr['merged_at'][:10]}"
    if pr["state"] == "open":
        return f"open, not merged into {target_branch}"
    return f"closed without merging into {target_branch}"


# ---------------------------------------------------------------------------
# Pull request discussions and ADR versions
# ---------------------------------------------------------------------------

def pr_discussion(pr: dict, repo: Path, known_names: dict[str, str]) -> tuple[str, list[str]]:
    """Everything said on a pull request, oldest first.

    Returns (date of the last entry, the lines to write). On GitHub a PR's discussion lives
    in four places, so we collect all four: the PR description, general comments,
    comments on specific lines, and reviews.
    """
    number = pr["number"]
    entries = []  # each is (when, user, kind of entry, text)

    entries.append((pr["created_at"], pr["user"], "PR description", pr.get("body") or ""))

    for comment in github_api(f"{THIS_REPO}/issues/{number}/comments", repo):
        entries.append((comment["created_at"], comment["user"], "comment", comment["body"]))

    for comment in github_api(f"{THIS_REPO}/pulls/{number}/comments", repo):
        line = comment.get("line") or comment.get("original_line")
        entries.append((comment["created_at"], comment["user"], f"on {comment['path']} line {line}",
                        comment["body"]))

    for review in github_api(f"{THIS_REPO}/pulls/{number}/reviews", repo):
        if not review.get("submitted_at"):
            continue  # a pending review that was never submitted
        has_text = bool(review.get("body"))
        is_verdict = review["state"] in ("APPROVED", "CHANGES_REQUESTED")
        if has_text or is_verdict:  # keep approvals and change requests even without text
            kind = "review: " + review["state"].lower().replace("_", " ")
            entries.append((review["submitted_at"], review["user"], kind, review.get("body") or ""))

    # Drop deleted users and bots, then sort by time. GitHub's ISO timestamps sort correctly as text.
    entries = [e for e in entries if e[1] and not e[1]["login"].endswith("[bot]")]
    entries.sort(key=lambda entry: entry[0])

    lines = [f"PR #{number}: {pr['title']} ({pr_state(pr)}, {pr['html_url']})", ""]
    for when, user, kind, text in entries:
        lines.append(f"[{when[:10]}] {real_name(user, repo, known_names)} ({kind}):")
        for text_line in (text.strip() or "(no text)").splitlines():
            lines.append(f"    {text_line}")  # indented, so it's clear where each entry ends
        lines.append("")

    last_date = entries[-1][0][:10] if entries else ""
    return last_date, lines


def adrs_changed_in_pr(pr: dict, repo: Path, adr_path: str) -> list[str]:
    """Paths of the ADRs a PR adds or changes (deleted ones don't count)."""
    adr_folder = adr_path.strip("/") + "/"
    changed = []
    for changed_file in github_api(f"{THIS_REPO}/pulls/{pr['number']}/files", repo):
        path = changed_file["filename"]
        if (changed_file["status"] != "removed" and path.startswith(adr_folder)
                and is_adr_file(Path(path).name)):
            changed.append(path)
    return changed


def write_pr_version(pr: dict, path: str, repo: Path, out: Path, known_names: dict[str, str]) -> None:
    """Save an ADR exactly as it is in the PR, labelled with the PR's state, so an open
    proposal is never mistaken for an accepted decision."""
    # The file as of the PR's latest commit. The API returns it base64-encoded.
    file_info = github_api(f"{THIS_REPO}/contents/{quote(path)}?ref={pr['head']['sha']}", repo)[0]
    text = base64.b64decode(file_info["content"]).decode("utf-8", errors="replace")

    header = [f"Version in PR #{pr['number']}: {pr_state(pr).upper()}"]
    if not has_header(text, "Date"):
        header.append(f"Date: {pr['updated_at'][:10]}")
    if not has_header(text, "Author", "Deciders"):
        header.append(f"Author: {real_name(pr['user'], repo, known_names)}")

    target = out / f"PR-{pr['number']}-{Path(path).name}"
    target.write_text("\n".join(header + ["", text]), encoding="utf-8")


# ---------------------------------------------------------------------------
# The main entry point
# ---------------------------------------------------------------------------

def import_adrs(repo: str | Path, out: str | Path, adr_path: str, only: list[str], prs: bool,
                pr_numbers: list[int]) -> None:
    """Copy ADRs and their pull request discussions into the sources folder `out`.

    repo        local clone of the ADR repository
    adr_path    the ADR folder inside it, e.g. docs/adr
    only        only ADR files whose name contains one of these (empty = all)
    prs         also find and copy the discussions of the PRs that changed these ADRs
    pr_numbers  these PRs too, from any branch, open or closed, with the ADRs as in each PR
    """
    repo, out = Path(repo), Path(out)
    adr_folder = repo / adr_path
    if not adr_folder.is_dir():
        raise SystemExit(f"No folder {adr_folder}. Set adr_path in config.json to the ADR folder inside the repo.")
    out.mkdir(parents=True, exist_ok=True)

    # 1. Which ADRs from the checked-out branch to copy. If only PR numbers were given
    #    (no --only), the PRs are what's wanted, so copy no branch ADRs.
    adr_files = []
    if not (pr_numbers and not only):
        for path in sorted(adr_folder.rglob("*.md")):
            if not is_adr_file(path.name):
                continue
            if only and not any(part.lower() in path.name.lower() for part in only):
                continue
            adr_files.append(path)

    # 2. Copy each ADR, and find the PRs that changed it through its git history.
    prs_found: set[int] = set()
    for path in adr_files:
        relative_path = path.relative_to(repo).as_posix()
        # One line per commit, newest first: "<sha>|<author>|<yyyy-mm-dd>".
        # --follow keeps the history across renames.
        log = run(["git", "log", "--follow", "--format=%H|%an|%ad", "--date=short", "--", relative_path], repo)
        commits = [line.split("|", 2) for line in log.splitlines()]

        text = path.read_text(encoding="utf-8", errors="replace")
        header = []  # fill in who and when from git if the ADR doesn't say
        if commits and not has_header(text, "Date"):
            newest_date = commits[0][2]
            header.append(f"Date: {newest_date}")
        if commits and not has_header(text, "Author", "Deciders"):
            first_author = commits[-1][1]
            header.append(f"Author: {first_author}")
        if header:
            header.append("")  # blank line between the added header and the ADR
        (out / path.name).write_text("\n".join(header + [text]), encoding="utf-8")

        if prs:
            for sha, _author, _date in commits:
                for pr in github_api(f"{THIS_REPO}/commits/{sha}/pulls", repo):
                    prs_found.add(pr["number"])

    # 3. For each PR: its discussion, plus (for PRs named with --pr) the ADRs as they are in it.
    all_prs = sorted(prs_found | set(pr_numbers))
    known_names: dict[str, str] = {}
    pr_versions = 0
    for number in all_prs:
        pr = github_api(f"{THIS_REPO}/pulls/{number}", repo)[0]
        changed = adrs_changed_in_pr(pr, repo, adr_path)

        if number in pr_numbers:
            for path in changed:
                write_pr_version(pr, path, repo, out, known_names)
                pr_versions += 1

        last_date, discussion = pr_discussion(pr, repo, known_names)
        if changed:
            changed_names = ", ".join(Path(path).name for path in changed)
        else:
            changed_names = f"(none in {adr_path})"
        header = [f"Author: PR #{number} discussion", f"Date: {last_date}", f"Changed ADRs: {changed_names}", ""]
        (out / f"PR-{number}-discussion.txt").write_text("\n".join(header + discussion), encoding="utf-8")

    branch = run(["git", "rev-parse", "--abbrev-ref", "HEAD"], repo).strip()
    print(f"Wrote {len(adr_files)} ADRs from branch {branch}, {pr_versions} ADR versions from PRs, "
          f"and {len(all_prs)} PR discussions to {out}")
