"""Tests for the readiness score: a rubric a reader can add up."""

from __future__ import annotations

from app.pipeline import review_text
from app.readiness import DISCLAIMER, WEIGHTS, evaluate, ScoreInput, OpenQuestion

BAKERY = (
    "Hi, we need a website for our bakery. It should have five pages, one of them "
    "a gallery. We want it live before Diwali. We will send the photos ourselves. "
    "Make it look modern and professional."
)

COMPLETE = (
    "We need a five page site: home, about, services, gallery and contact. "
    "Features: a contact form and a gallery. We will write all the content and send the photos ourselves. "
    "The deadline is 20 March. Finished means the site is live and the contact form delivers mail. "
    "Budget is 60000 rupees. Two rounds of revisions are included. "
    "Hosting is on Vercel and we already pay for the domain. "
    "Accessibility: WCAG AA with keyboard navigation. Analytics: GA4 with page views. "
    "Our director Priya signs off."
)


def test_weights_add_up_to_a_hundred():
    assert sum(WEIGHTS.values()) == 100


def test_the_score_stays_between_zero_and_a_hundred():
    for text in (BAKERY, COMPLETE, "Build me something."):
        score = review_text(text).readiness.score
        assert 0 <= score <= 100


def test_every_rubric_line_earns_no_more_than_its_weight():
    report = review_text(BAKERY).readiness
    for line in report.rubric:
        assert 0 <= line.earned <= line.weight
        assert line.detail
        assert line.fix.endswith(".")


def test_a_settled_brief_scores_higher_than_a_vague_one():
    vague = review_text(BAKERY).readiness.score
    settled = review_text(COMPLETE).readiness.score
    assert settled > vague
    assert settled >= 70
    assert vague < 40


def test_the_band_says_what_the_score_means():
    assert review_text(COMPLETE).readiness.band == "ready to build"
    assert review_text(BAKERY).readiness.band == "not ready to build"


def test_it_says_it_is_not_a_prediction_of_success():
    assert "not a prediction of success" in DISCLAIMER
    assert "not a prediction of success" in review_text(BAKERY).readiness.disclaimer


def test_next_steps_say_what_to_resolve_and_what_it_is_worth():
    report = review_text(BAKERY).readiness
    assert report.next_steps
    for step in report.next_steps:
        assert step.action
        assert step.priority in {"critical", "important", "optional"}
        assert step.gain >= 0
    assert any(step.gain > 0 for step in report.next_steps)


def test_answering_a_question_can_only_raise_the_score():
    state = ScoreInput(
        decisions_total=11,
        decisions_settled=4,
        confirmed=4,
        gate_open=1,
        questions=(
            OpenQuestion(id="gap-budget", priority="important", source="gap"),
            OpenQuestion(id="gap-dates", priority="critical", source="gap"),
        ),
    )
    score, _ = evaluate(state)
    answered = ScoreInput(
        decisions_total=11,
        decisions_settled=5,
        confirmed=4,
        gate_open=1,
        questions=(
            OpenQuestion(id="gap-budget", priority="important", source="gap", resolved=True),
            OpenQuestion(id="gap-dates", priority="critical", source="gap"),
        ),
    )
    assert evaluate(answered)[0] > score


def test_no_open_questions_scores_every_question_line_in_full():
    state = ScoreInput(
        decisions_total=11,
        decisions_settled=11,
        confirmed=5,
        gate_open=0,
        questions=(),
    )
    score, lines = evaluate(state)
    assert score == 100
    assert all(line.earned == line.weight for line in lines)
