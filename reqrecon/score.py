"""Score a run against a gold file of planted issues.

Gold format (see evals/synthetic_atlas/gold.json):
  {"issues": [{"id": "G1", "type": "conflict", "description": "...",
               "sides": [["eu region"], ["singapore", "ap-southeast-1"]]}]}

A finding "catches" a gold issue when the requirements it cites mention every side
(any one keyword per side, checked in their quotes and statements). This matcher is
deliberately simple. Improving it is README exercise 5.

This measures RECALL (did we find what we planted?). Precision needs your judgement:
read each finding that matched nothing and decide if it's a real issue or noise.
"""
from __future__ import annotations

import json
from pathlib import Path

# A superseded number can also reasonably be reported as a conflict.
COMPATIBLE = {"conflict": {"conflict"}, "superseded": {"superseded", "conflict"},
              "ambiguity": {"ambiguity"}, "gap": {"gap"}}


def score(result_path: str | Path, gold_path: str | Path) -> dict:
    result = json.loads(Path(result_path).read_text(encoding="utf-8"))
    gold = json.loads(Path(gold_path).read_text(encoding="utf-8"))["issues"]
    reqs = {r["id"]: r for r in result["requirements"]}

    def text_of(f: dict) -> str:
        return " ".join(f'{reqs[i]["quote"]} {reqs[i]["statement"]}'.lower()
                        for i in f["requirement_ids"] if i in reqs)

    caught: dict[str, str] = {}
    for g in gold:
        for f in result["findings"]:
            ok_type = f["type"] in COMPATIBLE.get(g["type"], {g["type"]})
            text = text_of(f)
            if ok_type and all(any(k.lower() in text for k in side) for side in g["sides"]):
                caught[g["id"]] = f["id"]
                break

    print("Planted issues")
    for g in gold:
        mark = f"[x] caught by {caught[g['id']]}" if g["id"] in caught else "[ ] MISSED"
        print(f"  {g['id']:4} {g['type']:11} {mark:20} {g['description']}")

    by_type: dict[str, list[bool]] = {}
    for g in gold:
        by_type.setdefault(g["type"], []).append(g["id"] in caught)
    recall = len(caught) / len(gold) if gold else 0.0
    print(f"\nRecall: {len(caught)}/{len(gold)} = {recall:.0%}")
    for t, hits in by_type.items():
        print(f"  {t:11} {sum(hits)}/{len(hits)}")

    n = len(reqs)
    verified = sum(r["quote_verified"] for r in reqs.values())
    print(f"\nExtraction: {n} requirements, {verified}/{n} quotes verified in source")

    matched = set(caught.values())
    extra = [f for f in result["findings"] if f["id"] not in matched]
    if extra:
        print("\nFindings that match no planted issue. For each one: real issue, or noise?")
        for f in extra:
            print(f"  {f['id']:4} {f['type']:11} {f['summary']}")

    return {"recall": recall, "caught": caught, "unmatched_findings": [f["id"] for f in extra],
            "quotes_verified": verified, "requirements": n}
