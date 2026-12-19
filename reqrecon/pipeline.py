"""The whole system, top to bottom:

  files --ingest--> messages --extract--> requirements --topics--> grouped
        --reconcile--> findings --questions--> questions --> brief.md + result.json

Notice the pattern in every step: the model proposes, the code checks.
IDs the model cites must exist, quotes must appear in the source, and who/when
always come from the files, never from the model.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict
from pathlib import Path

from . import prompts
from .ingest import load_folder
from .llm import LLM, ask_json
from .report import render_brief
from .schema import Finding, Message, Question, Requirement

_PUNCT = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
                        "\u2013": "-", "\u2014": "-", "\u00a0": " "})


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.translate(_PUNCT)).strip().lower()


def _items(data, key: str) -> list:
    """Accept {"key": [...]} or a bare list: models aren't always consistent."""
    if isinstance(data, dict):
        data = data.get(key, [])
    return [d for d in data if isinstance(d, dict)] if isinstance(data, list) else []


def _batches(messages: list[Message], max_chars: int):
    batch, size = [], 0
    for m in messages:
        n = len(m.text) + 200
        if batch and size + n > max_chars:
            yield batch
            batch, size = [], 0
        batch.append(m)
        size += n
    if batch:
        yield batch


# --- Step 1 ----------------------------------------------------------------------------

def extract(messages: list[Message], llm: LLM, max_chars: int = 12000) -> list[Requirement]:
    by_id = {m.id: m for m in messages}
    reqs: list[Requirement] = []
    for batch in _batches(messages, max_chars):
        data = ask_json(llm, prompts.EXTRACT_SYSTEM, prompts.extract_user(batch))
        for item in _items(data, "items"):
            msg = by_id.get(str(item.get("message_id", "")))
            if msg is None:
                continue  # the model cited a message that doesn't exist
            quote = str(item.get("quote", "")).strip()
            reqs.append(Requirement(
                id=f"R{len(reqs) + 1}",
                message_id=msg.id,
                statement=str(item.get("statement", "")).strip(),
                kind=str(item.get("kind", "requirement")),
                strength=str(item.get("strength", "unknown")),
                stakeholder=msg.author,
                timestamp=msg.timestamp,
                quote=quote,
                quote_verified=bool(quote) and _norm(quote) in _norm(msg.text),
                vague_terms=[str(t) for t in (item.get("vague_terms") or [])],
            ))
    return reqs


# --- Step 2 ----------------------------------------------------------------------------

def assign_topics(reqs: list[Requirement], llm: LLM) -> None:
    if not reqs:
        return
    data = ask_json(llm, prompts.TOPICS_SYSTEM, prompts.topics_user(reqs))
    topics = data.get("topics", {}) if isinstance(data, dict) else {}
    by_id = {r.id: r for r in reqs}
    for topic, ids in topics.items():
        for rid in ids if isinstance(ids, list) else []:
            if rid in by_id and not by_id[rid].topic:
                by_id[rid].topic = str(topic)
    for r in reqs:
        r.topic = r.topic or "Other"


# --- Step 3 ----------------------------------------------------------------------------

def reconcile(reqs: list[Requirement], messages: list[Message], llm: LLM,
              max_global: int = 80) -> list[Finding]:
    """Small projects: one pass over everything, so conflicts *across* topics are caught
    (e.g. a legal rule vs a hosting ADR). Large projects: one pass per topic, which
    scales but misses cross-topic conflicts. Fixing that is README exercise 4."""
    msgs = {m.id: m for m in messages}
    by_id = {r.id: r for r in reqs}
    if len(reqs) <= max_global:
        groups = {"all topics": reqs}
    else:
        groups: dict[str, list[Requirement]] = {}
        for r in reqs:
            groups.setdefault(r.topic, []).append(r)

    findings: list[Finding] = []
    for topic, group in groups.items():
        data = ask_json(llm, prompts.RECONCILE_SYSTEM, prompts.reconcile_user(topic, group, msgs))
        for f in _items(data, "findings"):
            ids = [i for i in f.get("requirement_ids", []) if i in by_id]
            if not ids:
                continue  # ungrounded finding: drop it
            findings.append(Finding(
                id=f"F{len(findings) + 1}",
                type=str(f.get("type", "conflict")),
                topic=by_id[ids[0]].topic if topic == "all topics" else topic,
                summary=str(f.get("summary", "")),
                requirement_ids=ids,
                severity=str(f.get("severity", "medium")),
                reasoning=str(f.get("reasoning", "")),
            ))
    return findings


# --- Step 4 ----------------------------------------------------------------------------

def make_questions(findings: list[Finding], reqs: list[Requirement], messages: list[Message],
                   llm: LLM) -> list[Question]:
    if not findings:
        return []
    msgs = {m.id: m for m in messages}
    by_id = {r.id: r for r in reqs}
    stakeholders = sorted({m.author for m in messages if m.author != "unknown"})
    data = ask_json(llm, prompts.QUESTIONS_SYSTEM,
                    prompts.questions_user(findings, by_id, msgs, stakeholders))
    valid_f = {f.id for f in findings}
    questions: list[Question] = []
    for q in _items(data, "questions"):
        questions.append(Question(
            id=f"Q{len(questions) + 1}",
            ask=str(q.get("ask", "")).strip() or "unknown",
            question=str(q.get("question", "")).strip(),
            why=str(q.get("why", "")).strip(),
            finding_ids=[i for i in q.get("finding_ids", []) if i in valid_f],
            requirement_ids=[i for i in q.get("requirement_ids", []) if i in by_id],
            priority=str(q.get("priority", "medium")),
        ))
    return questions


# --- Run everything ----------------------------------------------------------------------

def run(folder: str | Path, llm: LLM, out_dir: str | Path, max_chars: int = 12000) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    messages = load_folder(folder)
    if not messages:
        raise SystemExit(f"No supported files found in {folder}")
    print(f"1/4 Loaded {len(messages)} messages. Extracting requirements...")

    reqs = extract(messages, llm, max_chars)
    verified = sum(r.quote_verified for r in reqs)
    print(f"2/4 {len(reqs)} requirements ({verified} with verified quotes). Grouping topics...")

    assign_topics(reqs, llm)
    print("3/4 Looking for conflicts, superseded decisions and ambiguity...")

    findings = reconcile(reqs, messages, llm)
    print(f"4/4 {len(findings)} findings. Writing questions...")

    questions = make_questions(findings, reqs, messages, llm)

    result = {
        "source_folder": str(folder),
        "messages": [asdict(m) for m in messages],
        "requirements": [asdict(r) for r in reqs],
        "findings": [asdict(f) for f in findings],
        "questions": [asdict(q) for q in questions],
    }
    (out / "result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    (out / "brief.md").write_text(render_brief(result), encoding="utf-8")
    return result
