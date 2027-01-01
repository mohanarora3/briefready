"""Two model checks that sit on top of the quote gate, never under it.

The gate answers one question: is the quote in the message, word for word? That
is necessary and not sufficient. A quote can exist and still not support the
claim built on it - "we need a website" is in the message, and "the client wants
a members area" is not supported by it.

So there is a second check, and it only ever removes confidence:

* **support** - for each confirmed claim, does the quoted sentence, read plainly,
  actually say what the claim says? verified, needs_confirmation, or rejected.
  A claim that is not verified stops being shown as confirmed.
* **contradictions** - two confirmed claims that cannot both be true, with a
  severity and the question that settles it.

Both run after the deterministic gate, on its survivors only, in one batched call
each. Both are optional: with no key, or on any error, the review carries on with
the gate's verdict alone and says so. Nothing here can confirm anything, and
nothing here can stop the page from working.
"""

from __future__ import annotations

from .model import call_json

SUPPORT_VERDICTS = ("verified", "needs_confirmation", "rejected")
CHECK_BUDGET_SECONDS = 6.0

SUPPORT_SYSTEM = (
    "You check whether a quoted sentence supports a claim about a client's project. "
    "For each numbered item you get a claim and a quote. Read the quote plainly and "
    "decide one of three verdicts:\n"
    "- verified: the quote states the claim, or entails it directly without adding anything.\n"
    "- needs_confirmation: the quote is related, but the claim adds something the quote "
    "does not say (a number, a feature, a decision, a scope).\n"
    "- rejected: the quote does not support the claim at all.\n"
    "Be strict about additions and generous about rewording that keeps the meaning. "
    'Reply with JSON only: {"checks":[{"index":1,"verdict":"verified","reason":"one short sentence"}]}'
)

SUPPORT_USER = "Items:\n{items}"

CONTRADICTION_SYSTEM = (
    "You look for contradictions between requirements in one project brief. Two items "
    "contradict only when they cannot both be true or both be built as written. "
    "Doubt, ambiguity or missing detail is not a contradiction. If nothing clearly "
    "contradicts, return an empty list: that is the normal answer.\n"
    "For each contradiction give the two item numbers, a severity (high when the build "
    "cannot start, medium when the work changes, low when it is a wording clash), the "
    "question that settles it, and one short reason.\n"
    'Reply with JSON only: {"contradictions":[{"a":1,"b":2,"severity":"high",'
    '"question":"...","reason":"..."}]}'
)

CONTRADICTION_USER = "Items:\n{items}"


def _item_lines(claims: list[tuple[str, str]]) -> str:
    return "\n".join(
        f'{index + 1}. claim: {point}\n   quote: "{quote}"'
        for index, (point, quote) in enumerate(claims)
    )


CLAIMS_SYSTEM = (
    SUPPORT_SYSTEM
    + "\n\nYou also look for contradictions between the same items. Two items contradict "
    "only when they cannot both be true or both be built as written; doubt, ambiguity or "
    "missing detail is not a contradiction, and an empty list is the normal answer. For "
    "each contradiction give the two item numbers, a severity (high when the build cannot "
    "start, medium when the work changes, low when it is a wording clash), the question "
    "that settles it, and one short reason.\n"
    'Reply with JSON only: {"checks":[{"index":1,"verdict":"verified","reason":"..."}],'
    '"contradictions":[{"a":1,"b":2,"severity":"high","question":"...","reason":"..."}]}'
)


def check_claims(
    claims: list[tuple[str, str]]
) -> tuple[dict[int, tuple[str, str]], list[dict], str]:
    """One call for both checks: does each quote carry its claim, and do any two clash.

    One request instead of two keeps a free provider's rate limit out of the way
    and halves the wait on a review.
    """
    if not claims:
        return {}, [], ""
    # The claim check is the one that can be skipped, so it gets a shorter budget
    # than extraction: the page should answer even when the provider is slow.
    payload, note = call_json(
        CLAIMS_SYSTEM, SUPPORT_USER.format(items=_item_lines(claims)), budget=CHECK_BUDGET_SECONDS
    )
    if payload is None:
        return {}, [], note
    verdicts = _parse_support(payload, len(claims))
    contradictions = _parse_contradictions(payload, len(claims))
    if not verdicts and not contradictions:
        return {}, [], "The claim check returned nothing usable, so the gate's verdict stands."
    return verdicts, contradictions, ""


def check_support(claims: list[tuple[str, str]]) -> tuple[dict[int, tuple[str, str]], str]:
    """Ask the model whether each quote supports its claim.

    Returns ``(verdicts, note)`` where ``verdicts`` maps a 0-based claim index to
    ``(verdict, reason)``. An empty dict means the check did not run, and the note
    says why.
    """
    if not claims:
        return {}, ""
    payload, note = call_json(SUPPORT_SYSTEM, SUPPORT_USER.format(items=_item_lines(claims)))
    if payload is None:
        return {}, note

    verdicts = _parse_support(payload, len(claims))
    if not verdicts:
        return {}, "The support check returned nothing usable, so the gate's verdict stands."
    return verdicts, ""


def _parse_support(payload: dict, count: int) -> dict[int, tuple[str, str]]:
    verdicts: dict[int, tuple[str, str]] = {}
    for entry in payload.get("checks") or []:
        if not isinstance(entry, dict):
            continue
        try:
            index = int(entry.get("index")) - 1
        except (TypeError, ValueError):
            continue
        verdict = str(entry.get("verdict") or "").strip().lower()
        if index < 0 or index >= count or verdict not in SUPPORT_VERDICTS:
            continue
        verdicts[index] = (verdict, str(entry.get("reason") or "").strip())
    return verdicts


