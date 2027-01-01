"""Tests for acceptance criteria: testable conditions, marked proposed."""

from __future__ import annotations

from app.criteria import PROPOSED_LABEL, acceptance_criteria
from app.pipeline import review_text

BAKERY = (
    "Hi, we need a website for our bakery. It should have five pages, one of them "
    "a gallery. We want it live before Diwali. We will send the photos ourselves. "
    "Make it look modern and professional."
)


def test_a_login_requirement_gets_login_criteria():
    criteria = acceptance_criteria("Members can log in and save their favourites.")
    assert any("sign in" in criterion.lower() for criterion in criteria)
    assert any("password" in criterion.lower() for criterion in criteria)


def test_a_page_count_in_words_becomes_a_number():
    criteria = acceptance_criteria("It should have five pages, one of them a gallery.")
    assert any("All 5 pages" in criterion for criterion in criteria)


def test_a_requirement_no_rule_knows_still_gets_a_checkable_criterion():
    criteria = acceptance_criteria("The client wants the logo in navy.")
    assert len(criteria) >= 1
    assert all(criterion.strip().endswith(".") for criterion in criteria)


def test_criteria_are_capped_so_the_list_stays_a_checklist():
    criteria = acceptance_criteria("Users log in, pay by card, search, book a slot and get a reminder.")
    assert len(criteria) <= 4


def test_every_confirmed_requirement_carries_proposed_criteria():
    body = review_text(BAKERY)
    assert body.acceptance
    assert len(body.acceptance) == len(body.confirmed)
    for group in body.acceptance:
        assert group.status == "proposed"
        assert group.criteria
        assert group.requirement == body.confirmed[0].point or group.requirement


def test_the_proposed_label_says_the_client_has_not_approved_them():
    assert "not approved" in PROPOSED_LABEL
