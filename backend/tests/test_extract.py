"""Tests for the deterministic extractor: splitting, gaps and vague wording."""

from __future__ import annotations

from app.extract_stub import (
    DECISION_CHECKLIST,
    candidates,
    missing_decisions,
    split_sentences,
    vague_points,
)

CLIENT_TEXT = (
    "Hi, we need a website for our bakery. It should have five pages, one of them "
    "a gallery. We want it live before Diwali. We will send the photos ourselves. "
    "Make it look modern and professional."
)


def test_splits_on_semicolons():
    parts = split_sentences("Five pages; a gallery; a contact form")
    assert parts == ["Five pages", "a gallery", "a contact form"]


def test_a_single_semicolon_inside_prose_is_not_split():
    parts = split_sentences("It should have five pages; one of them a gallery.")
    assert parts == ["It should have five pages; one of them a gallery."]


def test_splits_list_items_and_lines():
    parts = split_sentences("- five pages\n- a gallery\n1. contact form")
    assert parts == ["five pages", "a gallery", "contact form"]


def test_keeps_decimals_together_and_punctuation_attached():
    """Quotes must stay verbatim, so the sentence keeps its own full stop."""
    parts = split_sentences("The budget is 5.5 lakh. Is that fixed?")
    assert parts == ["The budget is 5.5 lakh.", "Is that fixed?"]


def test_checklist_covers_every_decision():
    labels = [label for label, _, _ in DECISION_CHECKLIST]
    assert labels == [
        "pages and screens",
        "features",
        "content ownership",
        "dates",
        "definition of done",
        "budget",
        "revisions",
        "hosting and domain",
        "accessibility",
        "analytics",
        "who signs off",
    ]
    assert all(question.endswith("?") for _, _, question in DECISION_CHECKLIST)


def test_reports_the_new_gaps_with_their_own_question():
    missing = dict(missing_decisions(CLIENT_TEXT))
    assert "hosting and domain" in missing
    assert "accessibility" in missing
    assert "analytics" in missing
    assert "who signs off" in missing
    assert "domain" in missing["hosting and domain"]
    assert "screen reader" in missing["accessibility"]


def test_a_gap_closes_when_the_text_addresses_it():
    text = CLIENT_TEXT + " Hosting is on Vercel and we already pay for the domain."
    assert "hosting and domain" not in dict(missing_decisions(text))


def test_every_named_vague_term_is_detected():
    for phrase in [
        "Make it modern.",
        "It should look professional.",
        "A clean layout please.",
        "The site must be fast.",
        "Keep it user-friendly.",
        "We need it as soon as possible.",
        "Pick a reasonable number of pages.",
    ]:
        assert vague_points(phrase), phrase


def test_vague_terms_match_whole_words_only():
    assert vague_points("Breakfast menu should be listed.") == []


def test_each_vague_point_carries_a_question():
    points = vague_points("Make it look modern and professional.")
    assert points
    sentence, reason, question = points[0]
    assert "modern" in reason and "professional" in reason
    assert question.endswith("?")
    assert "modern" in question


def test_vague_sentences_do_not_become_candidates():
    quoted = " ".join(c.quote for c in candidates("Make it look modern and professional."))
    assert "modern" not in quoted


def test_candidates_quote_the_text_verbatim():
    for candidate in candidates(CLIENT_TEXT):
        if candidate.quote == "The client wants a modern professional design.":
            continue  # the deliberate paraphrase the gate must reject
        assert candidate.quote in CLIENT_TEXT


def test_a_long_message_is_not_truncated():
    text = " ".join(f"Requirement number {i} is a real sentence here." for i in range(1, 16))
    quoted = [c.quote for c in candidates(text)]
    assert len(quoted) == 16  # 15 sentences plus the deliberate paraphrase


def test_a_deferred_decision_is_not_closed_by_a_keyword():
    """'Budget is not decided, we will confirm later' must leave the budget open."""
    text = "Budget is not decided, we will confirm later. Hosting we do not know yet. Launch is soon."
    gaps = dict(missing_decisions(text))
    assert "budget" in gaps
    assert "hosting and domain" in gaps
    assert "dates" in gaps


def test_a_short_specific_sentence_still_becomes_a_candidate():
    """Three words can carry the most specific fact in the message."""
    quoted = [candidate.quote for candidate in candidates("Launch 15 March. Budget 2.5 lakh. Priya signs off.")]
    assert "Launch 15 March." in quoted
    assert "Budget 2.5 lakh." in quoted
    assert "Priya signs off." in quoted


def test_a_short_sentence_settles_its_decision():
    gaps = dict(missing_decisions("Launch 15 March. Budget 2.5 lakh. Priya signs off."))
    assert "dates" not in gaps
    assert "budget" not in gaps
    assert "who signs off" not in gaps


def test_a_question_does_not_close_a_decision():
    """'Can you send a quote?' asks for a price, it does not set a budget."""
    gaps = dict(missing_decisions("We need a website. Can you send a quote?"))
    assert "budget" in gaps


def test_a_description_of_what_exists_does_not_close_a_decision():
    text = (
        "The product launch is coming. The layout is designed for 1440 pixel screens. "
        "Keyboard shortcuts are important to us."
    )
    gaps = dict(missing_decisions(text))
    assert "dates" in gaps
    assert "pages and screens" in gaps
    assert "accessibility" in gaps


def test_a_real_page_count_still_closes_pages():
    gaps = dict(missing_decisions("We need a site with 8 pages."))
    assert "pages and screens" not in gaps


def test_a_named_date_still_closes_dates():
    for text in ("Launch 15 March.", "We want it live before Diwali.", "The deadline is 20 January."):
        assert "dates" not in dict(missing_decisions(text)), text


def test_paying_for_something_does_not_close_the_budget():
    gaps = dict(missing_decisions("Hosting is on the account we already pay for."))
    assert "budget" in gaps