def check_contradictions(claims: list[tuple[str, str]]) -> tuple[list[dict], str]:
    """Ask the model for confirmed claims that cannot both be true."""
    if len(claims) < 2:
        return [], ""
    payload, note = call_json(
        CONTRADICTION_SYSTEM, CONTRADICTION_USER.format(items=_item_lines(claims))
    )
    if payload is None:
        return [], note

    return _parse_contradictions(payload, len(claims)), ""


def _parse_contradictions(payload: dict, count: int) -> list[dict]:
    found: list[dict] = []
    seen: set[tuple[int, int]] = set()
    for entry in payload.get("contradictions") or []:
        if not isinstance(entry, dict):
            continue
        try:
            a = int(entry.get("a")) - 1
            b = int(entry.get("b")) - 1
        except (TypeError, ValueError):
            continue
        if a == b or min(a, b) < 0 or max(a, b) >= count:
            continue
        key = (min(a, b), max(a, b))
        if key in seen:
            continue
        severity = str(entry.get("severity") or "").strip().lower()
        if severity not in ("high", "medium", "low"):
            continue
        question = str(entry.get("question") or "").strip()
        if not question.endswith("?"):
            question = (question.rstrip(".") + "?") if question else ""
        if not question:
            continue
        seen.add(key)
        found.append(
            {
                "a": a,
                "b": b,
                "severity": severity,
                "question": question,
                "reason": str(entry.get("reason") or "").strip(),
            }
        )
    return found


ANSWER_VERDICTS = ("settled", "partial", "deferred")

ANSWER_SYSTEM = (
    "You check whether a client's sentence settles a decision a project brief needs. "
    "For each numbered item you get the decision and the client's sentence. Decide:\n"
    "- settled: the sentence gives the decision itself - a date, a number, a name, a "
    "provider, a yes or a no.\n"
    "- partial: it says something relevant but leaves the decision open.\n"
    "- deferred: it postpones the decision (later, we will discuss, not sure, we will see).\n"
    "A sentence that only repeats the topic, or promises an answer, is not settled. "
    'Reply with JSON only: {"checks":[{"index":1,"verdict":"settled","reason":"one short sentence"}]}'
)

ANSWER_USER = "Items:\n{items}"


def check_answers(pairs: list[tuple[str, str]]) -> tuple[dict[int, tuple[str, str]], str]:
    """Ask the model whether each reply sentence actually settles its decision."""
    if not pairs:
        return {}, ""
    items = "\n".join(
        f'{index + 1}. decision: {decision}\n   sentence: "{answer}"'
        for index, (decision, answer) in enumerate(pairs)
    )
    payload, note = call_json(ANSWER_SYSTEM, ANSWER_USER.format(items=items))
    if payload is None:
        return {}, note

    verdicts: dict[int, tuple[str, str]] = {}
    for entry in payload.get("checks") or []:
        if not isinstance(entry, dict):
            continue
        try:
            index = int(entry.get("index")) - 1
        except (TypeError, ValueError):
            continue
        verdict = str(entry.get("verdict") or "").strip().lower()
        if index < 0 or index >= len(pairs) or verdict not in ANSWER_VERDICTS:
            continue
        verdicts[index] = (verdict, str(entry.get("reason") or "").strip())
    if not verdicts:
        return {}, "The answer check returned nothing usable, so the keyword match stands."
    return verdicts, ""


SCOPE_STATUSES = ("already_agreed", "changed", "new")

SCOPE_SYSTEM = (
    "You compare one line of a later client request with the original agreement. "
    "Decide exactly one:\n"
    "- already_agreed: the original already covers this, in these words or in substance.\n"
    "- changed: it modifies one of the original lines. Say which one by its number.\n"
    "- new: nothing in the original agreement covers it.\n"
    "A new date, a new number, a new quantity or a swapped feature is changed, not new, "
    "when the original line already covered that part of the work. Examples: 'Launch moves "
    "to 20 January' against 'live before the Winter deadline' is changed; 'make the gallery "
    "20 photos' against 'a gallery' is changed; 'add an admin dashboard' is new.\n"
    'Reply with JSON only: {"checks":[{"index":1,"status":"changed","against":2,'
    '"reason":"one short sentence"}]}'
)

SCOPE_USER = "Original agreement:\n{original}\n\nLines to classify:\n{items}"


def check_scope(
    original_lines: list[str], items: list[str]
) -> tuple[dict[int, dict], str]:
    """Ask the model how each later-request line relates to the agreement."""
    if not items or not original_lines:
        return {}, ""
    original = "\n".join(f"{index + 1}. {line}" for index, line in enumerate(original_lines))
    listing = "\n".join(f'{index + 1}. "{text}"' for index, text in enumerate(items))
    payload, note = call_json(SCOPE_SYSTEM, SCOPE_USER.format(original=original, items=listing))
    if payload is None:
        return {}, note

    verdicts: dict[int, dict] = {}
    for entry in payload.get("checks") or []:
        if not isinstance(entry, dict):
            continue
        try:
            index = int(entry.get("index")) - 1
        except (TypeError, ValueError):
            continue
        status = str(entry.get("status") or "").strip().lower()
        if index < 0 or index >= len(items) or status not in SCOPE_STATUSES:
            continue
        against = entry.get("against")
        try:
            against_index = int(against) - 1 if against is not None else None
        except (TypeError, ValueError):
            against_index = None
        if against_index is not None and not (0 <= against_index < len(original_lines)):
            against_index = None
        if status == "changed" and against_index is None:
            continue
        verdicts[index] = {
            "status": status,
            "against": against_index,
            "reason": str(entry.get("reason") or "").strip(),
        }
    if not verdicts:
        return {}, "The scope check returned nothing usable, so the word-for-word result stands."
    return verdicts, ""
