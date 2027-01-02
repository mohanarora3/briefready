"""Contradictions found without a model.

The model check in ``support.py`` reads two confirmed claims and says whether they
can both hold. It is the better reader, and it is also the part that disappears
when the provider is slow or down - which, on a free tier, is often. So the same
question gets a second, deterministic answer here: compare the confirmed
sentences for the few clashes a person would spot by eye.

What this can catch, and nothing else:

* **money** - two different totals for the budget.
* **deadline** - two different dates given for the launch.
* **event** - a page due after the event it is for.
* **polarity** - "no payments at all" beside "payments through Stripe".
* **exclusivity** - "iOS only" beside "must work on Android and desktop".
* **ownership** - "we will send the photos" beside "you will take the photos".

Each rule needs both halves stated plainly in the message, so a quiet brief
produces no contradictions, and every hit names the two sentences and the
question that settles it. Like the model check, this can only add a question:
it never confirms, rejects or removes anything the gate accepted.
"""

from __future__ import annotations

import re

MONTHS = {
    "january": 1, "jan": 1,
    "february": 2, "feb": 2,
    "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "may": 5,
    "june": 6, "jun": 6,
    "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}

MONTH_NAMES = {
    1: "January", 2: "February", 3: "March", 4: "April", 5: "May", 6: "June",
    7: "July", 8: "August", 9: "September", 10: "October", 11: "November",
    12: "December",
}

_MONTH_ALT = "|".join(sorted(MONTHS, key=len, reverse=True))

# "1 March", "1st of March 2027", "March 1", "March 1st", "2027-03-01".
_DATE_PATTERNS = [
    re.compile(
        rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({_MONTH_ALT})\b(?:\s+(\d{{4}}))?",
        re.IGNORECASE,
    ),
    re.compile(
        rf"\b({_MONTH_ALT})\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?:\s+(\d{{4}}))?",
        re.IGNORECASE,
    ),
    re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b"),
]

# A month with no day: "live in April", "sometime in June".
_MONTH_ONLY = re.compile(rf"\bin\s+({_MONTH_ALT})\b", re.IGNORECASE)

DEADLINE_WORDS = (
    "live", "launch", "deadline", "go live", "ready by", "deliver", "due",
    "ship", "handover", "finish", "wrap up", "first version",
)

EVENT_WORDS = (
    "event", "conference", "wedding", "festival", "show", "expo", "meetup",
    "party", "ceremony", "summit", "workshop", "takes place", "is on",
    "starts on", "scheduled for", "happens on",
)

BUDGET_WORDS = (
    "budget", "cost", "price", "quote", "pay", "all in", "stretch", "spend",
    "fee", "charge", "rupees", "inr", "usd", "dollars",
)

_AMOUNT_CURRENCY = re.compile(
    r"(?:₹|rs\.?|inr|usd|\$|€|£)\s*([\d][\d,]*(?:\.\d+)?)\s*(k|lakh|lakhs|lac|crore|cr)?",
    re.IGNORECASE,
)
_AMOUNT_WORD = re.compile(
    r"\b([\d][\d,]*(?:\.\d+)?)\s*(k|lakh|lakhs|lac|crore|cr)?\s*"
    r"(?:rupees|rs\.?|inr|dollars|usd)\b",
    re.IGNORECASE,
)

_MULTIPLIER = {"k": 1_000, "lakh": 100_000, "lakhs": 100_000, "lac": 100_000,
               "crore": 10_000_000, "cr": 10_000_000}

# Topics whose opposite in two sentences is a real clash. Each entry is
# (topic, words that name it).
TOPICS: dict[str, tuple[str, ...]] = {
    "wordpress": ("wordpress",),
    "shopify": ("shopify",),
    "wix": ("wix",),
    "cms": ("cms", "content management system"),
    "payments": ("payment", "payments", "payment step", "checkout", "stripe",
                 "razorpay", "paypal", "gateway"),
    "billing": ("billing", "paid tier", "paid tiers", "paid plan", "paid plans",
                "paid subscription", "subscription", "paid"),
    "ios": ("ios", "iphone", "app store"),
    "android": ("android",),
    "desktop": ("desktop", "laptop"),
    "browser": ("browser", "web app", "in a browser"),
}

# Topics that compete inside one decision: choosing one excludes the other.
TOPIC_GROUPS: dict[str, tuple[str, ...]] = {
    "platform": ("wordpress", "shopify", "wix", "cms"),
    "device": ("ios", "android", "desktop", "browser"),
}

NEGATION_CUES = (
    "no", "not", "never", "without", "zero", "none", "don't want", "do not want",
    "doesn't want", "does not want", "don't need", "do not need", "doesn't need",
    "does not need", "no need for", "avoid", "skip", "cancel",
)

TOPIC_QUESTION = {
    "payments": "Are online payments in scope, or is there no payment step at all?",
    "billing": "Is the first version free only, or does it have paid tiers?",
    "wordpress": "Is the build in WordPress, or is it a custom build?",
    "cms": "Is there a CMS, or is the site hand-built?",
    "ios": "Is it iOS only, or does it also have to work elsewhere?",
    "android": "Does it have to work on Android as well?",
}

TOPIC_LABEL = {
    "wordpress": "WordPress",
    "shopify": "Shopify",
    "wix": "Wix",
    "cms": "a CMS",
    "payments": "online payments",
    "billing": "a paid plan",
    "ios": "iOS",
    "android": "Android",
    "desktop": "a desktop version",
    "browser": "a browser version",
}

ARTIFACTS: dict[str, tuple[str, ...]] = {
    "photos": ("photo", "photos", "photograph", "photographs", "images", "pictures"),
    "copy": ("copy", "text", "wording", "content", "words"),
    "logo": ("logo",),
    "video": ("video", "videos"),
}

_CLIENT_OWNER = re.compile(
    r"\b(we|i|our team|us|the client)\b[^.;]{0,40}?"
    r"\b(will|shall|'ll|are going to|can)\b[^.;]{0,20}?"
    r"\b(send|write|supply|provide|take|shoot|give|share|create)\b",
    re.IGNORECASE,
)
_VENDOR_OWNER = re.compile(
    r"\b(you|your team|the agency|the developer)\b[^.;]{0,40}?"
    r"\b(will|shall|'ll|are going to|can)\b[^.;]{0,20}?"
    r"\b(send|write|supply|provide|take|shoot|give|share|create)\b",
    re.IGNORECASE,
)


def _claim_text(claim: tuple[str, str]) -> str:
    point, quote = claim
    return quote or point


def _has(text: str, words: tuple[str, ...]) -> bool:
    low = text.lower()
    return any(word in low for word in words)


def _format_money(value: float, rupees: bool) -> str:
    return f"{'₹' if rupees else '$'}{value:,.0f}"


_BARE_AMOUNT = re.compile(r"\b(\d[\d,]{2,})(k|lakh|lakhs|lac|crore|cr)?\b", re.IGNORECASE)


def _amounts(text: str, allow_bare: bool = False) -> list[tuple[float, str]]:
    """Every money amount in a sentence, with the text it was written as.

    ``allow_bare`` also accepts a plain number ("we can stretch the budget to
    120,000"), which is how people write a budget when the currency is already
    established one sentence earlier.
    """
    found: list[tuple[float, str, int, int]] = []
    for pattern in (_AMOUNT_CURRENCY, _AMOUNT_WORD):
        for match in pattern.finditer(text):
            if any(match.start() < end and match.end() > start for _v, _r, start, end in found):
                continue
            value, unit = match.group(1), (match.group(2) or "").lower()
            found.append((_to_number(value, unit), match.group(0).strip(), match.start(), match.end()))
    if allow_bare and not found:
        for match in _BARE_AMOUNT.finditer(text):
            value, unit = match.group(1), (match.group(2) or "").lower()
            number = _to_number(value, unit)
            if not unit and 1990 <= number <= 2100 and "," not in value:
                continue  # a year, not an amount
            if number < 1000:
                continue
            found.append((number, match.group(0).strip(), match.start(), match.end()))
    return [(value, raw) for value, raw, _start, _end in found]


def _to_number(value: str, unit: str) -> float:
    number = float(value.replace(",", ""))
    return number * _MULTIPLIER.get(unit, 1)


def _dates(text: str) -> list[tuple[int, int | None, str]]:
    """Calendar dates in a sentence as (month, day or None, as written)."""
    found: list[tuple[int, int | None, str]] = []
    taken: list[tuple[int, int]] = []

    def overlaps(start: int, end: int) -> bool:
        return any(start < e and end > s for s, e in taken)

    for pattern in _DATE_PATTERNS:
        for match in pattern.finditer(text):
            if overlaps(match.start(), match.end()):
                continue
            groups = match.groups()
            if pattern is _DATE_PATTERNS[2]:
                year, month, day = groups
                found.append((int(month), int(day), f"{int(day)} {MONTH_NAMES[int(month)]}"))
            elif pattern is _DATE_PATTERNS[0]:
                day, month, _year = groups
                month_number = MONTHS[month.lower()]
                found.append((month_number, int(day), f"{int(day)} {MONTH_NAMES[month_number]}"))
            else:
                month, day, _year = groups
                month_number = MONTHS[month.lower()]
                found.append((month_number, int(day), f"{int(day)} {MONTH_NAMES[month_number]}"))
            taken.append((match.start(), match.end()))

    for match in _MONTH_ONLY.finditer(text):
        if overlaps(match.start(), match.end()):
            continue
        month_number = MONTHS[match.group(1).lower()]
        found.append((month_number, None, MONTH_NAMES[month_number]))
        taken.append((match.start(), match.end()))
    return found


def _pair(a: int, b: int, severity: str, question: str, reason: str, rule: str) -> dict:
    return {
        "a": min(a, b),
        "b": max(a, b),
        "severity": severity,
        "question": question,
        "reason": reason,
        "rule": rule,
    }


def _money_conflicts(claims: list[tuple[str, str]]) -> list[dict]:
    # One currency for the whole message: a later sentence that says "120,000" is
    # still rupees when an earlier one says so.
    rupees = any(
        re.search(r"₹|rs\.?\b|inr|rupee", _claim_text(claim), re.IGNORECASE) for claim in claims
    )
    totals: list[tuple[int, float, str]] = []
    for index, claim in enumerate(claims):
        text = _claim_text(claim)
        if not _has(text, BUDGET_WORDS):
            continue
        amounts = _amounts(text, allow_bare=True)
        # Two amounts in one sentence is a payment split, not a conflict.
        if len(amounts) != 1:
            continue
        totals.append((index, amounts[0][0], text))
    found: list[dict] = []
    for i in range(len(totals)):
        for j in range(i + 1, len(totals)):
            first, second = totals[i], totals[j]
            low, high = sorted((first[1], second[1]))
            if low <= 0 or high / low < 1.25:
                continue
            found.append(
                _pair(
                    first[0], second[0], "high",
                    f"Is the budget {_format_money(low, rupees)} or {_format_money(high, rupees)}?",
                    f"One sentence gives {_format_money(first[1], rupees)} and another gives "
                    f"{_format_money(second[1], rupees)} for the same work.",
                    "money",
                )
            )
    return found


def _deadline_conflicts(claims: list[tuple[str, str]]) -> list[dict]:
    deadlines: list[tuple[int, int, int | None, str]] = []
    for index, claim in enumerate(claims):
        text = _claim_text(claim)
        if not _has(text, DEADLINE_WORDS):
            continue
        # "The copy is due by 1 August" is a content date, not the launch date.
        if _has(text, ("photo", "photos", "text", "copy", "logo", "images", "content")) and not _has(
            text, ("live", "launch", "go live", "deadline", "site", "app", "page", "build")
        ):
            continue
        dates = _dates(text)
        if not dates:
            continue
        month, day, written = dates[0]
        deadlines.append((index, month, day, written))
    found: list[dict] = []
    for i in range(len(deadlines)):
        for j in range(i + 1, len(deadlines)):
            first, second = deadlines[i], deadlines[j]
            if (first[1], first[2]) == (second[1], second[2]):
                continue
            found.append(
                _pair(
                    first[0], second[0], "high",
                    f"Is the launch {first[3]} or {second[3]}?",
                    "The message gives two different dates for the launch, and only one of "
                    "them can be planned against.",
                    "deadline",
                )
            )
    return found


def _event_conflicts(claims: list[tuple[str, str]], existing: list[dict]) -> list[dict]:
    events: list[tuple[int, int, int | None, str]] = []
    deadlines: list[tuple[int, int, int | None, str]] = []
    for index, claim in enumerate(claims):
        text = _claim_text(claim)
        dates = _dates(text)
        if not dates:
            continue
        month, day, written = dates[0]
        is_event = _has(text, EVENT_WORDS)
        is_deadline = _has(text, DEADLINE_WORDS)
        # A sentence that is both ("the launch party is on 4 May") is an event date.
        if is_event:
            events.append((index, month, day, written))
        elif is_deadline:
            deadlines.append((index, month, day, written))
    found: list[dict] = []
    taken = {(item["a"], item["b"]) for item in existing}
    for event in events:
        for deadline in deadlines:
            if (min(event[0], deadline[0]), max(event[0], deadline[0])) in taken:
                continue
            if (deadline[1], deadline[2] or 0) < (event[1], event[2] or 0):
                continue  # the page is due before the event: that is the normal case
            found.append(
                _pair(
                    event[0], deadline[0], "high",
                    f"The page is due {deadline[3]} but the event is {event[3]}. Which is right?",
                    f"The work is dated after the event it is for ({event[3]}), so the page "
                    "would be finished when nobody needs it.",
                    "event",
                )
            )
    return found


def _polarity_of(text: str, words: tuple[str, ...]) -> int:
    """+1 when the topic is asked for, -1 when it is ruled out, 0 when not named."""
    low = text.lower()
    for word in words:
        start = low.find(word)
        while start >= 0:
            window = low[max(0, start - 45):start]
            if any(re.search(rf"\b{re.escape(cue)}\b", window) for cue in NEGATION_CUES):
                return -1
            if re.search(rf"\b{re.escape(word)}\b[^.;]{{0,25}}\b(at all|whatsoever)\b", low):
                return -1
            start = low.find(word, start + 1)
    return 1 if any(re.search(rf"\b{re.escape(word)}", low) for word in words) else 0


def _polarity_conflicts(claims: list[tuple[str, str]]) -> list[dict]:
    found: list[dict] = []
    for topic, words in TOPICS.items():
        positive: list[int] = []
        negative: list[int] = []
        for index, claim in enumerate(claims):
            polarity = _polarity_of(_claim_text(claim), words)
            if polarity > 0:
                positive.append(index)
            elif polarity < 0:
                negative.append(index)
        if positive and negative:
            found.append(
                _pair(
                    positive[0], negative[0], "high",
                    TOPIC_QUESTION.get(
                        topic, f"Is {TOPIC_LABEL.get(topic, topic)} in scope or not?"
                    ),
                    f"One sentence asks for {TOPIC_LABEL.get(topic, topic)} and another rules it out.",
                    "polarity",
                )
            )
    return found


def _exclusivity_conflicts(claims: list[tuple[str, str]]) -> list[dict]:
    found: list[dict] = []
    for group, topics in TOPIC_GROUPS.items():
        exclusive: list[tuple[int, str]] = []
        named: list[tuple[int, str]] = []
        for index, claim in enumerate(claims):
            text = _claim_text(claim)
            low = text.lower()
            for topic in topics:
                words = TOPICS.get(topic, (topic,))
                if not any(word in low for word in words):
                    continue
                if _polarity_of(text, words) <= 0:
                    continue
                named.append((index, topic))
                if re.search(rf"\b{re.escape(topic)}\b[^.;]{{0,15}}\bonly\b", low) or re.search(
                    rf"\bonly\b[^.;]{{0,15}}\b{re.escape(topic)}\b", low
                ):
                    exclusive.append((index, topic))
        for index, topic in exclusive:
            for other_index, other in named:
                if other_index == index or other == topic:
                    continue
                found.append(
                    _pair(
                        index, other_index, "high",
                        f"Is it {TOPIC_LABEL.get(topic, topic)} only, or does it have to "
                        f"work with {TOPIC_LABEL.get(other, other)} too?",
                        f"One sentence limits the build to {TOPIC_LABEL.get(topic, topic)} and "
                        f"another brings in {TOPIC_LABEL.get(other, other)}.",
                        "exclusivity",
                    )
                )
                break
    return found


def _ownership_conflicts(claims: list[tuple[str, str]]) -> list[dict]:
    found: list[dict] = []
    seen_pairs: set[tuple[int, int]] = set()
    for artifact, words in ARTIFACTS.items():
        client: list[int] = []
        vendor: list[int] = []
        for index, claim in enumerate(claims):
            text = _claim_text(claim)
            if not _has(text, words):
                continue
            if _CLIENT_OWNER.search(text):
                client.append(index)
            if _VENDOR_OWNER.search(text):
                vendor.append(index)
        for first in client:
            for second in vendor:
                if first == second or (min(first, second), max(first, second)) in seen_pairs:
                    continue
                seen_pairs.add((min(first, second), max(first, second)))
                found.append(
                    _pair(
                        first, second, "medium",
                        f"Who supplies the {artifact}: you or the client?",
                        f"Both sides are given the {artifact} in the same message.",
                        "ownership",
                    )
                )
    return found


_SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


def deterministic_contradictions(claims: list[tuple[str, str]]) -> list[dict]:
    """Pairs of confirmed claims that cannot both hold, found without a model.

    ``claims`` is ``[(claim, quote), ...]`` in the order the confirmed points are
    shown, so the indices returned point at the same list the model check uses.
    """
    if len(claims) < 2:
        return []
    found: list[dict] = []
    found.extend(_money_conflicts(claims))
    dates = _deadline_conflicts(claims)
    found.extend(dates)
    found.extend(_event_conflicts(claims, dates))
    found.extend(_polarity_conflicts(claims))
    found.extend(_exclusivity_conflicts(claims))
    found.extend(_ownership_conflicts(claims))

    unique: list[dict] = []
    seen: set[tuple[int, int, str]] = set()
    for item in found:
        key = (item["a"], item["b"], item["rule"])
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    unique.sort(key=lambda item: (_SEVERITY_ORDER.get(item["severity"], 1), item["a"], item["b"]))
    return unique
