"""Tests for folding the client's replies back into the brief."""

from __future__ import annotations

from app.answers import fold_answers

BAKERY = (
    "Hi, we need a website for our bakery. It should have five pages, one of them "
    "a gallery. We want it live before Diwali. We will send the photos ourselves. "
    "Make it look modern and professional."
)

REPLY = (
    "Budget is 60000 rupees for the first version. "
    "Hosting is on Vercel and we already pay for the domain. "
    "Our director Priya signs off on the final version."
)


def test_an_answer_settles_the_decision_it_addresses():
    report = fold_answers(BAKERY, REPLY)
    decisions = {item.decision for item in report.resolutions}
    assert "budget" in decisions
    assert "hosting and domain" in decisions
    assert "who signs off" in decisions


def test_every_resolution_quotes_the_reply_word_for_word():
    report = fold_answers(BAKERY, REPLY)
    for item in report.resolutions:
        assert item.answer in REPLY
        start, end = item.span
        assert REPLY[start:end] == item.answer


def test_a_reply_that_says_nothing_about_a_decision_leaves_it_open():
    report = fold_answers(BAKERY, "Looks good, thanks.")
    assert report.resolutions == []
    open_items = {question.item for question in report.still_open if question.source == "gap"}
    assert "budget" in open_items


def test_settled_decisions_leave_the_question_list():
    before = fold_answers(BAKERY, "Thanks.")
    after = fold_answers(BAKERY, REPLY)
    assert len(after.still_open) < len(before.still_open)


def test_answering_raises_the_readiness_score():
    before = fold_answers(BAKERY, "Thanks.")
    after = fold_answers(BAKERY, REPLY)
    assert after.readiness.score > before.readiness.score


def test_the_brief_is_regenerated_with_the_answers_in_it():
    report = fold_answers(BAKERY, REPLY)
    headings = [section.heading for section in report.brief_sections]
    assert "Settled by the client's reply" in headings
    settled = next(s for s in report.brief_sections if s.heading == "Settled by the client's reply")
    assert "60000" in settled.body


def test_a_new_request_in_the_reply_is_shown_as_a_scope_change():
    """A reply that also asks for something new is not just an answer."""
    report = fold_answers(BAKERY, REPLY + " Also please add a Hindi version of the whole site.")
    texts = " ".join(item.text for item in report.new_requests).lower()
    assert "hindi" in texts


def test_the_trace_shows_the_answer_as_the_source():
    report = fold_answers(BAKERY, REPLY)
    resolved = [item for item in report.trace if item.status == "resolved"]
    assert resolved
    assert all(item.source == "reply" for item in resolved)
    assert all(item.quote for item in resolved)


def test_a_thank_you_line_is_not_a_scope_change():
    report = fold_answers(BAKERY, REPLY + " Thanks for the questions, this is clear.")
    texts = " ".join(item.text for item in report.new_requests).lower()
    assert "thanks" not in texts


def test_the_sentences_that_answered_questions_are_not_new_requests():
    report = fold_answers(BAKERY, REPLY)
    answers = {item.answer.strip(" .") for item in report.resolutions}
    for item in report.new_requests:
        assert item.text.strip(" .") not in answers


def test_a_hosting_answer_does_not_close_the_budget():
    """'we already pay for' is about hosting, not about money set aside."""
    report = fold_answers(BAKERY, "Hosting is on the GoDaddy account we already pay for.")
    decisions = {item.decision for item in report.resolutions}
    assert "hosting and domain" in decisions
    assert "budget" not in decisions
