"""Scope comparison: the agreed brief against a later client request.

A second request after the agreement is one of three things, and the difference
matters:

* **already agreed** - the line repeats the original message word for word. It
  is not new work, and nobody should be charged for it.
* **changed** - it rewrites something that was agreed. The original sentence is
  shown next to it, because that is the line it would replace.
* **new** - nothing in the original agreement covers it. It is new work and it
  needs the client's written approval before it goes into the brief.

Both sides use the same gate as the review: a line is only treated as evidence
when its quote appears in the text word for word. Nothing here guesses whether a
change is expensive - it says what changed, and leaves the price to the person
quoting the work.
"""

from __future__ import annotations

import re

from .extract_stub import split_sentences
from .locate import span_or_none
from .schema import ScopeCounts, ScopeItem, ScopeReport
from .support import check_scope
from .verify import verify_quote

RULE = (
    "Every line below is a quote from the new request, checked against it word for "
    "word. A line that repeats the original agreement exactly is marked already "
    "agreed; a line nothing in the agreement covers is marked new."
)

_WORDS = re.compile(r"[a-z0-9']+")

_STOPWORDS = set(
    """a an and are as at be been before but by can could do does for from had has have
    i if in into is it its just me more my no not of on or our out please should so some
    than that the their them then there these they this to up us was we were what when
    where which who will with would you your also very now need wants want like""".split()
)


# A line that restates the agreement is not a change, however many of its words
# it shares with the original. "Keep the login and payment as agreed" is the
# client confirming scope, and calling that a change would be wrong in the
# expensive direction.
AGREEMENT_MARKERS = (
    "as agreed",
    "as discussed",
    "as planned",
    "as before",
    "as originally",
    "no change",
    "unchanged",
    "keep the",
    "keep it",
    "keep as",
    "same as",
    "stays the same",
    "stay the same",
    "remains the same",
    "same scope",
    "no extra",
)


def _restates_the_agreement(sentence: str) -> bool:
    lowered = (sentence or "").casefold()
    return any(marker in lowered for marker in AGREEMENT_MARKERS)


def _content_words(text: str) -> set[str]:
    return {
        word for word in _WORDS.findall((text or "").casefold())
        if len(word) > 2 and word not in _STOPWORDS
    }


_CLAUSE_SPLIT = re.compile(r"\s*(?:;|,\s*and\s+|\s+and\s+)\s*", re.IGNORECASE)


def _clauses(sentence: str) -> list[str]:
    """Split one sentence into the separate requests inside it.

    "Add an admin dashboard and make it eight pages instead of five" is two
    requests, and only one of them is new work. Each part stays a verbatim slice
    of the request, so the gate can still check it.
    """
    parts = [part.strip(" ,.;") for part in _CLAUSE_SPLIT.split(sentence)]
    parts = [part for part in parts if len(part.split()) >= 4]
    return parts or [sentence]


def _overlap(candidate: set[str], original: set[str]) -> tuple[float, int]:
    shared = candidate & original
    if not candidate:
        return 0.0, 0
    return len(shared) / len(candidate), len(shared)


