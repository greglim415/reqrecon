"""Find the code names a ticket mentions (functions, classes, files, config keys) and check
whether they exist in the codebase. LLM-written tickets often mention things that don't. No AI."""
from __future__ import annotations

import difflib
import re
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "env", "__pycache__", "dist", "build", "target", ".idea", ".vscode"}
CODE_EXT = {".py", ".ipynb", ".js", ".ts", ".tsx", ".jsx", ".java", ".kt", ".scala", ".go", ".rs", ".c", ".cpp",
            ".h", ".cs", ".rb", ".r", ".sql", ".sh", ".yaml", ".yml", ".json", ".toml", ".cfg", ".ini", ".xml",
            ".cds", ".abap", ".md", ".txt"}
FILE_EXT = r"(?:py|ipynb|js|ts|tsx|java|kt|scala|go|rs|cpp|cs|rb|r|sql|sh|ya?ml|json|toml|cfg|ini|xml|cds|abap)"
PATTERNS = [
    r"`([^`\n]{2,80})`",                      # anything in `backticks`
    rf"\b[\w./-]+\.{FILE_EXT}\b",             # file names: train.py, config/model.yaml
    r"\b\w+(?:\.\w+)*\(\)",                   # calls: predict(), model.fit()
    r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b",     # snake_case
    r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+\b",     # CONSTANT_CASE
    r"\b[a-z]+(?:[A-Z][a-z0-9]+)+\b",         # camelCase
    r"\b(?:[A-Z][a-z0-9]+){2,}\b",            # PascalCase
]


def find_names(text: str) -> list[str]:
    names: dict[str, None] = {}  # ordered set
    for pattern in PATTERNS:
        for m in re.finditer(pattern, text):
            name = re.sub(r"\(.*\)$", "", (m.group(1) if m.groups() else m.group(0)).strip())
            if "://" not in name and " " not in name:
                names[name] = None
    return list(names)


def _load_code(code_dir: Path) -> dict[str, str]:
    files = {}
    for p in code_dir.rglob("*"):
        if (p.is_file() and p.suffix.lower() in CODE_EXT and not SKIP_DIRS & set(p.parts)
                and p.stat().st_size < 1_000_000):
            files[p.relative_to(code_dir).as_posix()] = p.read_text(encoding="utf-8", errors="replace")
    return files


def _hits(target: str, files: dict[str, str], limit: int = 3) -> list[str]:
    hits = []
    for path, content in files.items():
        if path == target or path.endswith("/" + target):
            hits.append(path)
        elif target in content:
            line = next(i for i, text in enumerate(content.splitlines(), 1) if target in text)
            hits.append(f"{path}:{line}")
        if len(hits) == limit:
            break
    return hits


def check_names(text: str, code_dir: str | Path) -> None:
    code_dir = Path(code_dir)
    files = _load_code(code_dir)
    identifiers = {w for c in files.values() for w in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", c)}
    found, missing = [], []
    for name in find_names(text):
        target = re.sub(r"\(.*\)$", "", name)
        hits = _hits(target, files)
        if not hits and "." in target and not re.search(rf"\.{FILE_EXT}$", target):
            last = target.rsplit(".", 1)[1]  # model.fit -> look for fit
            hits = [f"{h} (as '{last}')" for h in _hits(last, files)]
        if hits:
            found.append((name, hits))
        else:
            near = [i for i in identifiers if abs(len(i) - len(target)) <= 3 and i[:1].lower() == target[:1].lower()]
            guess = difflib.get_close_matches(target, near, n=1, cutoff=0.75)
            missing.append((name, f"did you mean `{guess[0]}` ({_hits(guess[0], files, 1)[0]})?" if guess else ""))

    print(f"Checked {len(found) + len(missing)} names against {len(files)} files in {code_dir}\n")
    print("NOT FOUND in the code (invented, renamed, misspelled, or just a plain word):")
    for name, hint in missing:
        print(f"  {name:40} {hint}")
    print("\nFound:")
    for name, hits in found:
        print(f"  {name:40} {', '.join(hits)}")
