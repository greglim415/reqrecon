"""Turn ADRs in a git repository, and the discussion on the pull requests that changed them,
into source files. Uses git and the GitHub CLI (gh). Text is copied exactly, never rewritten,
so tickets can quote it."""
from __future__ import annotations

import base64
import json
import re
import subprocess
from pathlib import Path
from urllib.parse import quote

SKIP = re.compile(r"readme|index|template", re.I)


def _run(args: list[str], cwd: Path) -> str:
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise SystemExit(f"{' '.join(args[:3])} failed: {r.stderr.strip()[:300]}")
    return r.stdout


def _gh(endpoint: str, repo: Path) -> list:
    """GET a GitHub API endpoint through gh. {owner}/{repo} are filled in from the clone's remote,
    so this works for github.com and GitHub Enterprise alike. Pages are flattened into one list."""
    out = _run(["gh", "api", "--paginate", endpoint], repo).strip()
    items, decoder, i = [], json.JSONDecoder(), 0
    while i < len(out):
        obj, i = decoder.raw_decode(out, i)
        while i < len(out) and out[i].isspace():
            i += 1
        items.extend(obj if isinstance(obj, list) else [obj])
    return items


def _has_meta(text: str, key: str) -> bool:
    head = "\n".join(text.splitlines()[:15])
    return bool(re.search(rf"^[\s\-*]*{key}\**\s*:", head, re.I | re.M))


def _who(user: dict, repo: Path, names: dict[str, str]) -> str:
    login = user["login"]
    if login not in names:  # look each person's real name up once
        names[login] = _gh(f"users/{login}", repo)[0].get("name") or login
    return names[login]


def _pr_state(pr: dict) -> str:
    into = pr["base"]["ref"]
    if pr.get("merged_at"):
        return f"merged into {into} on {pr['merged_at'][:10]}"
    if pr["state"] == "open":
        return f"open, not merged into {into}"
    return f"closed without merging into {into}"


def _discussion(pr: dict, repo: Path, names: dict[str, str]) -> tuple[str, list[str]]:
    n, base = pr["number"], "repos/{owner}/{repo}"
    entries = [(pr["created_at"], pr["user"], "PR description", pr.get("body") or "")]
    entries += [(c["created_at"], c["user"], "comment", c["body"]) for c in _gh(f"{base}/issues/{n}/comments", repo)]
    entries += [(c["created_at"], c["user"], f"on {c['path']} line {c.get('line') or c.get('original_line')}", c["body"])
                for c in _gh(f"{base}/pulls/{n}/comments", repo)]
    entries += [(r["submitted_at"], r["user"], f"review: {r['state'].lower().replace('_', ' ')}", r.get("body") or "")
                for r in _gh(f"{base}/pulls/{n}/reviews", repo)  # keep approvals and change requests even without text
                if r.get("submitted_at") and (r.get("body") or r["state"] in ("APPROVED", "CHANGES_REQUESTED"))]
    entries = sorted((e for e in entries if e[1] and not e[1]["login"].endswith("[bot]")), key=lambda e: e[0])
    lines = [f"PR #{n}: {pr['title']} ({_pr_state(pr)}, {pr['html_url']})", ""]
    for when, user, kind, body in entries:
        lines.append(f"[{when[:10]}] {_who(user, repo, names)} ({kind}):")
        lines += [f"    {line}" for line in (body.strip() or "(no text)").splitlines()]
        lines.append("")
    return entries[-1][0][:10] if entries else "", lines


def _pr_adr_files(pr: dict, repo: Path, adr_path: str) -> list[str]:
    """Paths of the ADRs a PR adds or changes."""
    folder = adr_path.strip("/") + "/"
    return [f["filename"] for f in _gh(f"repos/{{owner}}/{{repo}}/pulls/{pr['number']}/files", repo)
            if f["status"] != "removed" and f["filename"].startswith(folder)
            and f["filename"].endswith(".md") and not SKIP.search(Path(f["filename"]).name)]


