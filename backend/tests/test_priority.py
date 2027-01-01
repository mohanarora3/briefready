"""Tests for question priority: every question has a level and a reason."""

from __future__ import annotations

from app.extract_stub import DECISION_CHECKLIST
from app.priority import (
    DECISION_PRIORITY,
    DECISION_WHY,
    PRIORITY_ORDER,
    vague_priority,
    vague_why,
)

CLIENT_TEXT = (
    "Hi, we need a website for our bakery. It should have five pages, one of them "
    "a gallery. We want it live before Diwali. We will send the photos ourselves. "
    "Make it look modern and professional."
)


def test_every_decision_has_a_priority_and_a_reason():
    for label, _keywords, _question in DECISION_CHECKLIST:
        assert DECISION_PRIORITY[label] in PRIORITY_ORDER
        assert DECISION_WHY[label].endswith(".")


def test_the_blocking_decisions_are_critical():
    critical = {label for label, level in DECISION_PRIORITY.items() if level == "critical"}
    assert critical == {"pages and screens", "features", "dates", "definition of done"}


def test_a_date_word_is_critical_and_a_design_word_is_not():
    assert vague_priority(["asap"]) == "critical"
    assert vague_priority(["modern"]) == "important"
    assert vague_priority(["etc"]) == "optional"


def test_the_reason_names_what_kind_of_ambiguity_it_is():
    assert "date" in vague_why(["asap"]).lower()
    assert "design" in vague_why(["modern"]).lower()
