"""Tests for locating a quote in the pasted text.

The gate decides whether a quote counts. This module decides where it sits, so
the interface can highlight it. The two must agree, or a confirmed point could
point at the wrong sentence.
"""

from __future__ import annotations

from app.extract_stub import candidates
from app.locate import build_index, find_span
from app.verify import verify_quote

CLIENT_TEXT = (
    "Hi, we need a website for our bakery. It should have five pages, one of them "
    "a gallery. We want it live before Diwali. We will send the photos ourselves. "
    "Make it look modern and professional."
)


def test_finds_an_exact_sentence():
    quote = "It should have five pages, one of them a gallery."
    span = find_span(CLIENT_TEXT, quote)
    assert span is not None
    assert CLIENT_TEXT[span[0]:span[1]] == quote


def test_ignores_letter_case():
    span = find_span(CLIENT_TEXT, "it should have five pages")
    assert span is not None
    assert CLIENT_TEXT[span[0]:span[1]] == "It should have five pages"


def test_matches_across_collapsed_whitespace():
    source = "We need   a landing page,\nand a contact form."
    quote = "we need a landing page, and a contact form"
    span = find_span(source, quote)
    assert span is not None
    assert source[span[0]:span[1]] == source.rstrip(".")


def test_returns_none_when_the_quote_is_absent():
    assert find_span(CLIENT_TEXT, "a booking system with payments") is None


def test_returns_none_for_an_empty_quote_or_source():
    assert find_span(CLIENT_TEXT, "") is None
    assert find_span("", "five pages please") is None


def test_finds_the_second_occurrence_after_the_first():
    source = "Ship the report. Ship the report again."
    span = find_span(source, "ship the report again")
    assert span is not None
    assert source[span[0]:span[1]] == "Ship the report again"


def test_index_maps_every_character_back_to_the_original():
    normalized, positions = build_index(CLIENT_TEXT)
    assert len(normalized) == len(positions)
    assert normalized == normalized.lower()
    assert positions[0] == 0


def test_locator_and_gate_agree_on_every_candidate():
    for candidate in candidates(CLIENT_TEXT):
        gate_says_ok = verify_quote(CLIENT_TEXT, candidate.quote).ok
        located = find_span(CLIENT_TEXT, candidate.quote) is not None
        assert gate_says_ok == located, candidate.quote
