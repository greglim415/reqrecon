"""Turn ADRs in a git repository, and the discussion on the pull requests that changed them,
into source files. Uses git and the GitHub CLI (gh). Text is copied exactly, never rewritten,
so tickets can quote it."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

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


def _discussion(n: int, repo: Path, names: dict[str, str]) -> tuple[str, list[str]]:
    def who(user: dict) -> str:
        login = user["login"]
        if login not in names:
            names[login] = _gh(f"users/{login}", repo)[0].get("name") or login
        return names[login]

    base = "repos/{owner}/{repo}"
    pr = _gh(f"{base}/pulls/{n}", repo)[0]
    entries = [(pr["created_at"], pr["user"], "PR description", pr.get("body") or "")]
    entries += [(c["created_at"], c["user"], "comment", c["body"]) for c in _gh(f"{base}/issues/{n}/comments", repo)]
    entries += [(c["created_at"], c["user"], f"on {c['path']} line {c.get('line') or c.get('original_line')}", c["body"])
                for c in _gh(f"{base}/pulls/{n}/comments", repo)]
    entries += [(r["submitted_at"], r["user"], f"review: {r['state'].lower().replace('_', ' ')}", r.get("body") or "")
                for r in _gh(f"{base}/pulls/{n}/reviews", repo)  # keep approvals and change requests even without text
                if r.get("submitted_at") and (r.get("body") or r["state"] in ("APPROVED", "CHANGES_REQUESTED"))]
    entries = sorted((e for e in entries if e[1] and not e[1]["login"].endswith("[bot]")), key=lambda e: e[0])
    state = "merged" if pr.get("merged_at") else pr["state"]
    lines = [f"PR #{n}: {pr['title']} ({state}, {pr['html_url']})", ""]
    for when, user, kind, body in entries:
        lines.append(f"[{when[:10]}] {who(user)} ({kind}):")
        lines += [f"    {line}" for line in (body.strip() or "(no text)").splitlines()]
        lines.append("")
    return entries[-1][0][:10] if entries else "", lines


def import_adrs(repo: str | Path, out: str | Path, adr_path: str, only: list[str], prs: bool) -> None:
    repo, out = Path(repo), Path(out)
    adr_dir = repo / adr_path
    if not adr_dir.is_dir():
        raise SystemExit(f"No folder {adr_dir}. Pass --path with the ADR folder inside the repo.")
    out.mkdir(parents=True, exist_ok=True)
    files = [p for p in sorted(adr_dir.rglob("*.md")) if not SKIP.search(p.name)
             and (not only or any(o.lower() in p.name.lower() for o in only))]
    pr_to_adrs: dict[int, list[str]] = {}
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
                for pr in _gh(f"repos/{{owner}}/{{repo}}/commits/{sha}/pulls", repo):
                    pr_to_adrs.setdefault(pr["number"], []).append(p.name)
    names: dict[str, str] = {}
    for n, adrs in sorted(pr_to_adrs.items()):
        last, lines = _discussion(n, repo, names)
        body = [f"Author: PR #{n} discussion", f"Date: {last}", f"Changed ADRs: {', '.join(sorted(set(adrs)))}", ""]
        (out / f"PR-{n}-discussion.txt").write_text("\n".join(body + lines), encoding="utf-8")
    print(f"Wrote {len(files)} ADRs and {len(pr_to_adrs)} PR discussions to {out}")
