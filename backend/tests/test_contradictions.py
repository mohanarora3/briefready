"""Tests for the contradiction check that runs without a model.

The model check is tested in test_support.py. This file covers the deterministic
half: the clashes a reader can find by comparing the confirmed sentences, which
is the half that still works when the provider is down.
"""

from __future__ import annotations

import app.pipeline as pipeline_module
from app.contradictions import deterministic_contradictions

BAKERY = (
    "Hi, we need a new website for our bakery.\n\n"
    "The site has to be live before 1 March.\n"
    "The launch is planned for 20 June.\n\n"
    "Our budget is fixed at 40,000 rupees and cannot go up.\n"
    "We can stretch the budget to 120,000 if the design is good.\n\n"
    "The site will be built in WordPress only.\n"
    "We do not want WordPress or any CMS; it must be a custom React build.\n\n"
    "We will send all the photos and text ourselves.\n"
    "You will write all the copy and take the photos.\n"
)

CLEAN = (
    "We need a five page site for a small law firm: home, about, services, team and contact.\n\n"
    "The deadline is 30 September and the budget is 80,000 rupees, paid in two parts.\n\n"
    "We will send the text and the team photos ourselves by 1 September.\n"
    "Our office manager Priya signs off on the design.\n\n"
    "Hosting and the domain are already bought on Cloudflare.\n"
    "Two rounds of changes are included.\n"
    "We want Google Analytics on every page.\n"
)


def rules(claims):
    return [item["rule"] for item in deterministic_contradictions(claims)]


def test_two_budgets_are_a_contradiction():
    found = deterministic_contradictions(
        [
            ("budget is 40,000", "Our budget is fixed at 40,000 rupees and cannot go up."),
            ("budget can stretch", "We can stretch the budget to 120,000 if the design is good."),
        ]
    )
    assert len(found) == 1
    assert found[0]["severity"] == "high"
    assert "40,000" in found[0]["question"] and "120,000" in found[0]["question"]


def test_restating_the_same_budget_is_not_a_contradiction():
    assert (
        deterministic_contradictions(
            [
                ("budget 80,000", "The budget is 80,000 rupees."),
                ("budget 80,000 again", "As agreed the budget is 80,000 rupees, all in."),
            ]
        )
        == []
    )


def test_a_payment_split_in_one_sentence_is_not_a_contradiction():
    assert (
        deterministic_contradictions(
            [
                ("budget 80,000 split", "The budget is 80,000 rupees, paid in two parts."),
            ]
        )
        == []
    )


def test_two_launch_dates_are_a_contradiction():
    found = deterministic_contradictions(
        [
            ("live before 1 March", "The site has to be live before 1 March."),
            ("launch 20 June", "The launch is planned for 20 June."),
        ]
    )
    assert [item["rule"] for item in found] == ["deadline"]
    assert "1 March" in found[0]["question"] and "20 June" in found[0]["question"]


def test_one_launch_date_is_not_a_contradiction():
    assert (
        deterministic_contradictions(
            [
                ("live before 1 March", "The site has to be live before 1 March."),
                ("five pages", "It needs five pages."),
            ]
        )
        == []
    )


def test_a_page_due_after_its_event_is_a_contradiction():
    found = deterministic_contradictions(
        [
            ("page live by 5 May", "The page must be live by 5 May."),
            ("conference 12 April", "The conference itself is on 12 April."),
        ]
    )
    assert [item["rule"] for item in found] == ["event"]
    assert "12 April" in found[0]["question"]


def test_a_page_due_before_its_event_is_not_a_contradiction():
    assert (
        deterministic_contradictions(
            [
                ("page live by 5 May", "The page must be live by 5 May."),
                ("conference 12 June", "The conference itself is on 12 June."),
            ]
        )
        == []
    )


def test_no_payments_beside_stripe_is_a_contradiction():
    found = deterministic_contradictions(
        [
            ("no payment step", "Tickets are free and there is no payment step at all."),
            ("stripe payments", "We need online ticket payments through Stripe in the first version."),
        ]
    )
    assert [item["rule"] for item in found] == ["polarity"]
    assert found[0]["severity"] == "high"


