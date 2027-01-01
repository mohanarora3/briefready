"""Tests for the two model checks that sit on top of the gate.

No test calls a provider: the model is stubbed, because what matters here is what
the review does with a verdict, and that it carries on without one.
"""

from __future__ import annotations

import app.answers as answers_module
import app.pipeline as pipeline_module
from app.support import check_answers, check_contradictions, check_support

BAKERY = (
    "Hi, we need a website for our bakery. It should have five pages, one of them "
    "a gallery. We want it live before Diwali. We will send the photos ourselves. "
    "Make it look modern and professional."
)


def use_model(monkeypatch):
    """Pretend a model is configured, so the claim checks run."""
    from app.extract_stub import candidates as stub_candidates

    monkeypatch.setattr(
        pipeline_module,
        "extract_claims",
        lambda text: (stub_candidates(text), "model:test/test-model", "The model proposed the claims."),
    )


def stub_claims(verdicts=None, contradictions=None, note=""):
    def _stub(claims):
        return verdicts or {}, contradictions or [], note

    return _stub


def test_without_a_model_every_confirmed_claim_is_unchecked(monkeypatch):
    body = pipeline_module.review_text(BAKERY)
    assert body.confirmed
    for point in body.confirmed:
        assert point.support == "unchecked"
    assert "skipped" in body.meta.support_note.lower() or body.meta.support_note == ""


def test_a_claim_the_model_rejects_leaves_the_confirmed_group(monkeypatch):
    use_model(monkeypatch)
    monkeypatch.setattr(pipeline_module, "check_claims", stub_claims({0: ("rejected", "The quote is about the bakery, not the members area.")}))
    body = pipeline_module.review_text(BAKERY)
    confirmed_points = [point.point for point in body.confirmed]
    assert body.unclear[0].point not in confirmed_points
    support = [point for point in body.unclear if point.kind == "support"]
    assert len(support) == 1
    assert support[0].question.endswith("?")


def test_a_claim_that_needs_confirmation_becomes_a_question(monkeypatch):
    use_model(monkeypatch)
    monkeypatch.setattr(pipeline_module, "check_claims", stub_claims({1: ("needs_confirmation", "The quote says five pages, the claim says eight.")}))
    body = pipeline_module.review_text(BAKERY)
    support = [point for point in body.unclear if point.kind == "support"]
    assert support
    assert support[0].priority == "important"
    assert "does not carry this claim" in support[0].reason or "eight" in support[0].reason


def test_verified_claims_stay_confirmed_and_say_so(monkeypatch):
    use_model(monkeypatch)
    monkeypatch.setattr(pipeline_module, "check_claims", stub_claims({index: ("verified", "") for index in range(20)}))
    body = pipeline_module.review_text(BAKERY)
    assert body.confirmed
    assert all(point.support == "verified" for point in body.confirmed)
    assert "checked" in body.meta.support_note.lower()


def test_a_failed_check_leaves_the_gate_verdict_standing(monkeypatch):
    use_model(monkeypatch)
    monkeypatch.setattr(pipeline_module, "check_claims", stub_claims(note="The check did not run (HTTP 500)."))
    body = pipeline_module.review_text(BAKERY)
    assert body.confirmed
    assert all(point.support == "unchecked" for point in body.confirmed)
    assert "HTTP 500" in body.meta.support_note


def test_contradictions_carry_a_severity_and_a_question(monkeypatch):
    use_model(monkeypatch)
    monkeypatch.setattr(
        pipeline_module,
        "check_claims",
        stub_claims(
            contradictions=[
                {"a": 0, "b": 1, "severity": "high", "question": "Can both be true?", "reason": "One says five, one says eight."}
            ]
        ),
    )
    body = pipeline_module.review_text(BAKERY)
    assert body.contradictions
    assert body.contradictions[0].severity == "high"
    assert body.contradictions[0].question.endswith("?")


def test_no_contradictions_is_a_normal_answer(monkeypatch):
    use_model(monkeypatch)
    monkeypatch.setattr(pipeline_module, "check_claims", stub_claims())
    body = pipeline_module.review_text(BAKERY)
    assert body.contradictions == []


