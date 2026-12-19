"""The data shapes that flow through the pipeline.

Designing these is the most important decision in the project: every later step,
the report and the evals depend on them. Change them deliberately.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Message:
    """One thing someone said: an email, an ADR, a chat message."""
    id: str            # "M3", assigned in chronological order
    source_type: str   # email | adr | chat | doc
    source_file: str
    author: str
    timestamp: str     # ISO 8601 if known, else ""
    title: str         # email subject, ADR title, chat channel
    text: str


@dataclass
class Requirement:
    """One atomic need, always tied back to the message it came from."""
    id: str             # "R7"
    message_id: str
    statement: str      # the model's normalized one-line restatement
    kind: str           # requirement | constraint | decision | preference | assumption | open_question
    strength: str       # must | should | could | unknown
    stakeholder: str    # copied from the message, never from the model
    timestamp: str      # copied from the message, never from the model
    quote: str          # verbatim span from the message
    quote_verified: bool = False   # did we find the quote in the source text?
    vague_terms: list[str] = field(default_factory=list)
    topic: str = ""


@dataclass
class Finding:
    """A problem the product owner needs to resolve."""
    id: str                 # "F2"
    type: str               # conflict | superseded | ambiguity | gap
    topic: str
    summary: str
    requirement_ids: list[str]
    severity: str           # high | medium | low
    reasoning: str


@dataclass
class Question:
    """A question to send to a specific person."""
    id: str
    ask: str                # who to ask
    question: str
    why: str
    finding_ids: list[str]
    requirement_ids: list[str]
    priority: str           # high | medium | low
