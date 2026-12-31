"""Tests for the hard rule: no quote, no confirmed."""

from __future__ import annotations

from app.verify import Candidate, gate_claims, normalize, verify_quote

CLIENT_TEXT = (
    "Hi, we need a website for our bakery. It should have five pages, one of them "
    "a gallery. We want it live before Diwali. We will send the photos ourselves. "
    "Make it look modern and professional."
)


def test_exact_quote_is_confirmed():
    check = verify_quote(CLIENT_TEXT, "It should have five pages")
    assert check.ok is True
    assert check.reason == ""


def test_unquotable_claim_is_rejected():
    """A claim whose quote appears nowhere in the text must not be confirmed."""
    check = verify_quote(CLIENT_TEXT, "The client needs a booking system with payments")
    assert check.ok is False
    assert check.reason == "not_in_source"


def test_paraphrase_is_rejected():
    """Same meaning, different words: still rejected."""
    check = verify_quote(CLIENT_TEXT, "We would like the site online before Diwali")
    assert check.ok is False
    assert check.reason == "not_in_source"


def test_paraphrase_that_only_swaps_one_word_is_rejected():
    check = verify_quote(CLIENT_TEXT, "It should have six pages")
    assert check.ok is False


def test_quote_must_not_skip_words():
    """A quote stitched across two sentences is not a quote."""
    check = verify_quote(CLIENT_TEXT, "five pages Make it look modern")
    assert check.ok is False


def test_whitespace_and_case_do_not_break_a_real_quote():
    text = "We need   a landing page,\nand a contact form."
    check = verify_quote(text, "we need a landing page, and a contact form")
    assert check.ok is True


def test_empty_quote_is_rejected():
    assert verify_quote(CLIENT_TEXT, "").reason == "empty_quote"
    assert verify_quote(CLIENT_TEXT, "   ").reason == "empty_quote"


def test_quote_too_short_is_rejected():
    """One common word must not be able to confirm an unrelated claim."""
    assert verify_quote(CLIENT_TEXT, "website").reason == "quote_too_short"


def test_gate_downgrades_the_bad_candidate_and_keeps_the_good_one():
    gated = gate_claims(
        CLIENT_TEXT,
        [
            Candidate(point="Five page site", quote="It should have five pages"),
            Candidate(point="Booking system", quote="a booking system with payments"),
        ],
    )
    assert gated[0].confirmed is True
    assert gated[1].confirmed is False
    assert gated[1].reason  # a human-readable reason travels with it


def test_no_confirmed_claim_without_a_verbatim_span():
    """Invariant: every confirmed point's quote is inside the normalized source."""
    source = CLIENT_TEXT
    candidates = [
        Candidate(point="ok", quote="It should have five pages"),
        Candidate(point="invented", quote="a mobile app for iOS and Android"),
        Candidate(point="paraphrased", quote="We want it online before Diwali"),
        Candidate(point="ok", quote="We will send the photos ourselves"),
        Candidate(point="empty", quote=""),
    ]
    for gated in gate_claims(source, candidates):
        if gated.confirmed:
            assert normalize(gated.quote) in normalize(source)
