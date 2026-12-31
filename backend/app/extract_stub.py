"""A deterministic stand-in for the extraction model.

There is no model call yet. This module does three things, all in plain Python,
so the pipeline (candidate claims -> quote gate -> brief) is real and testable
before any provider is wired in:

1. `candidates(text)` proposes claims, each carrying the span it says it came
   from. Sentences are quoted verbatim from the pasted text, and one candidate
   is deliberately paraphrased so the gate has something to reject.
2. `vague_points(text)` picks sentences with no measurable criterion.
3. `missing_decisions(text)` walks a fixed checklist of decisions a project
   brief needs, and reports the ones the text never addresses.

Replace `candidates` with a model call later; the gate does not change.
"""

from __future__ import annotations

import re

from .verify import Candidate

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n+")

VAGUE_MARKERS = (
    "modern",
    "nice",
    "clean looking",
    "good looking",
    "attractive",
    "some",
    "a few",
    "asap",
    "soon",
    "fast",
    "quick",
    "etc",
    "similar to",
    "better",
    "professional",
    "user friendly",
    "user-friendly",
)

# (label, keywords that would settle it, the question to send the client)
DECISION_CHECKLIST = [
    (
        "pages and screens",
        ("page", "pages", "screen", "screens", "homepage", "home page", "dashboard"),
        "Which pages or screens do you want, and what goes on each one?",
    ),
    (
        "features",
        ("feature", "features", "login", "sign up", "signup", "payment", "search", "form", "chat"),
        "Which features are in scope for the first version, and which can wait?",
    ),
    (
        "content ownership",
        ("content", "copy", "text", "photos", "images", "logo", "wording"),
        "Who writes and supplies the content and images?",
    ),
    (
        "dates",
        ("by ", "before ", "deadline", "launch", "week", "month", "january", "february", "march", "april",
         "may", "june", "july", "august", "september", "october", "november", "december", "date"),
        "What is the deadline, and is there a launch date fixed?",
    ),
    (
        "definition of done",
        ("approved", "sign off", "sign-off", "acceptance", "final", "handover", "done means"),
        "What has to be true for you to call this finished?",
    ),
    (
        "budget",
        ("budget", "rupees", "inr", "rs", "usd", "$", "pay", "cost", "price"),
        "What is the budget, and how are payments split?",
    ),
    (
        "revisions",
        ("revision", "revisions", "changes round", "feedback round", "iterations"),
        "How many rounds of changes are included before extra work is charged?",
    ),
]


def sentences(text: str) -> list[str]:
    parts = [part.strip() for part in _SENTENCE_SPLIT.split(text or "")]
    return [part for part in parts if part]


def candidates(text: str) -> list[Candidate]:
    """Propose claims. One of them is a paraphrase on purpose."""
    found: list[Candidate] = []
    for sentence in sentences(text):
        if len(sentence.split()) < 4:
            continue
        if _is_vague(sentence):
            continue
        label = sentence if len(sentence) <= 70 else sentence[:67].rstrip() + "..."
        found.append(Candidate(point=f"The client said: {label}", quote=sentence))
        if len(found) >= 6:
            break

    # Deliberately not word for word: this is what a lazy extractor produces,
    # and the gate must refuse to confirm it.
    if found:
        found.append(
            Candidate(
                point="The client wants a modern, professional design.",
                quote="The client wants a modern professional design.",
            )
        )
    return found


def vague_points(text: str) -> list[tuple[str, str]]:
    """Sentences with no measurable criterion, as (point, reason)."""
    points: list[tuple[str, str]] = []
    for sentence in sentences(text):
        if _is_vague(sentence):
            points.append(
                (
                    sentence,
                    "No measurable criterion in the sentence, so it cannot be built or checked.",
                )
            )
    return points


def _is_vague(sentence: str) -> bool:
    lowered = sentence.casefold()
    return any(marker in lowered for marker in VAGUE_MARKERS)


def missing_decisions(text: str) -> list[tuple[str, str]]:
    """Checklist items the text never addresses, as (label, question)."""
    lowered = (text or "").casefold()
    missing: list[tuple[str, str]] = []
    for label, keywords, question in DECISION_CHECKLIST:
        if not any(keyword in lowered for keyword in keywords):
            missing.append((label, question))
    return missing