def compare_scope(original: str, request: str) -> ScopeReport:
    """Classify every line of the later request against the original agreement."""
    original_sentences = split_sentences(original)
    original_words = [(sentence, _content_words(sentence)) for sentence in original_sentences]

    items: list[ScopeItem] = []
    counts = ScopeCounts()

    sentences = [
        clause for sentence in split_sentences(request) for clause in _clauses(sentence)
    ]
    for index, sentence in enumerate(sentences):
        item_id = f"scope-{index + 1}"
        quote_check = verify_quote(request, sentence)
        if not quote_check.ok:
            items.append(
                ScopeItem(
                    id=item_id,
                    text=sentence,
                    quote=sentence,
                    span=span_or_none(request, sentence),
                    status="unverified",
                    reason="This line is too short to check as a quote, so it is not counted either way.",
                )
            )
            counts.unverified += 1
            continue

        if _restates_the_agreement(sentence) and any(
            _overlap(_content_words(sentence), original_set)[1] >= 2
            for _sentence, original_set in original_words
        ):
            items.append(
                ScopeItem(
                    id=item_id,
                    text=sentence,
                    quote=sentence,
                    span=span_or_none(request, sentence),
                    status="already_agreed",
                    reason="It restates what was already agreed rather than changing it, so it is not new work.",
                )
            )
            counts.already_agreed += 1
            continue

        if verify_quote(original, sentence).ok:
            items.append(
                ScopeItem(
                    id=item_id,
                    text=sentence,
                    quote=sentence,
                    span=span_or_none(request, sentence),
                    status="already_agreed",
                    reason="Word for word in the message the brief was built from, so it is not new work.",
                )
            )
            counts.already_agreed += 1
            continue

        words = _content_words(sentence)
        best_sentence = ""
        best_ratio = 0.0
        best_shared = 0
        for original_sentence, original_set in original_words:
            ratio, shared = _overlap(words, original_set)
            if ratio > best_ratio:
                best_ratio, best_shared, best_sentence = ratio, shared, original_sentence

        if best_ratio >= 0.34 and best_shared >= 2:
            items.append(
                ScopeItem(
                    id=item_id,
                    text=sentence,
                    quote=sentence,
                    span=span_or_none(request, sentence),
                    status="changed",
                    against=best_sentence,
                    against_span=span_or_none(original, best_sentence),
                    reason="It rewrites something already agreed, so the brief line it replaces has to be agreed again.",
                    needs_approval=True,
                )
            )
            counts.changed += 1
            continue

        items.append(
            ScopeItem(
                id=item_id,
                text=sentence,
                quote=sentence,
                span=span_or_none(request, sentence),
                status="new",
                reason="Nothing in the original agreement covers this, so it is new work.",
                needs_approval=True,
            )
        )
        counts.new += 1

    counts.needs_approval = counts.changed + counts.new
    summary = (
        f"{counts.new} new, {counts.changed} changed, {counts.already_agreed} already agreed. "
        f"{counts.needs_approval} of these need the client's written approval before they "
        "join the brief."
    )
    if counts.unverified:
        summary += f" {counts.unverified} line(s) were too short to check."

    return ScopeReport(items=items, counts=counts, summary=summary, rule=RULE)


def _recount(report: ScopeReport) -> ScopeReport:
    counts = ScopeCounts()
    for item in report.items:
        setattr(counts, item.status, getattr(counts, item.status) + 1)
    counts.needs_approval = counts.changed + counts.new
    summary = (
        f"{counts.new} new, {counts.changed} changed, {counts.already_agreed} already agreed. "
        f"{counts.needs_approval} of these need the client's written approval before they "
        "join the brief."
    )
    if counts.unverified:
        summary += f" {counts.unverified} line(s) were too short to check."
    report.counts = counts
    report.summary = summary
    return report


def refine_scope(report: ScopeReport, original: str, request: str) -> tuple[ScopeReport, str]:
    """Second pass: ask the model what the word-for-word check could not tell.

    The gate can see a repeat and cannot see a change: "launch moves to 20 January"
    shares almost nothing with "live before the winter deadline", and it is a
    change to exactly that line. So the model is asked only about the lines the
    gate could not place, and only about which agreed line each one touches.
    Without a key the deterministic result stands and the note says so.
    """
    checkable = [item for item in report.items if item.status in ("new", "changed")]
    if not checkable:
        return report, ""

    original_lines = split_sentences(original)
    verdicts, note = check_scope(original_lines, [item.text for item in checkable])
    if not verdicts:
        return report, note

    for index, item in enumerate(checkable):
        verdict = verdicts.get(index)
        if verdict is None:
            continue
        item.status = verdict["status"]
        if verdict["status"] == "changed" and verdict["against"] is not None:
            against = original_lines[verdict["against"]]
            item.against = against
            item.against_span = span_or_none(original, against)
            item.reason = verdict["reason"] or (
                "It changes something already agreed, so the line it replaces has to be agreed again."
            )
        elif verdict["status"] == "new":
            item.against = ""
            item.against_span = None
            item.reason = verdict["reason"] or "Nothing in the original agreement covers this, so it is new work."
        else:
            item.against = ""
            item.against_span = None
            item.reason = verdict["reason"] or "The original agreement already covers this."
        item.needs_approval = item.status in ("changed", "new")

    _recount(report)
    return report, ""