def test_ruling_something_out_alone_is_not_a_contradiction():
    assert (
        deterministic_contradictions(
            [
                ("no cms", "We do not want a CMS; it must be a custom build."),
                ("five pages", "It needs five pages."),
            ]
        )
        == []
    )


def test_ios_only_beside_android_and_desktop_is_a_contradiction():
    found = deterministic_contradictions(
        [
            ("ios only", "It is a mobile app for iOS only."),
            ("everywhere", "It must work in any browser on desktop and on Android."),
        ]
    )
    assert "exclusivity" in [item["rule"] for item in found]


def test_both_sides_given_the_photos_is_one_contradiction():
    found = deterministic_contradictions(
        [
            ("we send photos", "We will send all the photos ourselves."),
            ("you take photos", "You will take the photos and write the copy."),
        ]
    )
    assert [item["rule"] for item in found] == ["ownership"]
    assert found[0]["severity"] == "medium"
    assert found[0]["question"].endswith("?")


def test_a_clean_brief_has_no_contradictions():
    claims = [(line, line) for line in CLEAN.split("\n") if line.strip()]
    assert deterministic_contradictions(claims) == []


def test_one_claim_can_never_contradict_itself():
    assert deterministic_contradictions([("only one", "The budget is 40,000 rupees and 90,000 rupees.")]) == []


def test_the_rules_find_the_clashes_in_a_real_contradictory_brief():
    assert rules([(line, line) for line in BAKERY.split("\n") if line.strip()]) == [
        "deadline",
        "money",
        "polarity",
        "ownership",
    ]


def test_the_review_carries_contradictions_even_when_the_model_never_runs():
    body = pipeline_module.review_text(BAKERY)
    assert body.meta.extractor == "stub"
    assert len(body.contradictions) == 4
    points = {point.point for point in body.confirmed}
    for item in body.contradictions:
        assert item.a in points and item.b in points
        assert item.question.endswith("?")
    assert "4 contradiction(s)" in body.meta.contradiction_note
    assert "skipped" in body.meta.support_note.lower()


def test_a_clean_review_says_there_are_none():
    body = pipeline_module.review_text(CLEAN)
    assert body.contradictions == []
    assert "No two confirmed requirements" in body.meta.contradiction_note


def test_a_pair_the_model_and_the_rules_both_found_is_reported_once(monkeypatch):
    from app.extract_stub import candidates as stub_candidates

    monkeypatch.setattr(
        pipeline_module,
        "extract_claims",
        lambda text: (stub_candidates(text), "model:test/test-model", "The model proposed the claims."),
    )
    monkeypatch.setattr(
        pipeline_module,
        "check_claims",
        lambda claims: (
            {},
            [{"a": 1, "b": 2, "severity": "high", "question": "Both dates?", "reason": "two dates"}],
            "",
        ),
    )
    body = pipeline_module.review_text(BAKERY)
    questions = [item.question for item in body.contradictions]
    assert "Both dates?" not in questions
    assert len(body.contradictions) == 4


def test_a_free_plan_beside_paid_tiers_asks_about_the_tiers():
    found = deterministic_contradictions(
        [
            ("free only", "The app launches with a free plan only, no paid tiers at all."),
            ("paid tiers", "Billing must be in the first version, with three paid tiers from day one."),
        ]
    )
    assert [item["rule"] for item in found] == ["polarity"]
    assert "paid tiers" in found[0]["question"]


def test_a_bare_number_inherits_the_currency_of_the_message():
    found = deterministic_contradictions(
        [
            ("budget 40,000", "Our budget is fixed at 40,000 rupees and cannot go up."),
            ("budget 120,000", "We can stretch the budget to 120,000 if the design is good."),
        ]
    )
    assert "₹40,000" in found[0]["question"] and "₹120,000" in found[0]["question"]
    assert "$" not in found[0]["reason"]
