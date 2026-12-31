"""Deterministic quote verification.

The hard rule of BriefReady: a point may be shown as *confirmed* only if the
quote it carries appears word for word in the client text the user pasted.
Every candidate claim from the extractor passes through `gate_claims` before it
reaches the UI, and a claim whose quote cannot be found is downgraded to
*unclear* instead of being trusted.

Matching rules
--------------
* Whitespace is collapsed, so line breaks and double spaces in the pasted text
  do not break a real quote.
* Letter case is ignored.
* Nothing else is relaxed: no synonyms, no word reordering, no dropping of
  words. A paraphrase does not match.
* A quote must be at least three words long, so that a single common word
  cannot "confirm" an unrelated claim.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, Sequence

MIN_QUOTE_WORDS = 3

_WHITESPACE = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Collapse whitespace and casefold, for comparison only."""
    return _WHITESPACE.sub(" ", text or "").strip().casefold()


@dataclass(frozen=True)
class QuoteCheck:
    ok: bool
    reason: str  # "" when ok, otherwise a machine-readable reason code


def verify_quote(source: str, quote: str) -> QuoteCheck:
    """Check one quote against the pasted client text."""
    normalized_quote = normalize(quote)
    if not normalized_quote:
        return QuoteCheck(False, "empty_quote")
    if len(normalized_quote.split(" ")) < MIN_QUOTE_WORDS:
        return QuoteCheck(False, "quote_too_short")
    if normalized_quote not in normalize(source):
        return QuoteCheck(False, "not_in_source")
    return QuoteCheck(True, "")


@dataclass(frozen=True)
class Candidate:
    """A claim the extractor proposes, with the span it says it came from."""

    point: str
    quote: str


@dataclass(frozen=True)
class Gated:
    """A candidate after the gate: either confirmed, or unclear with a reason."""

    point: str
    quote: str
    confirmed: bool
    reason: str


REASON_TEXT = {
    "empty_quote": "No quote was given for this point.",
    "quote_too_short": "The quote is too short to prove anything.",
    "not_in_source": "The quote is not in the pasted text word for word (paraphrased or invented).",
}


def gate_claim(source: str, candidate: Candidate) -> Gated:
    check = verify_quote(source, candidate.quote)
    return Gated(
        point=candidate.point,
        quote=candidate.quote,
        confirmed=check.ok,
        reason="" if check.ok else REASON_TEXT[check.reason],
    )


def gate_claims(source: str, candidates: Iterable[Candidate]) -> list[Gated]:
    """Gate a batch. The only way a claim becomes confirmed is here."""
    return [gate_claim(source, candidate) for candidate in candidates]


def confirmed_only(source: str, candidates: Iterable[Candidate]) -> list[Gated]:
    """Convenience view: the subset that survived the gate."""
    return [g for g in gate_claims(source, candidates) if g.confirmed]
