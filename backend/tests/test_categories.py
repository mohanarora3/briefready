"""Tests for the category wording on top of the fixed eleven decisions.

The decision list does not change. What changes is how the question for a
decision is worded when the message reads like a shop, an event, a product or a
portfolio.
"""

from __future__ import annotations

import app.pipeline as pipeline_module
from app.categories import CATEGORY_NOTE, category_question, detect_category
from app.extract_stub import DECISION_CHECKLIST

SHOP = (
    "We need an online shop for our bakery. Customers should be able to add products "
    "to a cart and check out. We ship across India and take returns within a week."
)
EVENT = (
    "We need a page for our design conference. Tickets go on sale soon, the schedule "
    "has twelve speakers, and the venue is in Pune."
)
SAAS = (
    "We are building a tool for freelance designers. Users sign up, connect their "
    "accounts and pay a monthly subscription. There is a dashboard."
)
PORTFOLIO = (
    "I am a freelance photographer and need a portfolio. I want one page per project "
    "and a gallery of my selected work."
)
GENERIC = (
    "We need a five page site for a small law firm: home, about, services, team and "
    "contact. The deadline is 30 September."
)


def test_each_kind_of_project_is_recognised():
    assert detect_category(SHOP) == "e-commerce"
    assert detect_category(EVENT) == "event"
    assert detect_category(SAAS) == "saas"
    assert detect_category(PORTFOLIO) == "portfolio"


def test_a_brief_with_no_clear_kind_stays_generic():
    assert detect_category(GENERIC) == ""
    assert detect_category("We need a website. It should look modern and professional.") == ""


def test_one_stray_word_does_not_decide_the_kind():
    assert detect_category("We need a website for our shop.") == ""


def test_a_shop_is_asked_about_its_pages_and_its_stock():
    pages = category_question("e-commerce", "pages and screens", "generic pages?")
    content = category_question("e-commerce", "content ownership", "generic content?")
    assert "product page" in pages and "checkout" in pages
    assert "stock" in content


def test_an_event_is_asked_about_its_date_before_the_event():
    dates = category_question("event", "dates", "generic dates?")
    assert "event date" in dates and "before it" in dates


def test_a_product_is_asked_about_screens_and_billing():
    pages = category_question("saas", "pages and screens", "generic pages?")
    features = category_question("saas", "features", "generic features?")
    assert "sign-up" in pages and "billing" in pages
    assert "billing" in features


def test_a_portfolio_is_asked_about_the_work_on_show():
    content = category_question("portfolio", "content ownership", "generic content?")
    assert "case studies" in content


def test_decisions_with_no_specific_wording_keep_the_generic_question():
    assert category_question("e-commerce", "accessibility", "generic accessibility?") == "generic accessibility?"
    assert category_question("", "pages and screens", "generic pages?") == "generic pages?"


def test_every_category_wording_covers_a_real_decision():
    labels = {label for label, _keywords, _question in DECISION_CHECKLIST}
    from app.categories import QUESTION_OVERRIDES

    for category, overrides in QUESTION_OVERRIDES.items():
        unknown = set(overrides) - labels
        assert not unknown, f"{category} words a decision that does not exist: {unknown}"


def test_every_category_wording_ends_in_a_question():
    from app.categories import QUESTION_OVERRIDES

    for overrides in QUESTION_OVERRIDES.values():
        for question in overrides.values():
            assert question.endswith("?")


def test_the_review_uses_the_category_wording_and_says_so():
    body = pipeline_module.review_text(SHOP)
    assert body.meta.category == "e-commerce"
    assert body.meta.category_note == CATEGORY_NOTE["e-commerce"]
    pages = [item for item in body.missing if item.item == "pages and screens"]
    if pages:
        assert "product page" in pages[0].question


def test_the_review_still_asks_about_the_same_eleven_decisions():
    for text in (SHOP, EVENT, SAAS, PORTFOLIO, GENERIC):
        body = pipeline_module.review_text(text)
        labels = {item.item for item in body.missing}
        assert labels <= {label for label, _keywords, _question in DECISION_CHECKLIST}
        assert len(body.missing) <= len(DECISION_CHECKLIST)


def test_a_generic_brief_gets_no_category_line():
    body = pipeline_module.review_text(GENERIC)
    assert body.meta.category == ""
    assert body.meta.category_note == ""


def test_the_category_never_changes_what_is_confirmed():
    body = pipeline_module.review_text(SHOP)
    for point in body.confirmed:
        assert point.quote in SHOP
