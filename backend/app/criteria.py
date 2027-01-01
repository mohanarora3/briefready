"""Acceptance criteria for each confirmed requirement.

A confirmed requirement says what the client wants. An acceptance criterion says
how anyone - including someone who was not in the meeting - can check that it is
true. These are generated from the requirement's own words with a fixed set of
templates, so the same requirement always produces the same criteria, and every
one is marked *proposed*: the client has not agreed to them yet.

The templates are deliberately plain and observable. Nothing here claims the
work is done; a criterion is a test, not a result.
"""

from __future__ import annotations

import re

PROPOSED_LABEL = "Proposed - the client has not approved these yet."

_NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
}

_PAGE_COUNT = re.compile(
    r"\b(\d{1,2}|" + "|".join(_NUMBER_WORDS) + r")\s+(?:web\s+)?pages?\b", re.IGNORECASE
)

# (name, trigger words, criteria). The first matching rule supplies the
# criteria; a requirement can match several rules.
RULES: list[tuple[str, tuple[str, ...], tuple[str, ...]]] = [
    (
        "login",
        ("login", "log in", "sign in", "signin", "sign up", "signup", "register",
         "account", "accounts", "authentication"),
        (
            "A new visitor can create an account with a valid email address and password.",
            "A returning user can sign in, and is still signed in after reloading the page.",
            "A wrong password shows an error and does not sign the user in.",
            "A signed-out visitor who opens a page that needs an account is sent to the sign-in page.",
        ),
    ),
    (
        "payment",
        ("payment", "payments", "pay", "checkout", "card", "razorpay", "stripe",
         "upi", "order", "orders"),
        (
            "A test payment with a valid card completes and the order is recorded.",
            "A declined card shows an error and no order is created.",
            "The amount charged on the test payment matches the price shown on the page.",
        ),
    ),
    (
        "gallery",
        ("gallery", "portfolio", "slideshow", "carousel", "image gallery"),
        (
            "Every image in the gallery loads and opens at full size when clicked.",
            "An image that fails to load shows a placeholder instead of an empty space.",
        ),
    ),
    (
        "forms",
        ("form", "contact", "enquiry", "enquiries", "inquiry", "newsletter", "subscribe"),
        (
            "Submitting the form with an empty required field shows an error and sends nothing.",
            "A valid submission shows a confirmation and the message is received.",
        ),
    ),
    (
        "search",
        ("search", "filter", "filters", "sort", "browse"),
        (
            "A search with a word that exists returns the matching items.",
            "A search with a word that does not exist shows an empty state, not an error.",
        ),
    ),
    (
        "booking",
        ("book", "booking", "bookings", "reserve", "reservation", "classes", "appointment",
         "schedule", "slot", "slots"),
        (
            "A free slot can be booked and then shows as taken for everyone else.",
            "Booking the same slot twice from two tabs does not create two bookings.",
        ),
    ),
    (
        "notifications",
        ("reminder", "reminders", "notification", "notifications", "alert", "alerts", "email"),
        (
            "A reminder arrives before the event it is for, with the time and place in it.",
            "Turning the reminder off stops it arriving.",
        ),
    ),
    (
        "dashboard",
        ("dashboard", "admin", "report", "reports", "analytics", "stats"),
        (
            "The dashboard shows real data for an account with activity, not placeholder numbers.",
            "An account with no activity yet shows an empty state instead of zeros that look like data.",
        ),
    ),
    (
        "mobile",
        ("ios", "android", "mobile app", "app store", "play store", "responsive", "phone"),
        (
            "The main task can be completed on a phone screen without horizontal scrolling.",
            "The layout does not overlap or cut off text at 390 pixels wide.",
        ),
    ),
    (
        "attendance",
        ("attendance", "history", "records", "list of"),
        (
            "A user with past activity sees it listed in date order.",
            "A user with no past activity sees an empty state, not a blank page.",
        ),
    ),
]


def _page_count(text: str) -> int | None:
    match = _PAGE_COUNT.search(text or "")
    if not match:
        return None
    value = match.group(1).lower()
    if value.isdigit():
        return int(value)
    return _NUMBER_WORDS.get(value)


def _matched_rules(requirement: str) -> list[tuple[str, tuple[str, ...]]]:
    lowered = (requirement or "").casefold()
    found: list[tuple[str, tuple[str, ...]]] = []
    for name, triggers, criteria in RULES:
        if any(trigger in lowered for trigger in triggers):
            found.append((name, criteria))
    return found


def acceptance_criteria(requirement: str, quote: str = "") -> list[str]:
    """Testable conditions for one confirmed requirement.

    Two rules at most, so the list stays a checklist rather than a document. A
    requirement no rule recognises still gets a criterion that can be checked:
    someone who has not read the brief has to be able to confirm it.
    """
    criteria: list[str] = []

    pages = _page_count(requirement) or _page_count(quote)
    if pages:
        criteria.append(f"All {pages} pages exist, and each one is reachable from the menu.")
        criteria.append("Each page has its own title in the browser tab.")

    for _name, rule_criteria in _matched_rules(requirement)[:2]:
        for criterion in rule_criteria:
            if criterion not in criteria:
                criteria.append(criterion)

    if not criteria:
        subject = (requirement or quote or "").strip().rstrip(".")
        criteria.append(
            "A reviewer who has not read this brief can use the finished build and confirm "
            f"this is true: {subject}."
        )
        criteria.append(
            "The handover checklist has a pass or fail line for it that the client can read."
        )

    return criteria[:4]
