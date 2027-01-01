"""Find the character range of a gated quote inside the pasted text.

The quote gate in `verify.py` answers *whether* a quote is in the text. The
interface needs *where*: clicking a confirmed point should highlight the exact
sentence it came from, and a highlight in the source should lead back to the
point. This module answers the where, using the same matching rules as the gate
(whitespace collapsed, letter case ignored) so the two never disagree.

It never decides whether a claim is confirmed. If a quote cannot be located the
span is simply ``None`` and the interface falls back to showing the quote on its
own. The gate stays the only judge of confirmation.
"""

from __future__ import annotations

from .verify import normalize


def _fold(character: str) -> str:
    """Casefold one character, keeping a one-character output.

    A few characters expand when casefolded (``ß`` becomes ``ss``). Keeping them
    as they are means such a character simply never matches; that costs a
    highlight, never a wrong one.
    """
    folded = character.casefold()
    return folded if len(folded) == 1 else character


def build_index(source: str) -> tuple[str, list[int]]:
    """Normalized source text plus, for each character, its index in the original.

    Whitespace runs collapse to a single space, matching ``verify.normalize``.
    """
    characters: list[str] = []
    positions: list[int] = []
    previous_was_space = True
    for index, character in enumerate(source or ""):
        if character.isspace():
            if previous_was_space:
                continue
            characters.append(" ")
            positions.append(index)
            previous_was_space = True
        else:
            characters.append(_fold(character))
            positions.append(index)
            previous_was_space = False
    while characters and characters[-1] == " ":
        characters.pop()
        positions.pop()
    return "".join(characters), positions


def find_span(source: str, quote: str) -> tuple[int, int] | None:
    """The ``(start, end)`` range of ``quote`` in ``source``, or ``None``.

    ``end`` is exclusive, so ``source[start:end]`` is the highlighted text.
    """
    if not source or not quote:
        return None
    normalized_source, positions = build_index(source)
    target = normalize(quote)
    if not target:
        return None
    found = normalized_source.find(target)
    if found < 0:
        return None
    start = positions[found]
    end = positions[found + len(target) - 1] + 1
    return start, end


def span_or_none(source: str, quote: str) -> list[int] | None:
    """The span as the list the API returns, or ``None``."""
    span = find_span(source, quote)
    return None if span is None else [span[0], span[1]]
