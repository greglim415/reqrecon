"""The shape of drafts.json: the ticket drafts Claude writes and you review.

Loading drafts.json through these classes rejects anything malformed: a missing or misspelt field,
a wrong type, a ticket with no sources.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")  # an unknown field is an error, not silently ignored


class Citation(Strict):
    """Where a ticket's evidence is: a file and a range of lines in it. Claude writes root, file
    and lines; verify fills in text from the real file, or problem if it can't."""
    root: str = "sources"          # "sources" (the sources folder), "team_code" or "reference_code"
    file: str                      # the file's path inside root
    lines: str = Field(pattern=r"^\d+(-\d+)?$")  # e.g. "7" or "12-20", counting from 1
    text: list[str] = []           # filled in by verify: the cited lines, from the real file
    problem: str = ""              # filled in by verify: what's wrong, if anything


class Ticket(Strict):
    create: bool = False           # you set this to true for the tickets to create
    created: str = ""              # the Jira key, written once the ticket is created
    type: Literal["Story", "Task", "Spike"]
    summary: str = Field(min_length=1)
    epic: str = ""
    labels: list[str] = []
    confidence: Literal["high", "medium", "low"]
    description: str
    acceptance_criteria: list[str] = []
    open_questions: list[str] = []
    sources: list[Citation] = Field(min_length=1)


class Conflict(Strict):
    summary: str
    sources: list[Citation] = Field(min_length=1)


class Drafts(Strict):
    topic: str = ""                # what the drafts are about, e.g. "expense approvals"
    conflicts: list[Conflict] = []
    tickets: list[Ticket]