def test_support_parsing_drops_entries_it_cannot_use(monkeypatch):
    payload = {
        "checks": [
            {"index": 1, "verdict": "verified", "reason": "ok"},
            {"index": 9, "verdict": "verified"},
            {"index": 2, "verdict": "maybe"},
            {"index": "x", "verdict": "verified"},
        ]
    }
    monkeypatch.setattr("app.support.call_json", lambda system, user: (payload, ""))
    verdicts, note = check_support([("a", "b"), ("c", "d")])
    assert verdicts == {0: ("verified", "ok")}
    assert note == ""


def test_contradiction_parsing_needs_two_distinct_known_items(monkeypatch):
    payload = {
        "contradictions": [
            {"a": 1, "b": 1, "severity": "high", "question": "Same item?"},
            {"a": 1, "b": 9, "severity": "high", "question": "Out of range?"},
            {"a": 1, "b": 2, "severity": "urgent", "question": "Bad severity?"},
            {"a": 1, "b": 2, "severity": "low", "question": "Is it five or eight pages"},
        ]
    }
    monkeypatch.setattr("app.support.call_json", lambda system, user: (payload, ""))
    found, _ = check_contradictions([("a", "b"), ("c", "d")])
    assert len(found) == 1
    assert found[0]["question"].endswith("?")


def test_a_deferring_reply_does_not_settle_a_decision():
    """'We can discuss the budget later' must leave the budget open."""
    reply = "We can discuss the budget later. Hosting is on Vercel."
    report = answers_module.fold_answers(BAKERY, reply)
    settled = {item.decision for item in report.resolutions}
    assert "budget" not in settled
    assert "hosting and domain" in settled


def test_a_deferred_decision_stays_open_with_a_note():
    report = answers_module.fold_answers(BAKERY, "We can discuss the budget later.")
    open_items = {question.item: question for question in report.still_open}
    assert "budget" in open_items
    assert "postpones" in open_items["budget"].note


def test_a_deferred_answer_from_the_model_keeps_the_decision_open(monkeypatch):
    monkeypatch.setattr(
        answers_module,
        "check_answers",
        lambda pairs: ({0: ("deferred", "It promises an answer later.")}, ""),
    )
    report = answers_module.fold_answers(
        BAKERY, "Budget is something we should nail down with the team."
    )
    assert not any(item.decision == "budget" for item in report.resolutions)
    open_items = {question.item: question for question in report.still_open}
    assert "deferred" in open_items["budget"].note


def test_a_plainly_stated_answer_resolves_even_if_the_model_wanted_more(monkeypatch):
    """A client who answers the question has answered it; 'partial' is not a refusal."""
    monkeypatch.setattr(
        answers_module,
        "check_answers",
        lambda pairs: ({0: ("partial", "It names the host but not the domain.")}, ""),
    )
    report = answers_module.fold_answers(
        BAKERY, "Hosting is on the GoDaddy account we already pay for."
    )
    decisions = {item.decision for item in report.resolutions}
    assert "hosting and domain" in decisions
    assert report.resolutions[0].verdict == "partial"


def test_i_will_sign_off_resolves_the_sign_off_decision():
    report = answers_module.fold_answers(BAKERY, "I will sign off at the end.")
    decisions = {item.decision for item in report.resolutions}
    assert "who signs off" in decisions


def test_answers_parsing_drops_verdicts_it_cannot_use(monkeypatch):
    payload = {"checks": [{"index": 1, "verdict": "settled"}, {"index": 2, "verdict": "probably"}]}
    monkeypatch.setattr("app.support.call_json", lambda system, user: (payload, ""))
    verdicts, note = check_answers([("budget", "60000"), ("dates", "soon")])
    assert verdicts == {0: ("settled", "")}
    assert note == ""


def test_a_slow_model_skips_the_second_call(monkeypatch):
    """A provider that is already slow does not get a second chance to be slow."""
    import time as time_module

    from app.extract_stub import candidates as stub_candidates

    def slow_extraction(text):
        time_module.sleep(0)
        return stub_candidates(text), "model:test/slow", "The model proposed the claims."

    monkeypatch.setattr(pipeline_module, "extract_claims", slow_extraction)
    monkeypatch.setattr(pipeline_module, "SLOW_EXTRACTION_SECONDS", -1.0)
    called = {"n": 0}

    def must_not_run(claims):
        called["n"] += 1
        return {}, [], ""

    monkeypatch.setattr(pipeline_module, "check_claims", must_not_run)
    body = pipeline_module.review_text(BAKERY)
    assert called["n"] == 0
    assert "skipped" in body.meta.support_note.lower()
