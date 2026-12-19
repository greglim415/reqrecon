"""Command line:

  python -m reqrecon ingest <folder>                      show what was parsed (no AI)
  python -m reqrecon run <folder> --out runs/x [--provider manual|openai]
  python -m reqrecon score runs/x/result.json <gold.json>
"""
from __future__ import annotations

import argparse

from .ingest import load_folder
from .llm import make_llm
from .pipeline import run
from .score import score


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(prog="reqrecon",
                                description="Turn scattered requirements into conflicts and questions.")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("ingest", help="parse a folder and show what was loaded (no AI)")
    s.add_argument("folder")

    s = sub.add_parser("run", help="run the full pipeline")
    s.add_argument("folder")
    s.add_argument("--out", default="runs/latest")
    s.add_argument("--provider", choices=["manual", "openai"], default="manual")
    s.add_argument("--batch-chars", type=int, default=12000,
                   help="max characters of messages per extraction call")

    s = sub.add_parser("score", help="score a run against planted issues")
    s.add_argument("result")
    s.add_argument("gold")

    a = p.parse_args(argv)
    if a.cmd == "ingest":
        for m in load_folder(a.folder):
            preview = m.text.replace("\n", " ")[:80]
            print(f"{m.id:>4}  {m.timestamp[:16] or 'undated':16}  {m.source_type:5}  {m.author[:16]:16}  {preview}")
    elif a.cmd == "run":
        run(a.folder, make_llm(a.provider, a.out), a.out, a.batch_chars)
        print(f"Done. Open {a.out}/brief.md")
    else:
        score(a.result, a.gold)


if __name__ == "__main__":
    main()