def _write_pr_version(pr: dict, path: str, repo: Path, out: Path, names: dict[str, str]) -> None:
    """Save an ADR exactly as it is in the PR, labelled with the PR's state, so an open
    proposal is never mistaken for an accepted decision."""
    blob = _gh(f"repos/{{owner}}/{{repo}}/contents/{quote(path)}?ref={pr['head']['sha']}", repo)[0]
    text = base64.b64decode(blob["content"]).decode("utf-8", errors="replace")
    header = [f"Version in PR #{pr['number']}: {_pr_state(pr).upper()}"]
    if not _has_meta(text, "Date"):
        header.append(f"Date: {pr['updated_at'][:10]}")
    if not _has_meta(text, "(Author|Deciders)"):
        header.append(f"Author: {_who(pr['user'], repo, names)}")
    (out / f"PR-{pr['number']}-{Path(path).name}").write_text("\n".join(header + ["", text]), encoding="utf-8")


def import_adrs(repo: str | Path, out: str | Path, adr_path: str, only: list[str], prs: bool,
                pr_numbers: list[int]) -> None:
    """ADRs from the checked-out branch (all, or those matching --only), plus the PRs that
    changed them. With --pr: those exact PRs too, from any branch, open or closed, with the
    ADRs as they are in each PR."""
    repo, out = Path(repo), Path(out)
    adr_dir = repo / adr_path
    if not adr_dir.is_dir():
        raise SystemExit(f"No folder {adr_dir}. Set adr_path in config.json to the ADR folder inside the repo.")
    out.mkdir(parents=True, exist_ok=True)
    files = [] if pr_numbers and not only else [
        p for p in sorted(adr_dir.rglob("*.md")) if not SKIP.search(p.name)
        and (not only or any(o.lower() in p.name.lower() for o in only))]
    found: set[int] = set()
    for p in files:
        rel = p.relative_to(repo).as_posix()
        commits = [line.split("|", 2) for line in
                   _run(["git", "log", "--follow", "--format=%H|%an|%ad", "--date=short", "--", rel], repo).splitlines()]
        text = p.read_text(encoding="utf-8", errors="replace")
        header = []  # fill in who/when from git if the ADR doesn't say
        if commits and not _has_meta(text, "Date"):
            header.append(f"Date: {commits[0][2]}")  # last change
        if commits and not _has_meta(text, "(Author|Deciders)"):
            header.append(f"Author: {commits[-1][1]}")  # who wrote it first
        (out / p.name).write_text("\n".join(header + ([""] if header else []) + [text]), encoding="utf-8")
        if prs:
            for sha, _, _ in commits:
                found |= {pr["number"] for pr in _gh(f"repos/{{owner}}/{{repo}}/commits/{sha}/pulls", repo)}

    names: dict[str, str] = {}
    versions = 0
    for n in sorted(found | set(pr_numbers)):
        pr = _gh(f"repos/{{owner}}/{{repo}}/pulls/{n}", repo)[0]
        changed = _pr_adr_files(pr, repo, adr_path)
        if n in pr_numbers:
            for path in changed:
                _write_pr_version(pr, path, repo, out, names)
                versions += 1
        last, lines = _discussion(pr, repo, names)
        body = [f"Author: PR #{n} discussion", f"Date: {last}",
                f"Changed ADRs: {', '.join(Path(c).name for c in changed) or '(none in ' + adr_path + ')'}", ""]
        (out / f"PR-{n}-discussion.txt").write_text("\n".join(body + lines), encoding="utf-8")
    branch = _run(["git", "rev-parse", "--abbrev-ref", "HEAD"], repo).strip()
    print(f"Wrote {len(files)} ADRs from branch {branch}, {versions} ADR versions from PRs, "
          f"and {len(found | set(pr_numbers))} PR discussions to {out}")
