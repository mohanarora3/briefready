"""Tests for the scope comparison: new, changed and already agreed."""

from __future__ import annotations

from app.scope import compare_scope

ORIGINAL = (
    "We need a website for our bakery. It should have five pages, one of them a gallery. "
    "We want it live before Diwali."
)


def statuses(report):
    return {item.status for item in report.items}


def test_a_repeated_requirement_is_already_agreed():
    report = compare_scope(ORIGINAL, "It should have five pages, one of them a gallery.")
    assert report.items[0].status == "already_agreed"
    assert report.counts.needs_approval == 0


def test_a_rewritten_requirement_is_a_change_and_shows_the_line_it_replaces():
    report = compare_scope(ORIGINAL, "It should have eight pages, one of them a gallery.")
    changed = [item for item in report.items if item.status == "changed"]
    assert changed
    assert changed[0].against.startswith("It should have five pages")
    assert changed[0].needs_approval is True


def test_something_the_agreement_never_mentions_is_new():
    report = compare_scope(ORIGINAL, "Please also build an admin dashboard with sales reports.")
    new = [item for item in report.items if item.status == "new"]
    assert new
    assert new[0].needs_approval is True
    assert "new work" in new[0].reason


def test_every_item_carries_a_quote_from_the_new_request():
    request = (
        "It should have five pages, one of them a gallery. "
        "Please also build an admin dashboard with sales reports."
    )
    report = compare_scope(ORIGINAL, request)
    for item in report.items:
        if item.status == "unverified":
            continue
        assert item.quote in request
        start, end = item.span
        assert request[start:end] == item.quote


def test_the_counts_match_the_items():
    report = compare_scope(
        ORIGINAL,
        "It should have five pages, one of them a gallery. Build an admin dashboard.",
    )
    counts = report.counts
    assert counts.already_agreed + counts.changed + counts.new + counts.unverified == len(report.items)
    assert counts.needs_approval == counts.changed + counts.new
    assert str(counts.new) in report.summary


def test_a_line_too_short_to_quote_is_not_counted_either_way():
    report = compare_scope(ORIGINAL, "Yes")
    assert report.items[0].status == "unverified"
    assert report.counts.needs_approval == 0


def test_one_sentence_with_two_requests_is_split_into_both():
    """'Add a dashboard and make it eight pages' is one new request and one change."""
    report = compare_scope(
        ORIGINAL,
        "Can we also add an admin dashboard with sales reports, and make it eight pages instead of five?",
    )
    by_status = {item.status: item for item in report.items}
    assert "new" in by_status
    assert "changed" in by_status
    assert "eight pages" in by_status["changed"].text
    assert by_status["changed"].against.startswith("It should have five pages")


def test_a_rewritten_date_is_a_change_once_the_model_looks_at_it(monkeypatch):
    """Word for word, "launch moves to 20 January" shares nothing with the agreement."""
    import app.scope as scope_module

    original = "It should have five pages, one of them a gallery. We want it live before the Winter deadline."
    report = compare_scope(original, "Launch moves to 20 January.")
    assert report.items[0].status == "new"

    monkeypatch.setattr(
        scope_module,
        "check_scope",
        lambda lines, items: ({0: {"status": "changed", "against": 1, "reason": "It replaces the date."}}, ""),
    )
    refined, note = scope_module.refine_scope(report, original, "Launch moves to 20 January.")
    assert refined.items[0].status == "changed"
    assert refined.items[0].against.startswith("We want it live")
    assert refined.items[0].needs_approval is True
    assert refined.counts.changed == 1
    assert refined.counts.new == 0
    assert note == ""


def test_without_a_model_the_word_for_word_result_stands(monkeypatch):
    import app.scope as scope_module

    original = "We want it live before the Winter deadline."
    report = compare_scope(original, "Launch moves to 20 January.")
    monkeypatch.setattr(
        scope_module, "check_scope", lambda lines, items: ({}, "No model key is set, so this check was skipped.")
    )
    refined, note = scope_module.refine_scope(report, original, "Launch moves to 20 January.")
    assert refined.items[0].status == "new"
    assert "skipped" in note


def test_restating_the_agreement_is_not_a_change():
    """'Keep the login and payment as agreed' is a confirmation, not a change."""
    original = "We need login and payment. It should have five pages."
    report = compare_scope(original, "Keep the login and payment as agreed.")
    assert report.items[0].status == "already_agreed"
    assert report.counts.needs_approval == 0
